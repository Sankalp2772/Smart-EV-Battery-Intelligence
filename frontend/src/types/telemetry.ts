/**
 * TypeScript interfaces reflecting FastAPI Pydantic schemas.
 */

export interface TelemetryRecord {
  id: string
  vehicle_id: string
  timestamp: string
  voltage: number
  current: number
  instantaneous_power_kw: number
  battery_temperature: number
  soc: number
  speed: number
  odometer?: number | null
  ambient_temperature?: number | null
  data_source: string
  created_at: string
}

export interface PaginatedTelemetry {
  items: TelemetryRecord[]
  total: number
  page: number
  page_size: number
  total_pages: number
}

export interface DatabaseHealth {
  status: 'connected' | 'disconnected'
  database_type?: string | null
  details?: string | null
}

export interface MQTTHealth {
  enabled: boolean
  connected: boolean
  broker_host?: string | null
  broker_port?: number | null
  subscription_topic?: string | null
  messages_received: number
  messages_ingested: number
  messages_failed: number
  reconnect_count?: number
  queue_size?: number
  queue_dropped?: number
  last_message_at?: string | null
}

export interface HealthStatus {
  status: 'healthy' | 'degraded'
  service: string
  version: string
  environment: string
  database: DatabaseHealth
  mqtt?: MQTTHealth | null
  timestamp: string
}

export interface ForecastEvaluationMetrics {
  horizon_steps: number
  train_samples: number
  test_samples: number
  model_mae: number
  model_rmse: number
  baseline_persistence_mae: number
  baseline_persistence_rmse: number
  mae_improvement_percent: number
  data_provenance: string
  notes: string
}

export interface TemperatureForecast {
  current_temperature: number
  forecast_temperature: number
  forecast_horizon_steps: number
  predicted_delta_deg: number
  baseline_persistence_temperature: number
  evaluation_metrics?: ForecastEvaluationMetrics | null
}

export interface EnergySummary {
  vehicle_id?: string | null
  start_time?: string | null
  end_time?: string | null
  discharge_kwh: number
  charge_kwh: number
  net_energy_kwh: number
  duration_seconds: number
  active_driving_seconds: number
  active_charging_seconds: number
  idle_seconds: number
  avg_discharge_power_kw: number
  avg_charge_power_kw: number
  peak_discharge_power_kw: number
  peak_charge_power_kw: number
  integrated_intervals: number
  skipped_large_gaps: number
  data_quality_issues: string[]
}

export interface RangeEstimation {
  vehicle_id?: string | null
  is_available: boolean
  estimated_range_km?: number | null
  min_range_km?: number | null
  max_range_km?: number | null
  usable_energy_kwh?: number | null
  consumption_kwh_per_km?: number | null
  consumption_source: string
  battery_soc_percent?: number | null
  pack_capacity_kwh?: number | null
  explanation: string
  limitations: string[]
}

export interface AnomalyRecord {
  timestamp: string
  signal: string
  observed_value: number
  threshold_or_expected: number
  detection_method: 'rule_threshold' | 'isolation_forest' | string
  severity: 'low' | 'medium' | 'high' | 'critical'
  is_fault: boolean
  reason: string
}

export interface AnomalyScanResult {
  total_records_scanned: number
  anomaly_count: number
  fault_count: number
  is_clean: boolean
  anomalies: AnomalyRecord[]
  data_quality_issues: string[]
}

export interface VehicleProfile {
  id: string
  vehicle_id: string
  display_name: string
  battery_pack_name?: string | null
  nominal_voltage_v?: number | null
  minimum_voltage_v?: number | null
  maximum_voltage_v?: number | null
  battery_capacity_kwh?: number | null
  usable_capacity_kwh?: number | null
  temperature_warning_c?: number | null
  temperature_critical_c?: number | null
  maximum_discharge_current_a?: number | null
  data_source_type: string
  created_at: string
  updated_at: string
}

export interface VehicleProfileList {
  total: number
  items: VehicleProfile[]
}

export interface CsvUploadError {
  row: number | string
  error: string
  field?: string
}

export interface CsvUploadResponse {
  filename: string
  vehicle_id: string
  total_rows: number
  inserted_count: number
  duplicate_count: number
  invalid_rows: number
  errors: CsvUploadError[]
}

export interface SimulatorBurstRequest {
  vehicle_id: string
  record_count?: number
  count?: number
  mode?: 'mixed' | 'driving' | 'charging'
  interval_seconds?: number
}

export interface SimulatorBurstResponse {
  vehicle_id: string
  mode: string
  generated_count: number
  inserted_count: number
  duplicate_count: number
  latest_timestamp?: string | null
  total_generated?: number
  invalid_count?: number
  errors: { [key: string]: unknown }[]
}

export interface InternalResistanceEvent {
  timestamp: string
  delta_i_a: number
  delta_v_v: number
  resistance_mohm: number
  soc_pct?: number | null
  temp_c?: number | null
}

export interface DegradationTrendPoint {
  timestamp: string
  equivalent_full_cycles?: number | null
  capacity_retention_pct?: number | null
  internal_resistance_mohm?: number | null
  soh_pct?: number | null
}

export interface BatterySoHResponse {
  vehicle_id: string
  timestamp: string
  soh_percentage?: number | null
  capacity_retention_pct?: number | null
  estimated_capacity_ah?: number | null
  rated_capacity_ah?: number | null
  charge_throughput_ah: number
  discharge_throughput_ah: number
  equivalent_full_cycles?: number | null
  estimated_internal_resistance_mohm?: number | null
  resistance_transitions_analyzed: number
  health_classification: 'EXCELLENT' | 'GOOD' | 'DEGRADED' | 'REPLACE' | 'UNAVAILABLE'
  estimated_rul_cycles?: number | null
  rul_confidence?: 'HIGH' | 'MODERATE' | 'LOW' | 'UNAVAILABLE' | null
  data_quality_status: 'VALIDATED' | 'INSUFFICIENT_DATA' | 'NO_REFERENCE_CAPACITY'
  explanation?: string | null
  recent_resistance_events: InternalResistanceEvent[]
  degradation_history: DegradationTrendPoint[]
}

export interface VehicleProfilePayload {
  vehicle_id: string
  display_name: string
  battery_pack_name?: string | null
  nominal_voltage_v?: number | null
  minimum_voltage_v?: number | null
  maximum_voltage_v?: number | null
  battery_capacity_kwh?: number | null
  usable_capacity_kwh?: number | null
  temperature_warning_c?: number | null
  temperature_critical_c?: number | null
  maximum_discharge_current_a?: number | null
  data_source_type: 'simulator' | 'uploaded_file' | 'hardware' | 'dataset' | string
}

export interface BmsPowerLimitResponse {
  vehicle_id?: string | null
  is_available: boolean
  recommended_max_power_kw: number
  recommended_max_power_w: number
  recommended_max_current_a: number
  rated_max_power_kw: number
  current_power_kw: number
  current_power_w: number
  current_temperature_c: number
  predicted_temperature_c: number
  temp_limit_c: number
  temp_critical_c: number
  thermal_headroom_c: number
  derating_required: boolean
  derating_percent: number
  status: 'OPTIMAL' | 'CAUTION' | 'DERATE_REQUIRED' | 'CRITICAL_THROTTLE' | string
  method: string
  explanation: string
}

