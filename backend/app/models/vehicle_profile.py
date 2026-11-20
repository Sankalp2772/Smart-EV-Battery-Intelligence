"""SQLAlchemy 2.0 ORM model for Vehicle and Battery Profiles."""

import uuid
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import (
    String,
    Float,
    DateTime,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column
from backend.app.db.base import Base


class VehicleProfile(Base):
    """
    SQLAlchemy ORM Model representing a configured vehicle and battery pack specification.

    Allows telemetry validation, anomaly detection, and range estimation to adapt
    to the specific vehicle's engineering characteristics rather than hardcoded global defaults.
    """

    __tablename__ = "vehicle_profiles"

    # Unique record identifier (UUID string)
    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
        index=True,
    )

    # Unique vehicle/battery identifier matching TelemetryRecord.vehicle_id
    vehicle_id: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False,
        index=True,
    )

    # Human-readable display label (e.g. "Commercial Delivery Van #4")
    display_name: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
    )

    # Battery pack model name or chemistry description (e.g. "16S Li-Ion 60V Pack")
    battery_pack_name: Mapped[Optional[str]] = mapped_column(
        String(128),
        nullable=True,
    )

    # Voltage specifications (V) - genuinely optional
    nominal_voltage_v: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    minimum_voltage_v: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    maximum_voltage_v: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Battery capacity specifications (kWh) - genuinely optional
    battery_capacity_kwh: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    usable_capacity_kwh: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Thermal safety thresholds (°C) - genuinely optional
    temperature_warning_c: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    temperature_critical_c: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Current limits (A) - genuinely optional
    maximum_discharge_current_a: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Telemetry source type: simulator, uploaded_file, hardware, dataset
    data_source_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="simulator",
    )

    # Timestamps (UTC)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
