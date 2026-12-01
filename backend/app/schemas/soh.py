"""Pydantic schemas for Battery State of Health (SoH) and degradation analytics."""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field


class InternalResistanceEvent(BaseModel):
    """A single high-confidence load-transition internal resistance observation."""

    timestamp: str = Field(..., description="Timestamp of the load transition")
    delta_i_a: float = Field(..., description="Current step magnitude in Amperes (|ΔI|)")
    delta_v_v: float = Field(..., description="Terminal voltage response in Volts (|ΔV|)")
    resistance_mohm: float = Field(..., description="Calculated pack internal resistance in milliohms (mΩ)")
    soc_pct: Optional[float] = Field(None, description="Battery SOC (%) during transition")
    temp_c: Optional[float] = Field(None, description="Battery temperature (°C) during transition")


class CapacityCycleEstimate(BaseModel):
    """Estimated capacity from a validated continuous charge or discharge cycle."""

    start_time: str
    end_time: str
    cycle_type: str = Field(..., description="'charge' or 'discharge'")
    delta_soc_pct: float = Field(..., description="Change in State of Charge observed")
    net_throughput_ah: float = Field(..., description="Coulomb counted charge integrated in Ah")
    estimated_full_capacity_ah: float = Field(..., description="Projected full pack capacity in Ah (Ah / (ΔSOC/100))")
    confidence: float = Field(..., description="Confidence score [0.0 - 1.0] based on ΔSOC coverage")


class DegradationTrendPoint(BaseModel):
    """Historical observation point for degradation tracking."""

    timestamp: str
    equivalent_full_cycles: Optional[float] = None
    capacity_retention_pct: Optional[float] = None
    internal_resistance_mohm: Optional[float] = None
    soh_pct: Optional[float] = None


class BatterySoHResponse(BaseModel):
    """Comprehensive battery State of Health (SoH) and degradation response."""

    model_config = ConfigDict(from_attributes=True)

    vehicle_id: str = Field(..., description="Vehicle or battery pack identifier")
    timestamp: str = Field(..., description="Assessment timestamp (ISO 8601 UTC)")

    # Core SoH Metrics
    soh_percentage: Optional[float] = Field(
        None,
        description="Validated Battery State of Health (%), null if insufficient cycle data",
        ge=0.0,
        le=120.0,
    )
    capacity_retention_pct: Optional[float] = Field(
        None,
        description="Estimated Present Capacity as % of Rated Capacity",
        ge=0.0,
        le=120.0,
    )
    estimated_capacity_ah: Optional[float] = Field(
        None,
        description="Estimated full pack capacity in Ampere-hours (Ah)",
    )
    rated_capacity_ah: Optional[float] = Field(
        None,
        description="Rated battery capacity in Ampere-hours (derived from kWh & nominal voltage or profile)",
    )

    # Throughput & Cycling
    charge_throughput_ah: float = Field(
        default=0.0,
        description="Total cumulative charge throughput delivered into pack (Ah)",
    )
    discharge_throughput_ah: float = Field(
        default=0.0,
        description="Total cumulative discharge throughput drawn from pack (Ah)",
    )
    equivalent_full_cycles: Optional[float] = Field(
        None,
        description="Equivalent full cycles completed (discharge_throughput_ah / rated_capacity_ah)",
    )

    # Internal Resistance
    estimated_internal_resistance_mohm: Optional[float] = Field(
        None,
        description="Median pack-level internal resistance in milliohms (mΩ) from valid load transitions",
    )
    resistance_transitions_analyzed: int = Field(
        default=0,
        description="Count of valid current step load transitions meeting stability criteria",
    )

    # Health Classification
    health_classification: str = Field(
        ...,
        description="Health status: EXCELLENT (>=90%), GOOD (80-89%), DEGRADED (70-79%), REPLACE (<70%), or UNAVAILABLE",
    )

    # Remaining Useful Life
    estimated_rul_cycles: Optional[int] = Field(
        None,
        description="Estimated remaining equivalent full cycles until 80% end-of-life threshold, when validated",
    )
    rul_confidence: Optional[str] = Field(
        None,
        description="RUL estimation reliability: 'HIGH', 'MODERATE', 'LOW', or 'UNAVAILABLE'",
    )

    # Provenance & Data Quality
    data_quality_status: str = Field(
        ...,
        description="'VALIDATED', 'INSUFFICIENT_DATA', or 'NO_REFERENCE_CAPACITY'",
    )
    explanation: Optional[str] = Field(
        None,
        description="Human-readable explanation of calculations, assumptions, or why metrics are unavailable",
    )

    # Supporting Diagnostics
    recent_resistance_events: List[InternalResistanceEvent] = Field(
        default_factory=list,
        description="Recent validated load-step resistance measurements",
    )
    degradation_history: List[DegradationTrendPoint] = Field(
        default_factory=list,
        description="Historical trend points of SoH and resistance over cycles/time",
    )
