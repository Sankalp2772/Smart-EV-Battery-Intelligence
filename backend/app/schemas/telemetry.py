"""Pydantic schemas and validation rules for EV Battery Telemetry."""

from datetime import datetime, timezone
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


def calculate_instantaneous_power_kw(voltage: float, current: float) -> float:
    """
    Calculate instantaneous electrical power in kilowatts (kW).

    Sign Convention:
    ----------------
    - voltage: Battery terminal voltage in Volts (V), always positive (> 0).
    - current: Battery pack current in Amperes (A).
        * Current > 0 A: Discharging. Power flows OUT of the battery to the vehicle
          traction inverter and auxiliary systems. Instantaneous power is POSITIVE (> 0 kW).
        * Current < 0 A: Charging or Regenerative Braking. Power flows INTO the battery
          from an EV charger or regenerative braking motor. Instantaneous power is NEGATIVE (< 0 kW).
        * Current == 0 A: Pack at rest / idle. Instantaneous power is ZERO (0.0 kW).

    Distinction from Energy:
    ------------------------
    Instantaneous power represents the instantaneous rate of electrical energy transfer (kW)
    at the exact timestamp of measurement. It is NOT integrated over time and does NOT
    represent accumulated electrical energy (kWh).
    """
    return round((voltage * current) / 1000.0, 4)


class TelemetryBase(BaseModel):
    """Base telemetry fields shared across creation and responses."""

    vehicle_id: str = Field(
        ...,
        min_length=1,
        max_length=64,
        description="Unique vehicle or battery pack identifier",
        examples=["EV-BAT-001"],
    )
    timestamp: datetime = Field(
        ...,
        description="Telemetry observation timestamp (ISO 8601 UTC)",
        examples=["2026-10-29T10:00:00Z"],
    )
    voltage: float = Field(
        ...,
        gt=0.0,
        le=1200.0,
        description="Battery pack voltage in Volts (V). Must be strictly positive (> 0 V).",
        examples=[398.5],
    )
    current: float = Field(
        ...,
        ge=-1000.0,
        le=1000.0,
        description="Battery pack current in Amperes (A). Positive = discharge, Negative = charge/regen.",
        examples=[45.2],
    )
    battery_temperature: float = Field(
        ...,
        ge=-50.0,
        le=120.0,
        description="Battery pack temperature in degrees Celsius (°C). Valid range: -50°C to 120°C.",
        examples=[28.4],
    )
    soc: float = Field(
        ...,
        ge=0.0,
        le=100.0,
        description="State of Charge (SOC) percentage (0.0% to 100.0%).",
        examples=[82.5],
    )
    speed: float = Field(
        ...,
        ge=0.0,
        le=400.0,
        description="Vehicle ground speed in km/h. Cannot be negative.",
        examples=[65.0],
    )
    odometer: Optional[float] = Field(
        default=None,
        ge=0.0,
        description="Optional total odometer reading in kilometers (km).",
        examples=[14250.8],
    )
    ambient_temperature: Optional[float] = Field(
        default=None,
        ge=-60.0,
        le=70.0,
        description="Optional ambient air temperature in degrees Celsius (°C).",
        examples=[22.0],
    )
    data_source: Optional[str] = Field(
        default="simulator",
        max_length=32,
        description="Data-source label: simulator, hardware, or dataset.",
        examples=["simulator"],
    )

    @field_validator("vehicle_id")
    @classmethod
    def validate_vehicle_id_not_empty(cls, v: str) -> str:
        trimmed = v.strip()
        if not trimmed:
            raise ValueError("vehicle_id cannot be empty or blank")
        return trimmed

    @field_validator("timestamp")
    @classmethod
    def standardize_timestamp_utc(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            return v.replace(tzinfo=timezone.utc)
        return v.astimezone(timezone.utc)


class TelemetryCreate(TelemetryBase):
    """Payload schema for single telemetry record ingestion."""
    pass


class TelemetryResponse(TelemetryBase):
    """Schema for telemetry record returned by the API."""

    id: str = Field(..., description="Unique record identifier (UUID)")
    instantaneous_power_kw: float = Field(
        ...,
        description="Computed instantaneous electrical power in kW (P = V * I / 1000). Positive = discharge, Negative = charge.",
    )
    created_at: datetime = Field(..., description="Ingestion timestamp in UTC")

    model_config = ConfigDict(from_attributes=True)


class TelemetryBatchCreate(BaseModel):
    """Payload schema for batch telemetry ingestion."""

    records: List[TelemetryCreate] = Field(
        ...,
        min_length=1,
        max_length=500,
        description="List of telemetry records (1 to 500 records per batch)",
    )


class TelemetryBatchResponse(BaseModel):
    """Response summary for batch ingestion."""

    total_received: int
    inserted_count: int
    failed_count: int
    errors: List[dict] = Field(default_factory=list)


class PaginatedTelemetryResponse(BaseModel):
    """Paginated collection of telemetry records."""

    items: List[TelemetryResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
