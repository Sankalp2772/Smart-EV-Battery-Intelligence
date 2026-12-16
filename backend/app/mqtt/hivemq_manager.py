"""HiveMQ Cloud & bajacar/motor/# MQTT Ingestion Manager with WebSocket broadcasting."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import json
import math
import ssl
import threading
from typing import Any, Dict, List, Optional, Set

import paho.mqtt.client as mqtt
from sqlalchemy import select

from backend.app.alerts.alert_engine import evaluate_telemetry_and_predictions
from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.core.security import decrypt_secret
from backend.app.db.session import SessionLocal
from backend.app.models.buggy import (
    BatteryProfile,
    BatteryTelemetry,
    MqttConfiguration,
    PredictionRecord,
)
from backend.app.prediction.thermal_engine import (
    XGBoostThermalForecaster,
    extract_battery_temp_stats,
)
from backend.app.thermal.current_recommender import recommend_safe_discharge_current


STANDARD_NUMERIC_KEYS = {
    "voltage",
    "current",
    "power",
    "soc",
    "motor_temp",
    "ctrl_temp",
    "speed",
    "rpm",
    "ambient_temp",
    "ambient_temperature",
}
STANDARD_STRING_KEYS = {"status", "regen"}

DEFAULT_TEMP_MAPPINGS = {
    "battery_temp": "bajacar/motor/battery_temp",
    "battery_temp_1": "bajacar/motor/battery_temp_1",
    "battery_temp_2": "bajacar/motor/battery_temp_2",
    "battery_temp_3": "bajacar/motor/battery_temp_3",
}


class WebSocketHub:
    """Thread-safe manager for live telemetry WebSocket subscribers."""

    def __init__(self) -> None:
        self._connections: Set[Any] = set()
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._lock = threading.Lock()

    def set_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    async def connect(self, websocket: Any) -> None:
        await websocket.accept()
        with self._lock:
            self._connections.add(websocket)
            if self._loop is None:
                self._loop = asyncio.get_running_loop()

    def disconnect(self, websocket: Any) -> None:
        with self._lock:
            self._connections.discard(websocket)

    def broadcast_sync(self, payload: Dict[str, Any]) -> None:
        """Broadcast JSON update from either async routes or Paho background threads."""
        with self._lock:
            targets = list(self._connections)
            loop = self._loop

        if not targets or loop is None or loop.is_closed():
            return

        message = json.dumps(payload, default=str)

        async def _send_all() -> None:
            dead = []
            for ws in targets:
                try:
                    await ws.send_text(message)
                except Exception:
                    dead.append(ws)
            if dead:
                with self._lock:
                    for ws in dead:
                        self._connections.discard(ws)

        try:
            running = asyncio.get_running_loop()
            if running is loop:
                loop.create_task(_send_all())
                return
        except RuntimeError:
            pass

        asyncio.run_coroutine_threadsafe(_send_all(), loop)


ws_hub = WebSocketHub()


class HiveMQTelemetryManager:
    """
    Reimplements the bajacar/motor/# MQTT receiver on the Python backend with:
    - TLS HiveMQ Cloud support (credentials never exposed to frontend)
    - Configurable battery temperature topic mappings
    - Separation of motor_temp/ctrl_temp from battery temperature
    - Persistent DB storage, prediction refresh, alert checks, and WebSocket push
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._client: Optional[mqtt.Client] = None
        self._status: str = "disconnected"  # connected | disconnected | reconnecting | auth_failed | broker_unavailable
        self._connected: bool = False
        self._broker_host: str = settings.HIVEMQ_HOST
        self._broker_port: int = settings.HIVEMQ_PORT
        self._username: str = settings.HIVEMQ_USERNAME
        self._password: str = settings.HIVEMQ_PASSWORD
        self._base_topic: str = settings.HIVEMQ_BASE_TOPIC
        self._client_id: str = "buggy-thermal-backend"
        self._use_tls: bool = settings.HIVEMQ_USE_TLS
        self._topic_mappings: Dict[str, str] = dict(DEFAULT_TEMP_MAPPINGS)
        self._active_profile_id: Optional[str] = None

        self._messages_received: int = 0
        self._unmapped_topics: List[str] = []
        self._last_error: Optional[str] = None
        self._last_updated: Optional[datetime] = None
        self._last_persist_at: Optional[datetime] = None

        self._latest_state: Dict[str, Any] = {
            "voltage": None,
            "current": None,
            "power": None,
            "soc": None,
            "motor_temp": None,
            "ctrl_temp": None,
            "speed": None,
            "rpm": None,
            "regen": None,
            "status": None,
            "ambient_temperature": None,
            "battery_temperatures": {},
            "lastUpdated": None,
        }
        self._sensor_timestamps: Dict[str, datetime] = {}
        self._forecaster = XGBoostThermalForecaster()
        self._forecaster.load_if_exists()

    def reload_forecaster(self) -> None:
        self._forecaster.load_if_exists()

    def configure(
        self,
        broker_host: str,
        broker_port: int,
        username: Optional[str],
        password: Optional[str],
        base_topic: str,
        client_id: str,
        use_tls: bool,
        topic_mappings: Dict[str, str],
        battery_profile_id: Optional[str] = None,
    ) -> None:
        with self._lock:
            self._broker_host = broker_host.strip()
            self._broker_port = int(broker_port)
            self._username = (username or "").strip()
            if password is not None and password != "":
                self._password = password
            normalized_base = base_topic.strip()
            if not normalized_base.endswith("/"):
                normalized_base += "/"
            self._base_topic = normalized_base
            self._client_id = client_id.strip() or "buggy-thermal-backend"
            self._use_tls = bool(use_tls)
            self._topic_mappings = dict(topic_mappings or DEFAULT_TEMP_MAPPINGS)
            if battery_profile_id:
                self._active_profile_id = battery_profile_id

    def load_saved_config_from_db(self, user_id: str) -> None:
        db = SessionLocal()
        try:
            cfg = db.scalar(
                select(MqttConfiguration)
                .where(MqttConfiguration.user_id == user_id)
                .order_by(MqttConfiguration.updated_at.desc())
            )
            if cfg:
                self.configure(
                    broker_host=cfg.broker_host,
                    broker_port=cfg.broker_port,
                    username=cfg.username,
                    password=decrypt_secret(cfg.encrypted_password or ""),
                    base_topic=cfg.base_topic,
                    client_id=cfg.client_id,
                    use_tls=cfg.use_tls,
                    topic_mappings=cfg.topic_mappings or DEFAULT_TEMP_MAPPINGS,
                )
        finally:
            db.close()

    def set_active_profile(self, battery_profile_id: Optional[str]) -> None:
        with self._lock:
            self._active_profile_id = battery_profile_id

    def connect(self) -> Dict[str, Any]:
        with self._lock:
            if not self._broker_host:
                self._status = "broker_unavailable"
                self._connected = False
                self._last_error = "HiveMQ broker host is not configured."
                return self.get_status()

            if self._client is not None:
                try:
                    self._client.loop_stop()
                    self._client.disconnect()
                except Exception:
                    pass

            client = mqtt.Client(
                callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
                client_id=self._client_id,
                protocol=mqtt.MQTTv311,
            )
            if self._username:
                client.username_pw_set(self._username, self._password)

            if self._use_tls:
                ctx = ssl.create_default_context()
                ctx.minimum_version = ssl.TLSVersion.TLSv1_2
                client.tls_set_context(ctx)

            will_topic = f"{self._base_topic}backend_status"
            client.will_set(will_topic, payload="offline", qos=1, retain=True)
            client.reconnect_delay_set(min_delay=2, max_delay=30)

            client.on_connect = self._on_connect
            client.on_disconnect = self._on_disconnect
            client.on_message = self._on_message

            self._client = client
            self._status = "reconnecting"
            self._last_error = None

            try:
                client.connect_async(self._broker_host, self._broker_port, keepalive=60)
                client.loop_start()
            except Exception as exc:
                self._status = "broker_unavailable"
                self._connected = False
                self._last_error = str(exc)

            return self.get_status()

    def disconnect(self) -> Dict[str, Any]:
        with self._lock:
            if self._client is not None:
                try:
                    self._client.loop_stop()
                    self._client.disconnect()
                except Exception:
                    pass
                self._client = None
            self._connected = False
            self._status = "disconnected"
        return self.get_status()

    def test_connection(self, timeout_sec: float = 5.0) -> Dict[str, Any]:
        """Synchronously probe HiveMQ TLS connectivity and credentials without altering live stream."""
        with self._lock:
            host = self._broker_host
            port = self._broker_port
            username = self._username
            password = self._password
            use_tls = self._use_tls

        if not host:
            return {"ok": False, "status": "broker_unavailable", "detail": "Broker host is empty."}

        result = {"ok": False, "status": "broker_unavailable", "detail": "Connection timed out."}
        done_event = threading.Event()

        probe = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id=f"probe-{self._client_id}",
        )
        if username:
            probe.username_pw_set(username, password)
        if use_tls:
            ctx = ssl.create_default_context()
            ctx.minimum_version = ssl.TLSVersion.TLSv1_2
            probe.tls_set_context(ctx)

        def on_connect(_c, _u, _f, reason_code, _props=None):
            if reason_code == 0 or str(reason_code) == "Success":
                result["ok"] = True
                result["status"] = "connected"
                result["detail"] = f"Authenticated and connected to {host}:{port}."
            else:
                code_str = str(reason_code)
                result["status"] = "auth_failed" if "Not authorized" in code_str or "Bad user" in code_str else "broker_unavailable"
                result["detail"] = f"Broker rejected connection: {code_str}"
            done_event.set()

        probe.on_connect = on_connect
        try:
            probe.connect(host, port, keepalive=15)
            probe.loop_start()
            done_event.wait(timeout=timeout_sec)
            probe.loop_stop()
            probe.disconnect()
        except Exception as exc:
            result["status"] = "broker_unavailable"
            result["detail"] = f"Connection failed: {exc}"
        return result

    def _on_connect(self, client, _userdata, _flags, reason_code, _props=None) -> None:
        code_str = str(reason_code)
        with self._lock:
            if reason_code == 0 or code_str == "Success":
                self._connected = True
                self._status = "connected"
                self._last_error = None
                sub_topic = f"{self._base_topic}#"
            else:
                self._connected = False
                self._status = "auth_failed" if "Not authorized" in code_str or "Bad user" in code_str else "broker_unavailable"
                self._last_error = f"MQTT connect rejected: {code_str}"
                sub_topic = None

        if sub_topic:
            client.subscribe(sub_topic, qos=1)
            logger.info(f"HiveMQ manager connected and subscribed to '{sub_topic}'")

    def _on_disconnect(self, _client, _userdata, _disconnect_flags, reason_code, _props=None) -> None:
        with self._lock:
            self._connected = False
            if self._status != "disconnected":
                self._status = "reconnecting"
                self._last_error = f"Disconnected ({reason_code})"

    def _on_message(self, _client, _userdata, msg: mqtt.MQTTMessage) -> None:
        try:
            payload_str = msg.payload.decode("utf-8", errors="replace")
            self.process_message(msg.topic, payload_str)
        except Exception as exc:
            logger.error(f"Error processing MQTT message on {msg.topic}: {exc}")

    def process_message(
        self,
        topic: str,
        payload_str: str,
        persist_immediately: bool = True,
        battery_profile_id: Optional[str] = None,
        db: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """
        Parse and ingest a single MQTT message under bajacar/motor/# or mapped temp topics.
        Mirrors the exact parsing rules of the JS receiver while enforcing safety validation.
        """
        now = datetime.now(timezone.utc)
        cleaned_val = payload_str.strip()

        with self._lock:
            base = self._base_topic
            mappings = dict(self._topic_mappings)
            profile_id = battery_profile_id or self._active_profile_id

            # Check configurable battery temperature topic mappings FIRST (exact match)
            matched_temp_sensor: Optional[str] = None
            for sensor_key, mapped_topic in mappings.items():
                if topic == mapped_topic:
                    matched_temp_sensor = sensor_key
                    break

            if matched_temp_sensor is not None:
                try:
                    num = float(cleaned_val)
                    if not math.isfinite(num) or num < -40.0 or num > 150.0:
                        return {"accepted": False, "reason": f"Out-of-range temperature value: {cleaned_val}"}
                except ValueError:
                    return {"accepted": False, "reason": f"Invalid numeric temperature: {cleaned_val}"}

                self._latest_state["battery_temperatures"][matched_temp_sensor] = num
                self._sensor_timestamps[matched_temp_sensor] = now
            elif topic.startswith(base):
                key = topic[len(base):]
                if key in STANDARD_STRING_KEYS:
                    if not cleaned_val:
                        return {"accepted": False, "reason": f"Empty string payload for {key}"}
                    self._latest_state[key] = cleaned_val
                elif key in STANDARD_NUMERIC_KEYS:
                    try:
                        num = float(cleaned_val)
                        if not math.isfinite(num):
                            return {"accepted": False, "reason": f"Non-finite numeric value for {key}"}
                    except ValueError:
                        return {"accepted": False, "reason": f"Invalid numeric value for {key}: {cleaned_val}"}

                    if key in ("ambient_temp", "ambient_temperature"):
                        self._latest_state["ambient_temperature"] = num
                    else:
                        self._latest_state[key] = num
                else:
                    if topic not in self._unmapped_topics:
                        self._unmapped_topics = (self._unmapped_topics + [topic])[-25:]
                    logger.info(f"Unmapped MQTT topic logged: {topic}")
                    return {"accepted": False, "reason": "Unmapped topic", "topic": topic}
            else:
                if topic not in self._unmapped_topics:
                    self._unmapped_topics = (self._unmapped_topics + [topic])[-25:]
                return {"accepted": False, "reason": "Topic outside configured base", "topic": topic}

            # Derive electrical power (kW) if missing or update derived value when V & I exist
            v = self._latest_state.get("voltage")
            i = self._latest_state.get("current")
            if self._latest_state.get("power") is None and v is not None and i is not None:
                self._latest_state["power"] = round((float(v) * float(i)) / 1000.0, 4)

            self._messages_received += 1
            self._last_updated = now
            self._latest_state["lastUpdated"] = now.isoformat()
            snapshot = {
                **self._latest_state,
                "battery_temperatures": dict(self._latest_state["battery_temperatures"]),
            }

        # Persist individual observation + predictions + alerts + WebSocket broadcast
        prediction_dict: Optional[Dict[str, Any]] = None
        recommendation_dict: Optional[Dict[str, Any]] = None
        if persist_immediately:
            prediction_dict, recommendation_dict = self._persist_snapshot(snapshot, now, profile_id, db=db)

        ws_hub.broadcast_sync(
            {
                "type": "telemetry_update",
                "timestamp": now.isoformat(),
                "telemetry": snapshot,
                "prediction": prediction_dict,
                "safe_current": recommendation_dict,
                "mqtt_status": self.get_status(),
            }
        )
        return {"accepted": True, "snapshot": snapshot}

    def _persist_snapshot(
        self,
        snapshot: Dict[str, Any],
        now: datetime,
        profile_id: Optional[str],
        db: Optional[Any] = None,
    ) -> tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
        owns_session = db is None
        if db is None:
            db = SessionLocal()
        prediction_dict: Optional[Dict[str, Any]] = None
        recommendation_dict: Optional[Dict[str, Any]] = None
        try:
            profile: Optional[BatteryProfile] = None
            if profile_id:
                profile = db.scalar(select(BatteryProfile).where(BatteryProfile.id == profile_id))
            if profile is None:
                profile = db.scalar(select(BatteryProfile).order_by(BatteryProfile.updated_at.desc()))

            resolved_profile_id = profile.id if profile else None
            row = BatteryTelemetry(
                battery_profile_id=resolved_profile_id,
                timestamp=now,
                voltage=snapshot.get("voltage"),
                current=snapshot.get("current"),
                power=snapshot.get("power"),
                soc=snapshot.get("soc"),
                battery_temperatures=snapshot.get("battery_temperatures") or {},
                ambient_temperature=snapshot.get("ambient_temperature"),
                motor_temperature=snapshot.get("motor_temp"),
                controller_temperature=snapshot.get("ctrl_temp"),
                speed=snapshot.get("speed"),
                rpm=snapshot.get("rpm"),
                regen=snapshot.get("regen"),
                status=snapshot.get("status"),
                source="mqtt",
            )
            db.add(row)
            db.commit()

            if profile is not None:
                recent_rows = list(
                    db.scalars(
                        select(BatteryTelemetry)
                        .where(BatteryTelemetry.battery_profile_id == profile.id)
                        .order_by(BatteryTelemetry.timestamp.desc())
                        .limit(50)
                    ).all()
                )
                recent_rows.reverse()
                history_dicts = [
                    {
                        "timestamp": r.timestamp.isoformat(),
                        "voltage": r.voltage,
                        "current": r.current,
                        "power": r.power,
                        "soc": r.soc,
                        "battery_temperatures": r.battery_temperatures,
                        "ambient_temperature": r.ambient_temperature,
                    }
                    for r in recent_rows
                ]

                therm = profile.thermal_limits or {}
                pred = self._forecaster.predict_horizons(
                    records=history_dicts,
                    warning_temp_c=float(therm.get("warning_temp_c") or 45.0),
                    critical_temp_c=float(therm.get("critical_temp_c") or 55.0),
                    thermal_params=profile.thermal_model_params,
                )
                prediction_dict = pred.to_dict()

                if pred.prediction_available:
                    pred_row = PredictionRecord(
                        battery_profile_id=profile.id,
                        timestamp=now,
                        current_temperature=pred.current_temperature,
                        predicted_5m=pred.predicted_5m,
                        predicted_10m=pred.predicted_10m,
                        predicted_15m=pred.predicted_15m,
                        predicted_20m=pred.predicted_20m,
                        predicted_peak_10m=pred.predicted_peak_10m,
                        predicted_peak_20m=pred.predicted_peak_20m,
                        temp_rise_rate_c_per_min=pred.temp_rise_rate_c_per_min,
                        time_to_warning_min=pred.time_to_warning_min,
                        time_to_critical_min=pred.time_to_critical_min,
                        uncertainty=pred.uncertainty,
                        confidence=pred.confidence,
                        model_version=pred.model_version,
                    )
                    db.add(pred_row)
                    db.commit()

                max_t, _, _, _ = extract_battery_temp_stats(snapshot.get("battery_temperatures"))
                rec = recommend_safe_discharge_current(
                    current_temp_c=max_t,
                    latest_current_a=snapshot.get("current"),
                    ambient_temp_c=snapshot.get("ambient_temperature"),
                    latest_voltage_v=snapshot.get("voltage"),
                    electrical_limits=profile.electrical_limits,
                    thermal_limits=profile.thermal_limits,
                    thermal_model_params=profile.thermal_model_params,
                )
                recommendation_dict = rec.to_dict()

                created_alerts = evaluate_telemetry_and_predictions(
                    db=db,
                    profile=profile,
                    latest_reading=snapshot,
                    prediction=pred,
                    mqtt_connected=self._connected or snapshot.get("source") == "simulator",
                )
                if created_alerts:
                    from backend.app.agents.triage_graph import maybe_auto_trigger_triage

                    maybe_auto_trigger_triage(
                        db=db,
                        profile=profile,
                        created_alerts=created_alerts,
                        mqtt_status=self.get_status(),
                    )
        except Exception as exc:
            logger.error(f"Failed to persist MQTT snapshot: {exc}")
            db.rollback()
        finally:
            if owns_session:
                db.close()

        return prediction_dict, recommendation_dict

    def simulate_bajacar_burst(
        self,
        battery_profile_id: Optional[str],
        voltage: float,
        current: float,
        battery_temp: Optional[float],
        motor_temp: float,
        ctrl_temp: float,
        soc: float,
        speed: float,
        rpm: float,
        db: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """Inject a realistic sequence of bajacar/motor/* topic messages through the real parser."""
        with self._lock:
            base = self._base_topic
            temp_topic = self._topic_mappings.get("battery_temp", f"{base}battery_temp")
            if battery_temp is None:
                self._latest_state["battery_temperatures"] = {}
                self._sensor_timestamps.clear()

        messages = [
            (f"{base}voltage", str(voltage)),
            (f"{base}current", str(current)),
            (f"{base}power", str(round((voltage * current) / 1000.0, 3))),
            (f"{base}soc", str(soc)),
            (f"{base}motor_temp", str(motor_temp)),
            (f"{base}ctrl_temp", str(ctrl_temp)),
            (f"{base}speed", str(speed)),
            (f"{base}rpm", str(rpm)),
            (f"{base}regen", "inactive"),
            (f"{base}status", "DRIVE"),
        ]
        # Only persist on the final message so DB receives a cohesive frame
        for idx, (tpc, val) in enumerate(messages):
            is_last = idx == len(messages) - 1 and battery_temp is None
            self.process_message(
                tpc,
                val,
                persist_immediately=is_last,
                battery_profile_id=battery_profile_id,
                db=db,
            )

        if battery_temp is not None:
            self.process_message(
                temp_topic,
                str(battery_temp),
                persist_immediately=True,
                battery_profile_id=battery_profile_id,
                db=db,
            )

        return self.get_status()

    def get_status(self) -> Dict[str, Any]:
        with self._lock:
            now = datetime.now(timezone.utc)
            fresh_sensors = [
                k for k, ts in self._sensor_timestamps.items()
                if (now - ts).total_seconds() <= 60.0
            ]
            return {
                "status": self._status,
                "connected": self._connected,
                "broker_host": self._broker_host or None,
                "broker_port": self._broker_port,
                "base_topic": self._base_topic,
                "use_tls": self._use_tls,
                "messages_received": self._messages_received,
                "unmapped_topics": list(self._unmapped_topics),
                "connected_temp_sensors": fresh_sensors,
                "battery_temp_available": len(fresh_sensors) > 0,
                "last_updated": self._last_updated.isoformat() if self._last_updated else None,
                "last_error": self._last_error,
                "latest_data": {
                    **self._latest_state,
                    "battery_temperatures": dict(self._latest_state["battery_temperatures"]),
                },
            }


hivemq_manager = HiveMQTelemetryManager()
