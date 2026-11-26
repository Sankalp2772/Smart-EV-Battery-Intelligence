"""MQTT Telemetry Ingestion Service.

Provides a robust, asynchronous, hardened MQTT adapter that:
- Connects to an MQTT broker (e.g., Mosquitto, HiveMQ, AWS IoT).
- Subscribes to configured topic patterns (e.g., 'smart-ev/telemetry/+').
- Validates topic-to-payload integrity and rejects topic mismatches.
- Enforces strict device enrollment (rejects unknown/unregistered vehicle IDs).
- Enforces live timestamp freshness (rejects future drift and stale/replayed telemetry).
- Buffers incoming frames into a thread-safe bounded queue to decouple network callbacks from DB operations.
- Automatically handles reconnections and resubscriptions.
- Updates health statistics and tracks last message timestamps without blocking FastAPI.
"""

import json
import queue
import threading
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional
import paho.mqtt.client as mqtt

from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.db.session import SessionLocal
from backend.app.schemas.telemetry import TelemetryCreate
from backend.app.services.telemetry_service import TelemetryService, DuplicateRecordError
from backend.app.services.profile_service import ProfileService


class MQTTService:
    """Manages the background MQTT client and routes payloads to TelemetryService via bounded queue."""

    def __init__(self):
        self._client: Optional[mqtt.Client] = None
        self._is_connected: bool = False
        self._messages_received: int = 0
        self._messages_ingested: int = 0
        self._messages_failed: int = 0
        self._reconnect_count: int = 0
        self._queue_dropped: int = 0
        self._last_message_at: Optional[str] = None

        # Bounded thread-safe queue for decoupling network loop from DB writes
        self._queue: queue.Queue = queue.Queue(maxsize=settings.MQTT_QUEUE_MAXSIZE)
        self._worker_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()

    @property
    def is_connected(self) -> bool:
        return self._is_connected

    @property
    def stats(self) -> Dict[str, Any]:
        return {
            "enabled": settings.MQTT_ENABLED,
            "connected": self._is_connected,
            "broker_host": settings.MQTT_BROKER_HOST if settings.MQTT_ENABLED else None,
            "broker_port": settings.MQTT_BROKER_PORT if settings.MQTT_ENABLED else None,
            "subscription_topic": settings.MQTT_TOPIC if settings.MQTT_ENABLED else None,
            "messages_received": self._messages_received,
            "messages_ingested": self._messages_ingested,
            "messages_failed": self._messages_failed,
            "reconnect_count": self._reconnect_count,
            "queue_size": self._queue.qsize(),
            "queue_dropped": self._queue_dropped,
            "last_message_at": self._last_message_at,
        }

    def start(self) -> None:
        """Initialize and start background worker and MQTT client if enabled."""
        if not settings.MQTT_ENABLED:
            logger.info("MQTT telemetry ingestion is disabled (MQTT_ENABLED=False).")
            return

        logger.info(
            f"Initializing MQTT client '{settings.MQTT_CLIENT_ID}' for broker "
            f"{settings.MQTT_BROKER_HOST}:{settings.MQTT_BROKER_PORT}..."
        )

        # Start consumer worker thread
        self._stop_event.clear()
        self._worker_thread = threading.Thread(target=self._worker_loop, daemon=True, name="MQTT-DB-Worker")
        self._worker_thread.start()

        try:
            # Use MQTT v5 / CallbackAPIVersion.VERSION2 compatible setup
            try:
                self._client = mqtt.Client(
                    mqtt.CallbackAPIVersion.VERSION2,
                    client_id=settings.MQTT_CLIENT_ID,
                )
            except AttributeError:
                # Older paho-mqtt fallback
                self._client = mqtt.Client(client_id=settings.MQTT_CLIENT_ID)

            if settings.MQTT_USERNAME:
                self._client.username_pw_set(
                    username=settings.MQTT_USERNAME,
                    password=settings.MQTT_PASSWORD or None,
                )

            # Assign event callbacks
            self._client.on_connect = self._on_connect
            self._client.on_disconnect = self._on_disconnect
            self._client.on_message = self._on_message

            # Connect asynchronously to avoid blocking startup if broker is temporarily down
            self._client.connect_async(
                host=settings.MQTT_BROKER_HOST,
                port=settings.MQTT_BROKER_PORT,
                keepalive=settings.MQTT_KEEPALIVE,
            )
            # Start background network loop thread
            self._client.loop_start()
            logger.info("MQTT network loop started successfully.")

        except Exception as exc:
            logger.warning(
                f"Could not connect to MQTT broker ({settings.MQTT_BROKER_HOST}:{settings.MQTT_BROKER_PORT}): {exc}. "
                "MQTT ingestion will continue retrying in background."
            )

    def stop(self) -> None:
        """Stop network loop, queue consumer, and disconnect cleanly."""
        if self._client is not None:
            logger.info("Stopping MQTT client and network loop...")
            try:
                self._client.loop_stop()
                self._client.disconnect()
            except Exception as exc:
                logger.debug(f"Error during MQTT client disconnect: {exc}")
            finally:
                self._is_connected = False
                logger.info("MQTT client disconnected.")

        self._stop_event.set()
        if self._worker_thread is not None and self._worker_thread.is_alive():
            self._worker_thread.join(timeout=3.0)
            logger.info("MQTT worker thread stopped.")

    def _on_connect(self, client, userdata, flags, rc, properties=None):
        """Callback triggered upon establishing broker connection."""
        if rc == 0 or getattr(rc, "value", rc) == 0:
            if not self._is_connected and self._messages_received > 0:
                self._reconnect_count += 1
            self._is_connected = True
            logger.info(
                f"Connected to MQTT broker at {settings.MQTT_BROKER_HOST}:{settings.MQTT_BROKER_PORT}. "
                f"Subscribing to topic '{settings.MQTT_TOPIC}' (QoS {settings.MQTT_QOS})..."
            )
            client.subscribe(settings.MQTT_TOPIC, qos=settings.MQTT_QOS)
        else:
            self._is_connected = False
            logger.error(f"MQTT broker connection failed with code {rc}.")

    def _on_disconnect(self, client, userdata, flags_or_rc, rc=None, properties=None):
        """Callback triggered upon broker disconnection."""
        self._is_connected = False
        logger.warning("Disconnected from MQTT broker. Automatic reconnection active.")

    def _on_message(self, client, userdata, msg):
        """
        Network thread callback: Enqueues raw message bytes without doing blocking DB calls.
        """
        self._messages_received += 1
        topic = msg.topic
        payload_bytes = msg.payload

        try:
            self._queue.put_nowait((topic, payload_bytes))
        except queue.Full:
            self._queue_dropped += 1
            self._messages_failed += 1
            logger.warning(
                f"MQTT inbound queue full ({self._queue.maxsize} items). Dropped message on topic '{topic}'."
            )

    def _worker_loop(self):
        """Background worker thread draining the queue and persisting records."""
        while not self._stop_event.is_set():
            try:
                topic, payload_bytes = self._queue.get(timeout=0.5)
            except queue.Empty:
                continue

            try:
                self._handle_queued_message(topic, payload_bytes)
            except Exception as exc:
                self._messages_failed += 1
                logger.error(f"Unexpected error in MQTT worker processing message from '{topic}': {exc}")
            finally:
                self._queue.task_done()

    def _handle_queued_message(self, topic: str, payload_bytes: bytes):
        """Parse, validate, and persist one queued MQTT message."""
        try:
            payload_str = payload_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            self._messages_failed += 1
            logger.warning(f"MQTT message on '{topic}' dropped: payload is not valid UTF-8: {exc}")
            return

        try:
            data = json.loads(payload_str)
        except json.JSONDecodeError as exc:
            self._messages_failed += 1
            logger.warning(f"MQTT message on '{topic}' dropped: invalid JSON payload: {exc}")
            return

        if not isinstance(data, dict):
            self._messages_failed += 1
            logger.warning(f"MQTT message on '{topic}' dropped: payload root must be a JSON object.")
            return

        # Process the decoded dictionary
        success = self.process_payload(data, topic_name=topic)
        if success:
            self._messages_ingested += 1
            self._last_message_at = datetime.now(timezone.utc).isoformat()
        else:
            self._messages_failed += 1

    @classmethod
    def validate_topic_and_payload_integrity(
        cls,
        raw: Dict[str, Any],
        topic_name: Optional[str] = None,
    ) -> str:
        """
        Ensure topic adheres to 'smart-ev/telemetry/{vehicle_id}' convention,
        and that payload vehicle_id strictly matches the topic if both exist.
        Returns the canonical, validated vehicle_id.
        """
        topic_vid: Optional[str] = None
        if topic_name:
            parts = topic_name.strip("/").split("/")
            if len(parts) == 3 and parts[0] == "smart-ev" and parts[1] == "telemetry":
                candidate = parts[2].strip()
                if candidate and candidate != "+":
                    topic_vid = candidate
            elif len(parts) != 3 or parts[0] != "smart-ev" or parts[1] != "telemetry":
                raise ValueError(
                    f"Invalid MQTT topic structure '{topic_name}'. Expected 'smart-ev/telemetry/{{vehicle_id}}'."
                )

        payload_vid = raw.get("vehicle_id")
        if payload_vid:
            payload_vid = str(payload_vid).strip()

        # Check mismatch
        if topic_vid and payload_vid and topic_vid != payload_vid:
            raise ValueError(
                f"Topic vehicle ID '{topic_vid}' does not match payload vehicle ID '{payload_vid}'."
            )

        resolved_vid = payload_vid or topic_vid
        if not resolved_vid:
            raise ValueError("Vehicle ID could not be determined from topic or payload.")

        return resolved_vid

    @classmethod
    def validate_timestamp_freshness(cls, ts_str: Optional[str]) -> datetime:
        """
        Validate live telemetry timestamp against drift and stale/replayed tolerances.
        """
        if not ts_str:
            return datetime.now(timezone.utc)

        try:
            cleaned = ts_str.strip().replace(" ", "+")
            dt = datetime.fromisoformat(cleaned)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            else:
                dt = dt.astimezone(timezone.utc)
        except Exception as exc:
            raise ValueError(f"Invalid timestamp format '{ts_str}': {exc}")

        now = datetime.now(timezone.utc)
        diff_seconds = (dt - now).total_seconds()

        # Future-dated check
        if diff_seconds > settings.MQTT_MAX_FUTURE_SECONDS:
            raise ValueError(
                f"Telemetry timestamp '{ts_str}' is {diff_seconds:.1f}s in the future "
                f"(max allowed future drift: {settings.MQTT_MAX_FUTURE_SECONDS}s)."
            )

        # Stale/replay check
        age_seconds = (now - dt).total_seconds()
        if age_seconds > settings.MQTT_MAX_AGE_SECONDS:
            raise ValueError(
                f"Telemetry timestamp '{ts_str}' is {age_seconds:.1f}s old "
                f"(max allowed age: {settings.MQTT_MAX_AGE_SECONDS}s). Stale or replayed telemetry rejected."
            )

        return dt

    @classmethod
    def normalize_payload(cls, raw: Dict[str, Any], topic_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Normalize incoming JSON dictionary into TelemetryCreate fields.
        Applies topic integrity checks and timestamp freshness rules.
        """
        normalized = dict(raw)

        # 1. Topic and payload integrity
        vehicle_id = cls.validate_topic_and_payload_integrity(normalized, topic_name=topic_name)
        normalized["vehicle_id"] = vehicle_id

        # 2. Timestamp freshness validation
        ts = cls.validate_timestamp_freshness(normalized.get("timestamp"))
        normalized["timestamp"] = ts.isoformat()

        # 3. Flexible aliases for common BMS keys
        alias_map = {
            "temp": "battery_temperature",
            "battery_temp": "battery_temperature",
            "pack_temp": "battery_temperature",
            "pack_voltage": "voltage",
            "pack_current": "current",
            "ambient_temp": "ambient_temperature",
        }
        for alias, canonical in alias_map.items():
            if alias in normalized and canonical not in normalized:
                normalized[canonical] = normalized[alias]

        # 4. Provenance tagging
        normalized["data_source"] = "mqtt"

        return normalized

    @classmethod
    def process_payload(cls, raw: Dict[str, Any], topic_name: Optional[str] = None) -> bool:
        """
        Validate payload through TelemetryCreate and persist via TelemetryService.
        Enforces controlled device enrollment: rejects un-enrolled vehicles.
        """
        try:
            norm = cls.normalize_payload(raw, topic_name=topic_name)
            telemetry_in = TelemetryCreate.model_validate(norm)
        except Exception as val_exc:
            logger.warning(f"MQTT payload rejected validation: {val_exc} (Topic: {topic_name})")
            return False

        # Open isolated DB session for ingestion
        db = SessionLocal()
        try:
            # Controlled enrollment check: unknown devices are rejected when MQTT_REQUIRE_ENROLLMENT is True
            existing_prof = ProfileService.get_by_vehicle_id(db, telemetry_in.vehicle_id)
            if not existing_prof:
                if settings.MQTT_REQUIRE_ENROLLMENT:
                    logger.warning(
                        f"MQTT telemetry rejected: vehicle '{telemetry_in.vehicle_id}' is not enrolled in vehicle profiles. "
                        "Controlled enrollment policy active."
                    )
                    return False
                else:
                    # Permissive fallback: only if enrollment explicitly disabled
                    logger.info(f"Unenrolled device '{telemetry_in.vehicle_id}' permitted (MQTT_REQUIRE_ENROLLMENT=False).")

            # Persist using standard TelemetryService
            TelemetryService.ingest_single(db, telemetry_in)
            logger.debug(
                f"MQTT record persisted: vehicle={telemetry_in.vehicle_id}, "
                f"voltage={telemetry_in.voltage}V, current={telemetry_in.current}A"
            )
            return True

        except DuplicateRecordError:
            # Duplicate (vehicle_id, timestamp) is safely ignored / counted as handled
            logger.info(
                f"MQTT duplicate record safely ignored for {telemetry_in.vehicle_id} at {telemetry_in.timestamp}"
            )
            return True
        except Exception as db_exc:
            logger.error(f"Failed to persist MQTT record to database: {db_exc}")
            return False
        finally:
            db.close()


# Global singleton instance
mqtt_service = MQTTService()
