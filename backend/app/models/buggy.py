"""SQLAlchemy 2.0 ORM models for Electric Buggy Battery Thermal Intelligence."""

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.base import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _uuid() -> str:
    return str(uuid.uuid4())


class User(Base):
    """Authenticated platform user."""

    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(128), nullable=False, default="Buggy Engineer")
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    reset_token: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    reset_token_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    battery_profiles: Mapped[list["BatteryProfile"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    mqtt_configs: Mapped[list["MqttConfiguration"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class BatteryProfile(Base):
    """User-owned Electric Buggy battery configuration and thermal/electrical limits."""

    __tablename__ = "battery_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    chemistry: Mapped[str] = mapped_column(String(64), nullable=False, default="Li-ion NMC")
    cell_manufacturer: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    cell_model: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    series_count: Mapped[int] = mapped_column(Integer, nullable=False, default=14)
    parallel_count: Mapped[int] = mapped_column(Integer, nullable=False, default=4)
    nominal_cell_voltage: Mapped[float] = mapped_column(Float, nullable=False, default=3.7)
    max_cell_voltage: Mapped[float] = mapped_column(Float, nullable=False, default=4.2)
    min_cell_voltage: Mapped[float] = mapped_column(Float, nullable=False, default=3.0)
    nominal_voltage: Mapped[float] = mapped_column(Float, nullable=False, default=51.8)
    max_pack_voltage: Mapped[float] = mapped_column(Float, nullable=False, default=58.8)
    nominal_capacity: Mapped[float] = mapped_column(Float, nullable=False, default=50.0)
    total_energy_kwh: Mapped[float] = mapped_column(Float, nullable=False, default=2.59)
    electrical_limits: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    thermal_limits: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    cooling_configuration: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    bms_configuration: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    thermal_model_params: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)

    user: Mapped["User"] = relationship(back_populates="battery_profiles")


class MqttConfiguration(Base):
    """Server-side HiveMQ Cloud / MQTT configuration with encrypted password."""

    __tablename__ = "mqtt_configurations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    broker_host: Mapped[str] = mapped_column(String(255), nullable=False)
    broker_port: Mapped[int] = mapped_column(Integer, nullable=False, default=8883)
    username: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    encrypted_password: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    base_topic: Mapped[str] = mapped_column(String(128), nullable=False, default="bajacar/motor/")
    client_id: Mapped[str] = mapped_column(String(128), nullable=False, default="buggy-thermal-backend")
    use_tls: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    topic_mappings: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)

    user: Mapped["User"] = relationship(back_populates="mqtt_configs")


class UploadedSession(Base):
    """Historical battery log session uploaded via CSV/XLS/XLSX."""

    __tablename__ = "uploaded_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    battery_profile_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("battery_profiles.id", ondelete="SET NULL"), nullable=True, index=True
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_type: Mapped[str] = mapped_column(String(16), nullable=False, default="csv")
    row_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    start_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    end_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="completed")
    column_mapping: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class BatteryTelemetry(Base):
    """Individual time-series observations from live MQTT or uploaded sessions."""

    __tablename__ = "battery_telemetry"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    battery_profile_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("battery_profiles.id", ondelete="CASCADE"), nullable=True, index=True
    )
    session_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("uploaded_sessions.id", ondelete="CASCADE"), nullable=True, index=True
    )
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    voltage: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    current: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    power: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    soc: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    battery_temperatures: Mapped[Dict[str, float]] = mapped_column(JSON, nullable=False, default=dict)
    ambient_temperature: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    motor_temperature: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    controller_temperature: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    speed: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    rpm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    regen: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    status: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="mqtt")

    __table_args__ = (
        Index("ix_battery_telemetry_profile_ts", "battery_profile_id", "timestamp"),
        Index("ix_battery_telemetry_session_ts", "session_id", "timestamp"),
    )


class PredictionRecord(Base):
    """Stored thermal predictions across 5, 10, 15, and 20-minute horizons."""

    __tablename__ = "predictions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    battery_profile_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("battery_profiles.id", ondelete="CASCADE"), nullable=True, index=True
    )
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, index=True)
    current_temperature: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    predicted_5m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    predicted_10m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    predicted_15m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    predicted_20m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    predicted_peak_10m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    predicted_peak_20m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    temp_rise_rate_c_per_min: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    time_to_warning_min: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    time_to_critical_min: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    uncertainty: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    confidence: Mapped[str] = mapped_column(String(32), nullable=False, default="unavailable")
    model_version: Mapped[str] = mapped_column(String(64), nullable=False, default="provisional-physics-v1")


class ThermalAlert(Base):
    """Predictive and immediate thermal/telemetry safety alerts."""

    __tablename__ = "alerts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    battery_profile_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("battery_profiles.id", ondelete="CASCADE"), nullable=True, index=True
    )
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, index=True)
    severity: Mapped[str] = mapped_column(String(32), nullable=False, default="warning")
    alert_type: Mapped[str] = mapped_column(String(64), nullable=False)
    trigger_condition: Mapped[str] = mapped_column(Text, nullable=False)
    actual_temperature: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    predicted_temperature: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    forecast_horizon_min: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    recommendation: Mapped[str] = mapped_column(Text, nullable=False)
    acknowledged: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    acknowledged_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class AnalysisResult(Base):
    """Computed electrical, thermal, and driving aggressiveness analysis for an uploaded session."""

    __tablename__ = "analysis_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    uploaded_session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("uploaded_sessions.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    metrics: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    aggressiveness_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    aggressiveness_details: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    thermal_analysis: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    recommendations: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class AgentTriageRun(Base):
    """Audit log and HITL checkpoint state for Autonomous Pit-Crew Thermal Triage runs."""

    __tablename__ = "agent_triage_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    battery_profile_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("battery_profiles.id", ondelete="CASCADE"), nullable=True, index=True
    )
    trigger_source: Mapped[str] = mapped_column(String(32), nullable=False, default="manual")
    alert_ids_json: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="awaiting_approval", index=True
    )  # running | awaiting_approval | approved | rejected
    root_cause: Mapped[str] = mapped_column(String(64), nullable=False, default="nominal")
    severity: Mapped[str] = mapped_column(String(32), nullable=False, default="info")
    diagnosis_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    tool_trace_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    what_if_matrix_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    proposed_action_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    llm_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="deterministic_hybrid")
    reviewed_by: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    review_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)
