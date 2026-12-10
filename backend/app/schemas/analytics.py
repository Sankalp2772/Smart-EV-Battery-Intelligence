"""Pydantic schemas for Machine Learning and Analytics API endpoints."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from backend.app.schemas.telemetry import TelemetryCreate


class TemperatureForecastRequest(BaseModel):
    """Request payload for temperature forecasting."""

    vehicle_id: Optional[str] = Field(None, description="Target vehicle ID to query recent telemetry from DB")
    records: Optional[List[TelemetryCreate]] = Field(
        None,
        description="Explicit telemetry sequence (minimum 5 samples) if vehicle_id is not queried from DB",
    )
    horizon_steps: int = Field(5, ge=1, le=60, description="Forecast horizon steps ahead")


class TemperatureForecastResponse(BaseModel):
    """Response containing predicted temperature and baseline benchmark."""

    current_temperature: float = Field(..., description="Current battery temperature (°C)")
    forecast_temperature: float = Field(..., description="Predicted battery temperature (°C) H steps ahead")
    forecast_horizon_steps: int = Field(..., description="Horizon steps into the future")
    predicted_delta_deg: float = Field(..., description="Predicted temperature change (°C)")
    baseline_persistence_temperature: float = Field(..., description="Persistence baseline forecast (current temp)")
    evaluation_metrics: Optional[Dict[str, Any]] = Field(
        None, description="Held-out validation metrics (MAE, RMSE, baseline comparisons)"
    )


class EnergySummaryResponse(BaseModel):
    """Response containing integrated energy metrics over a time window."""

    vehicle_id: Optional[str] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    discharge_kwh: float = Field(..., description="Integrated energy drawn from battery (kWh)")
    charge_kwh: float = Field(..., description="Integrated energy delivered into battery via charging/regen (kWh)")
    net_energy_kwh: float = Field(..., description="Net energy consumed: discharge - charge (kWh)")
    duration_seconds: float = Field(..., description="Total elapsed observation span in seconds")
    active_driving_seconds: float = Field(..., description="Time spent actively discharging/driving (s)")
    active_charging_seconds: float = Field(..., description="Time spent charging/regenerating (s)")
    idle_seconds: float = Field(..., description="Time spent at rest/idle (s)")
    avg_discharge_power_kw: float = Field(..., description="Mean power during active discharge (kW)")
    avg_charge_power_kw: float = Field(..., description="Mean power during active charge (kW)")
    peak_discharge_power_kw: float = Field(..., description="Maximum instantaneous discharge power (kW)")
    peak_charge_power_kw: float = Field(..., description="Maximum instantaneous charging power (kW)")
    integrated_intervals: int = Field(..., description="Number of valid intervals integrated")
    skipped_large_gaps: int = Field(..., description="Number of large gaps skipped (e.g. key-off)")
    data_quality_issues: List[str] = Field(default_factory=list, description="Diagnostic data quality notes")


class RangeEstimationResponse(BaseModel):
    """Response for remaining vehicle driving range estimation."""

    vehicle_id: Optional[str] = None
    is_available: bool = Field(..., description="Whether a defensible range could be calculated")
    estimated_range_km: Optional[float] = Field(None, description="Estimated remaining distance in km")
    min_range_km: Optional[float] = Field(None, description="Conservative range bound (-15%)")
    max_range_km: Optional[float] = Field(None, description="Optimistic range bound (+15%)")
    usable_energy_kwh: Optional[float] = Field(None, description="Available usable battery energy (kWh)")
    consumption_kwh_per_km: Optional[float] = Field(None, description="Consumption rate applied (kWh/km)")
    consumption_source: str = Field("unavailable", description="Rate source: 'empirical_driving', 'baseline_fallback', or 'unavailable'")
    battery_soc_percent: Optional[float] = Field(None, description="Current State of Charge (%)")
    pack_capacity_kwh: Optional[float] = Field(None, description="Battery pack nominal capacity (kWh)")
    explanation: str = Field(..., description="Explanatory statement of calculation or reason if unavailable")
    limitations: List[str] = Field(default_factory=list, description="Model assumptions and operating limitations")


class AnomalyScanRequest(BaseModel):
    """Request payload for anomaly and fault scanning."""

    vehicle_id: Optional[str] = Field(None, description="Target vehicle ID to query from DB")
    records: Optional[List[TelemetryCreate]] = Field(
        None, description="Explicit telemetry records to scan if not queried from DB"
    )


class AnomalyScanResponse(BaseModel):
    """Response detailing detected operational anomalies and critical faults."""

    total_records_scanned: int
    anomaly_count: int
    fault_count: int
    is_clean: bool = Field(..., description="True if no anomalies or faults were found")
    anomalies: List[Dict[str, Any]] = Field(default_factory=list, description="List of detected anomalies")
    data_quality_issues: List[str] = Field(default_factory=list, description="Quality diagnostics of input")


class BmsPowerLimitResponse(BaseModel):
    """Response specifying recommended BMS power limit to prevent thermal limit breach."""

    vehicle_id: Optional[str] = None
    is_available: bool = True
    recommended_max_power_kw: float
    recommended_max_power_w: float
    recommended_max_current_a: float
    rated_max_power_kw: float
    current_power_kw: float
    current_power_w: float
    current_temperature_c: float
    predicted_temperature_c: float
    temp_limit_c: float
    temp_critical_c: float
    thermal_headroom_c: float
    derating_required: bool
    derating_percent: float
    status: str
    method: str
    explanation: str
