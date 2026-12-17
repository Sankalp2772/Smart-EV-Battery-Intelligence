"""Pydantic schemas for Electric Buggy Auth, Battery Profiles, MQTT, Analysis, Predictions & Alerts."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator


# ==============================================================================
# Authentication Schemas
# ==============================================================================
class UserRegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(default="Buggy Engineer", min_length=1, max_length=128)


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    email: EmailStr
    reset_token: str = Field(..., min_length=6)
    new_password: str = Field(..., min_length=8, max_length=128)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    email: str
    full_name: str
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# ==============================================================================
# Battery Configuration Schemas (Section 5)
# ==============================================================================
class ElectricalLimitsSchema(BaseModel):
    max_continuous_discharge_a: float = Field(..., gt=0.0, le=2000.0)
    max_peak_discharge_a: float = Field(..., gt=0.0, le=3000.0)
    max_charge_current_a: float = Field(..., gt=0.0, le=1000.0)
    max_discharge_power_kw: float = Field(..., gt=0.0, le=1000.0)


class ThermalLimitsSchema(BaseModel):
    max_cell_temp_c: float = Field(..., ge=20.0, le=100.0)
    warning_temp_c: float = Field(..., ge=15.0, le=95.0)
    critical_temp_c: float = Field(..., ge=20.0, le=105.0)
    max_sensor_delta_c: float = Field(default=8.0, gt=0.0, le=50.0)
    sensor_count: int = Field(default=1, ge=1, le=32)
    sensor_locations: List[str] = Field(default_factory=lambda: ["pack_center"])
    ambient_sensor_available: bool = True

    @model_validator(mode="after")
    def validate_thermal_bounds(self) -> "ThermalLimitsSchema":
        if self.warning_temp_c >= self.critical_temp_c:
            raise ValueError("warning_temp_c must be strictly less than critical_temp_c")
        return self


class CoolingConfigurationSchema(BaseModel):
    cooling_type: str = Field(default="natural_air", max_length=64)
    airflow_notes: Optional[str] = Field(default=None, max_length=255)


class BmsConfigurationSchema(BaseModel):
    manufacturer: Optional[str] = Field(default=None, max_length=128)
    model: Optional[str] = Field(default=None, max_length=128)
    bms_temp_limit_c: Optional[float] = Field(default=None, ge=0.0, le=120.0)


class ThermalModelParamsSchema(BaseModel):
    internal_resistance_ohm: Optional[float] = Field(default=None, gt=0.0, le=5.0)
    thermal_mass_j_per_k: Optional[float] = Field(default=None, gt=10.0, le=500000.0)
    cooling_coeff_w_per_k: Optional[float] = Field(default=None, ge=0.0, le=1000.0)
    calibrated: bool = False
    calibration_source: Optional[str] = None


class BatteryProfileCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    chemistry: str = Field(..., min_length=1, max_length=64)
    cell_manufacturer: Optional[str] = Field(default=None, max_length=128)
    cell_model: Optional[str] = Field(default=None, max_length=128)
    series_count: int = Field(..., ge=1, le=300)
    parallel_count: int = Field(..., ge=1, le=200)
    nominal_cell_voltage: float = Field(..., gt=1.0, le=5.0)
    max_cell_voltage: float = Field(..., gt=1.5, le=5.5)
    min_cell_voltage: float = Field(..., gt=0.5, le=4.5)
    nominal_voltage: float = Field(..., gt=3.0, le=1500.0)
    max_pack_voltage: float = Field(..., gt=3.0, le=1600.0)
    nominal_capacity: float = Field(..., gt=0.5, le=2000.0)
    total_energy_kwh: float = Field(..., gt=0.05, le=500.0)
    electrical_limits: ElectricalLimitsSchema
    thermal_limits: ThermalLimitsSchema
    cooling_configuration: CoolingConfigurationSchema = Field(default_factory=CoolingConfigurationSchema)
    bms_configuration: BmsConfigurationSchema = Field(default_factory=BmsConfigurationSchema)
    thermal_model_params: ThermalModelParamsSchema = Field(default_factory=ThermalModelParamsSchema)

    @model_validator(mode="after")
    def validate_cell_and_pack_voltages(self) -> "BatteryProfileCreate":
        if not (self.min_cell_voltage < self.nominal_cell_voltage < self.max_cell_voltage):
            raise ValueError("Cell voltage must satisfy: min_cell_voltage < nominal_cell_voltage < max_cell_voltage")
        if self.nominal_voltage >= self.max_pack_voltage:
            raise ValueError("nominal_voltage must be strictly less than max_pack_voltage")
        return self


class BatteryProfileUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=128)
    chemistry: Optional[str] = None
    cell_manufacturer: Optional[str] = None
    cell_model: Optional[str] = None
    series_count: Optional[int] = Field(default=None, ge=1, le=300)
    parallel_count: Optional[int] = Field(default=None, ge=1, le=200)
    nominal_cell_voltage: Optional[float] = None
    max_cell_voltage: Optional[float] = None
    min_cell_voltage: Optional[float] = None
    nominal_voltage: Optional[float] = None
    max_pack_voltage: Optional[float] = None
    nominal_capacity: Optional[float] = None
    total_energy_kwh: Optional[float] = None
    electrical_limits: Optional[ElectricalLimitsSchema] = None
    thermal_limits: Optional[ThermalLimitsSchema] = None
    cooling_configuration: Optional[CoolingConfigurationSchema] = None
    bms_configuration: Optional[BmsConfigurationSchema] = None
    thermal_model_params: Optional[ThermalModelParamsSchema] = None
    is_active: Optional[bool] = None


class BatteryProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    user_id: str
    name: str
    chemistry: str
    cell_manufacturer: Optional[str] = None
    cell_model: Optional[str] = None
    series_count: int
    parallel_count: int
    nominal_cell_voltage: float
    max_cell_voltage: float
    min_cell_voltage: float
    nominal_voltage: float
    max_pack_voltage: float
    nominal_capacity: float
    total_energy_kwh: float
    electrical_limits: Dict[str, Any]
    thermal_limits: Dict[str, Any]
    cooling_configuration: Dict[str, Any]
    bms_configuration: Dict[str, Any]
    thermal_model_params: Dict[str, Any]
    is_active: bool
    created_at: datetime
    updated_at: datetime


# ==============================================================================
# MQTT Configuration Schemas (Section 7)
# ==============================================================================
class MqttConfigRequest(BaseModel):
    broker_host: str = Field(..., min_length=1, max_length=255)
    broker_port: int = Field(default=8883, ge=1, le=65535)
    username: Optional[str] = Field(default="", max_length=255)
    password: Optional[str] = Field(default=None, max_length=255)
    base_topic: str = Field(default="bajacar/motor/", min_length=1, max_length=128)
    client_id: str = Field(default="buggy-thermal-backend", min_length=1, max_length=128)
    use_tls: bool = True
    battery_profile_id: Optional[str] = None
    topic_mappings: Dict[str, str] = Field(
        default_factory=lambda: {
            "battery_temp": "bajacar/motor/battery_temp",
            "battery_temp_1": "bajacar/motor/battery_temp_1",
            "battery_temp_2": "bajacar/motor/battery_temp_2",
            "battery_temp_3": "bajacar/motor/battery_temp_3",
        }
    )


class MqttConfigResponse(BaseModel):
    broker_host: str
    broker_port: int
    username: Optional[str] = None
    has_password: bool = False
    base_topic: str
    client_id: str
    use_tls: bool
    topic_mappings: Dict[str, str]


class MqttStatusResponse(BaseModel):
    status: str  # connected | disconnected | reconnecting | auth_failed | broker_unavailable
    connected: bool
    broker_host: Optional[str] = None
    broker_port: Optional[int] = None
    base_topic: str = "bajacar/motor/"
    use_tls: bool = True
    messages_received: int = 0
    unmapped_topics: List[str] = Field(default_factory=list)
    connected_temp_sensors: List[str] = Field(default_factory=list)
    battery_temp_available: bool = False
    last_updated: Optional[str] = None
    last_error: Optional[str] = None
    latest_data: Dict[str, Any] = Field(default_factory=dict)


class MqttTestPayloadRequest(BaseModel):
    simulate_messages: bool = False
    battery_profile_id: Optional[str] = None
    include_battery_temp: bool = True
    voltage: float = 51.8
    current: float = 42.0
    battery_temp: float = 34.5
    motor_temp: float = 48.0
    ctrl_temp: float = 41.0
    soc: float = 78.0
    speed: float = 32.0
    rpm: float = 2100.0


# ==============================================================================
# Autonomous Pit-Crew Thermal Triage Agent Schemas
# ==============================================================================
class AgentTriageTriggerRequest(BaseModel):
    battery_profile_id: Optional[str] = None
    alert_id: Optional[str] = None
    window_minutes: int = Field(default=15, ge=1, le=180)
    engineer_feedback: Optional[str] = Field(default=None, max_length=1000)


class AgentDecisionRequest(BaseModel):
    note: Optional[str] = Field(default=None, max_length=1000)
    acknowledge_linked_alerts: bool = True


class AgentRerunFeedbackRequest(BaseModel):
    feedback: str = Field(..., min_length=3, max_length=1000)
    window_minutes: int = Field(default=15, ge=1, le=180)


class AgentTriageRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: Optional[str] = None
    battery_profile_id: Optional[str] = None
    trigger_source: str
    alert_ids_json: List[str] = Field(default_factory=list)
    status: str
    root_cause: str
    severity: str
    diagnosis_summary: str
    tool_trace_json: List[Dict[str, Any]] = Field(default_factory=list)
    what_if_matrix_json: List[Dict[str, Any]] = Field(default_factory=list)
    proposed_action_json: Dict[str, Any] = Field(default_factory=dict)
    llm_mode: str
    reviewed_by: Optional[str] = None
    review_note: Optional[str] = None
    created_at: datetime
    updated_at: datetime
