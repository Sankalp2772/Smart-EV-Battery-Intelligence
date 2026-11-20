"""SQLAlchemy 2.0 ORM model for EV Battery Telemetry records."""

import uuid
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import (
    String,
    Float,
    DateTime,
    Index,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column
from backend.app.db.base import Base


class TelemetryRecord(Base):
    """
    SQLAlchemy ORM Model representing an instantaneous EV battery telemetry point.

    Power Sign Convention:
    - instantaneous_power_kw = (voltage * current) / 1000.0
    - Current > 0: Discharging (power delivered by battery to vehicle/load -> power_kw > 0)
    - Current < 0: Charging / Regenerative Braking (power received into battery -> power_kw < 0)
    - Current == 0: Idle (power_kw == 0)
    Note: Instantaneous power in kilowatts (kW) measures the instantaneous rate of energy transfer,
    NOT accumulated energy (kWh).
    """

    __tablename__ = "telemetry_records"

    # Unique record identifier (UUID string)
    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
        index=True,
    )

    # Vehicle / battery pack identifier
    vehicle_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
    )

    # Telemetry timestamp (UTC)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )

    # Core electrical & thermal telemetry
    voltage: Mapped[float] = mapped_column(Float, nullable=False)
    current: Mapped[float] = mapped_column(Float, nullable=False)
    instantaneous_power_kw: Mapped[float] = mapped_column(Float, nullable=False)
    battery_temperature: Mapped[float] = mapped_column(Float, nullable=False)
    soc: Mapped[float] = mapped_column(Float, nullable=False)

    # Vehicle operational telemetry
    speed: Mapped[float] = mapped_column(Float, nullable=False)
    odometer: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ambient_temperature: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Source metadata
    data_source: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="simulator",
    )

    # System ingestion timestamp
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    __table_args__ = (
        # Ensure duplicate telemetry for the same vehicle at the exact same timestamp is rejected
        UniqueConstraint("vehicle_id", "timestamp", name="uq_vehicle_timestamp"),
        # Optimized composite index for queries filtering by vehicle and ordering by timestamp descending
        Index("ix_vehicle_timestamp_desc", "vehicle_id", text("timestamp DESC")),
    )
