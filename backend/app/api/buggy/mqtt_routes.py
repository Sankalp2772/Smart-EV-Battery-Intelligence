"""MQTT Configuration, Connection Control & Test Endpoints (/api/mqtt)."""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.security import encrypt_secret, get_current_user
from backend.app.db.session import get_db
from backend.app.models.buggy import MqttConfiguration, User
from backend.app.mqtt.hivemq_manager import DEFAULT_TEMP_MAPPINGS, hivemq_manager
from backend.app.schemas.buggy import (
    MqttConfigRequest,
    MqttConfigResponse,
    MqttStatusResponse,
    MqttTestPayloadRequest,
)

router = APIRouter()


@router.get("/configure", response_model=MqttConfigResponse)
def get_mqtt_configuration(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MqttConfigResponse:
    """Return user's MQTT settings without exposing stored password."""
    cfg = db.scalar(
        select(MqttConfiguration)
        .where(MqttConfiguration.user_id == current_user.id)
        .order_by(MqttConfiguration.updated_at.desc())
    )
    if not cfg:
        st = hivemq_manager.get_status()
        return MqttConfigResponse(
            broker_host=st.get("broker_host") or "",
            broker_port=st.get("broker_port") or 8883,
            username="",
            has_password=False,
            base_topic=st.get("base_topic") or "bajacar/motor/",
            client_id="buggy-thermal-backend",
            use_tls=st.get("use_tls", True),
            topic_mappings=dict(DEFAULT_TEMP_MAPPINGS),
        )
    return MqttConfigResponse(
        broker_host=cfg.broker_host,
        broker_port=cfg.broker_port,
        username=cfg.username,
        has_password=bool(cfg.encrypted_password),
        base_topic=cfg.base_topic,
        client_id=cfg.client_id,
        use_tls=cfg.use_tls,
        topic_mappings=cfg.topic_mappings or dict(DEFAULT_TEMP_MAPPINGS),
    )


@router.post("/configure", response_model=MqttConfigResponse)
def configure_mqtt(
    payload: MqttConfigRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MqttConfigResponse:
    """Save encrypted HiveMQ credentials and topic mappings server-side."""
    cfg = db.scalar(
        select(MqttConfiguration)
        .where(MqttConfiguration.user_id == current_user.id)
        .order_by(MqttConfiguration.updated_at.desc())
    )
    if cfg is None:
        cfg = MqttConfiguration(
            user_id=current_user.id,
            broker_host=payload.broker_host.strip(),
            broker_port=payload.broker_port,
            username=payload.username,
            encrypted_password=encrypt_secret(payload.password or ""),
            base_topic=payload.base_topic,
            client_id=payload.client_id,
            use_tls=payload.use_tls,
            topic_mappings=payload.topic_mappings,
        )
        db.add(cfg)
    else:
        cfg.broker_host = payload.broker_host.strip()
        cfg.broker_port = payload.broker_port
        cfg.username = payload.username
        if payload.password is not None and payload.password != "":
            cfg.encrypted_password = encrypt_secret(payload.password)
        cfg.base_topic = payload.base_topic
        cfg.client_id = payload.client_id
        cfg.use_tls = payload.use_tls
        cfg.topic_mappings = payload.topic_mappings

    db.commit()
    db.refresh(cfg)

    hivemq_manager.configure(
        broker_host=payload.broker_host,
        broker_port=payload.broker_port,
        username=payload.username,
        password=payload.password,
        base_topic=payload.base_topic,
        client_id=payload.client_id,
        use_tls=payload.use_tls,
        topic_mappings=payload.topic_mappings,
        battery_profile_id=payload.battery_profile_id,
    )

    return MqttConfigResponse(
        broker_host=cfg.broker_host,
        broker_port=cfg.broker_port,
        username=cfg.username,
        has_password=bool(cfg.encrypted_password),
        base_topic=cfg.base_topic,
        client_id=cfg.client_id,
        use_tls=cfg.use_tls,
        topic_mappings=cfg.topic_mappings or dict(DEFAULT_TEMP_MAPPINGS),
    )


@router.post("/connect", response_model=MqttStatusResponse)
def connect_mqtt(
    battery_profile_id: str | None = None,
    current_user: User = Depends(get_current_user),
) -> MqttStatusResponse:
    """Connect backend Paho MQTT listener to HiveMQ Cloud."""
    hivemq_manager.load_saved_config_from_db(current_user.id)
    if battery_profile_id:
        hivemq_manager.set_active_profile(battery_profile_id)
    status_dict = hivemq_manager.connect()
    return MqttStatusResponse(**status_dict)


@router.post("/disconnect", response_model=MqttStatusResponse)
def disconnect_mqtt(_current_user: User = Depends(get_current_user)) -> MqttStatusResponse:
    """Disconnect backend MQTT listener gracefully."""
    status_dict = hivemq_manager.disconnect()
    return MqttStatusResponse(**status_dict)


@router.get("/status", response_model=MqttStatusResponse)
def get_mqtt_status(_current_user: User = Depends(get_current_user)) -> MqttStatusResponse:
    """Return current MQTT connection state, sensor availability, and latest values."""
    return MqttStatusResponse(**hivemq_manager.get_status())


@router.post("/test")
def test_mqtt(
    payload: MqttTestPayloadRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """
    Either run a live HiveMQ TLS connection probe (simulate_messages=False)
    or inject a bajacar/motor/# simulated telemetry frame for end-to-end verification.
    """
    if payload.simulate_messages:
        status_dict = hivemq_manager.simulate_bajacar_burst(
            battery_profile_id=payload.battery_profile_id,
            voltage=payload.voltage,
            current=payload.current,
            battery_temp=payload.battery_temp if payload.include_battery_temp else None,
            motor_temp=payload.motor_temp,
            ctrl_temp=payload.ctrl_temp,
            soc=payload.soc,
            speed=payload.speed,
            rpm=payload.rpm,
            db=db,
        )
        return {
            "ok": True,
            "mode": "simulated_bajacar_stream",
            "detail": "Injected simulated bajacar/motor/# frames through MQTT parser, DB, prediction & WebSocket.",
            "mqtt_status": status_dict,
        }

    hivemq_manager.load_saved_config_from_db(current_user.id)
    return hivemq_manager.test_connection()
