"""Pydantic schemas and validation rules for Vehicle and Battery Profiles."""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class VehicleProfileBase(BaseModel):
    """Base fields for a vehicle/battery engineering profile."""

    vehicle_id: str = Field(
        ...,
        min_length=1,
        max_length=64,
        description="Unique vehicle or battery pack identifier matching telemetry records",
        examples=["SIM-EV-001"],
    )
    display_name: str = Field(
        ...,
        min_length=1,
        max_length=128,
        description="Human-readable label for dashboard and reports",
        examples=["Simulated 400V Fleet EV"],
    )
    battery_pack_name: Optional[str] = Field(
        default=None,
        max_length=128,
        description="Battery pack model name or chemistry description",
        examples=["100S2P Li-Ion Pack"],
    )

    # Voltage bounds (V)
    nominal_voltage_v: Optional[float] = Field(
        default=None,
        gt=0.0,
        le=1200.0,
        description="Nominal operating pack voltage (V)",
        examples=[400.0],
    )
    minimum_voltage_v: Optional[float] = Field(
        default=None,
        gt=0.0,
        le=1200.0,
        description="Minimum safe cutoff discharge voltage (V)",
        examples=[300.0],
    )
    maximum_voltage_v: Optional[float] = Field(
        default=None,
        gt=0.0,
        le=1200.0,
        description="Maximum full-charge voltage (V)",
        examples=[420.0],
    )

    # Capacity specifications (kWh)
    battery_capacity_kwh: Optional[float] = Field(
        default=None,
        gt=0.0,
        le=500.0,
        description="Nominal battery pack energy capacity (kWh)",
        examples=[60.0],
    )
    usable_capacity_kwh: Optional[float] = Field(
        default=None,
        gt=0.0,
        le=500.0,
        description="Usable battery energy capacity (kWh)",
        examples=[57.0],
    )

    # Thermal safety thresholds (°C)
    temperature_warning_c: Optional[float] = Field(
        default=None,
        ge=-40.0,
        le=100.0,
        description="Elevated temperature warning threshold (°C)",
        examples=[45.0],
    )
    temperature_critical_c: Optional[float] = Field(
        default=None,
        ge=-20.0,
        le=120.0,
        description="Critical over-temperature fault cutoff (°C)",
        examples=[55.0],
    )

    # Current limits (A)
    maximum_discharge_current_a: Optional[float] = Field(
        default=None,
        gt=0.0,
        le=1000.0,
        description="Continuous maximum discharge current rating (A)",
        examples=[250.0],
    )

    # Telemetry data source category
    data_source_type: str = Field(
        default="simulator",
        max_length=32,
        description="Source classification: simulator, uploaded_file, hardware, dataset",
        examples=["simulator"],
    )

    @field_validator("vehicle_id", "display_name")
    @classmethod
    def validate_non_empty(cls, v: str) -> str:
        trimmed = v.strip()
        if not trimmed:
            raise ValueError("Field cannot be empty or whitespace only")
        return trimmed

    @field_validator("data_source_type")
    @classmethod
    def validate_data_source_type(cls, v: str) -> str:
        allowed = {"simulator", "uploaded_file", "hardware", "dataset"}
        cleaned = v.strip().lower()
        if cleaned not in allowed:
            raise ValueError(f"data_source_type must be one of {allowed}, got '{v}'")
        return cleaned

    @model_validator(mode="after")
    def validate_engineering_constraints(self) -> "VehicleProfileBase":
        # 1. minimum_voltage_v must be less than maximum_voltage_v when both exist
        if self.minimum_voltage_v is not None and self.maximum_voltage_v is not None:
            if self.minimum_voltage_v >= self.maximum_voltage_v:
                raise ValueError(
                    f"minimum_voltage_v ({self.minimum_voltage_v}V) must be strictly less than "
                    f"maximum_voltage_v ({self.maximum_voltage_v}V)"
                )

        # 2. nominal voltage should sit between min and max when provided
        if self.nominal_voltage_v is not None:
            if self.minimum_voltage_v is not None and self.nominal_voltage_v <= self.minimum_voltage_v:
                raise ValueError(
                    f"nominal_voltage_v ({self.nominal_voltage_v}V) must be greater than "
                    f"minimum_voltage_v ({self.minimum_voltage_v}V)"
                )
            if self.maximum_voltage_v is not None and self.nominal_voltage_v >= self.maximum_voltage_v:
                raise ValueError(
                    f"nominal_voltage_v ({self.nominal_voltage_v}V) must be less than "
                    f"maximum_voltage_v ({self.maximum_voltage_v}V)"
                )

        # 3. usable capacity must not exceed total capacity when both exist
        if self.usable_capacity_kwh is not None and self.battery_capacity_kwh is not None:
            if self.usable_capacity_kwh > self.battery_capacity_kwh:
                raise ValueError(
                    f"usable_capacity_kwh ({self.usable_capacity_kwh} kWh) cannot exceed "
                    f"total battery_capacity_kwh ({self.battery_capacity_kwh} kWh)"
                )

        # 4. warning temperature must not exceed critical temperature when both exist
        if self.temperature_warning_c is not None and self.temperature_critical_c is not None:
            if self.temperature_warning_c >= self.temperature_critical_c:
                raise ValueError(
                    f"temperature_warning_c ({self.temperature_warning_c}°C) must be strictly less than "
                    f"temperature_critical_c ({self.temperature_critical_c}°C)"
                )

        return self


class VehicleProfileCreate(VehicleProfileBase):
    """Payload schema for creating a new vehicle/battery profile."""
    pass


class VehicleProfileUpdate(BaseModel):
    """Payload schema for updating an existing vehicle/battery profile."""

    display_name: Optional[str] = Field(default=None, min_length=1, max_length=128)
    battery_pack_name: Optional[str] = Field(default=None, max_length=128)
    nominal_voltage_v: Optional[float] = Field(default=None, gt=0.0, le=1200.0)
    minimum_voltage_v: Optional[float] = Field(default=None, gt=0.0, le=1200.0)
    maximum_voltage_v: Optional[float] = Field(default=None, gt=0.0, le=1200.0)
    battery_capacity_kwh: Optional[float] = Field(default=None, gt=0.0, le=500.0)
    usable_capacity_kwh: Optional[float] = Field(default=None, gt=0.0, le=500.0)
    temperature_warning_c: Optional[float] = Field(default=None, ge=-40.0, le=100.0)
    temperature_critical_c: Optional[float] = Field(default=None, ge=-20.0, le=120.0)
    maximum_discharge_current_a: Optional[float] = Field(default=None, gt=0.0, le=1000.0)
    data_source_type: Optional[str] = Field(default=None, max_length=32)

    @field_validator("display_name")
    @classmethod
    def validate_non_empty(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            trimmed = v.strip()
            if not trimmed:
                raise ValueError("display_name cannot be empty or whitespace only")
            return trimmed
        return None

    @field_validator("data_source_type")
    @classmethod
    def validate_data_source_type(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            allowed = {"simulator", "uploaded_file", "hardware", "dataset"}
            cleaned = v.strip().lower()
            if cleaned not in allowed:
                raise ValueError(f"data_source_type must be one of {allowed}, got '{v}'")
            return cleaned
        return None

    @model_validator(mode="after")
    def validate_engineering_constraints(self) -> "VehicleProfileUpdate":
        if self.minimum_voltage_v is not None and self.maximum_voltage_v is not None:
            if self.minimum_voltage_v >= self.maximum_voltage_v:
                raise ValueError("minimum_voltage_v must be strictly less than maximum_voltage_v")

        if self.usable_capacity_kwh is not None and self.battery_capacity_kwh is not None:
            if self.usable_capacity_kwh > self.battery_capacity_kwh:
                raise ValueError("usable_capacity_kwh cannot exceed total battery_capacity_kwh")

        if self.temperature_warning_c is not None and self.temperature_critical_c is not None:
            if self.temperature_warning_c >= self.temperature_critical_c:
                raise ValueError("temperature_warning_c must be strictly less than temperature_critical_c")

        return self


class VehicleProfileResponse(VehicleProfileBase):
    """Response schema representing a persisted vehicle/battery profile."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    created_at: datetime
    updated_at: datetime


class VehicleProfileListResponse(BaseModel):
    """Response schema containing a list of vehicle profiles."""

    total: int
    items: list[VehicleProfileResponse]
