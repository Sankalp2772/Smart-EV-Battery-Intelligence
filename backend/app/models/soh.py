"""SQLAlchemy 2.0 ORM model for Battery State of Health (SoH) and degradation observations."""

import uuid
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import (
    String,
    Float,
    DateTime,
    Index,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column
from backend.app.db.base import Base


class BatterySoHRecord(Base):
    """
    SQLAlchemy ORM Model representing a validated Battery State of Health (SoH) observation point.
    
    Tracks capacity retention, equivalent cycle counts, internal resistance,
    and remaining useful life (RUL) projections derived from verified drive/charge cycles.
    """

    __tablename__ = "battery_soh_records"

    # Unique record identifier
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

    # Observation timestamp (UTC)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
        default=lambda: datetime.now(timezone.utc),
    )

    # Estimated present capacity in Ampere-hours (Ah)
    estimated_capacity_ah: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Rated reference capacity in Ampere-hours (Ah) from vehicle profile
    rated_capacity_ah: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Capacity retention percentage = (estimated_capacity_ah / rated_capacity_ah) * 100
    capacity_retention_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Capacity-based SoH percentage (when validated)
    soh_percentage: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Estimated pack internal resistance in milliohms (mOhm)
    internal_resistance_mohm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Cumulative charge and discharge throughput in Ampere-hours (Ah)
    charge_throughput_ah: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    discharge_throughput_ah: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    # Equivalent full cycles = discharge_throughput_ah / rated_capacity_ah
    equivalent_full_cycles: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Health classification: EXCELLENT, GOOD, DEGRADED, REPLACE, or UNAVAILABLE
    health_classification: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="UNAVAILABLE",
    )

    # Estimated Remaining Useful Life in equivalent full cycles (to 80% capacity retention)
    estimated_rul_cycles: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Data quality and reliability status: VALIDATED, INSUFFICIENT_DATA, UNCALIBRATED
    data_quality_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="INSUFFICIENT_DATA",
    )

    # Estimation method / Provenance notes
    estimation_method: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="coulomb_counting_ocv_cycle",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        Index("idx_soh_vehicle_timestamp", "vehicle_id", "timestamp"),
    )
