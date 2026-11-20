/**
 * Clearly labelled synthetic test fixtures for frontend component verification.
 */

import {
  HealthStatus,
  TelemetryRecord,
  TemperatureForecast,
  EnergySummary,
  RangeEstimation,
  AnomalyScanResult,
} from '../types/telemetry'

export const syntheticHealthyStatus: HealthStatus = {
  status: 'healthy',
  service: 'Smart EV Battery Intelligence API',
  version: '0.4.0',
  environment: 'testing',
  database: {
    status: 'connected',
    database_type: 'sqlite',
    details: 'Synthetic test database probe active',
  },
  timestamp: '2026-10-29T12:00:00Z',
}

export const syntheticDegradedStatus: HealthStatus = {
  status: 'degraded',
  service: 'Smart EV Battery Intelligence API',
  version: '0.4.0',
  environment: 'testing',
  database: {
    status: 'disconnected',
    database_type: 'postgresql',
    details: 'Database offline',
  },
  timestamp: '2026-10-29T12:00:00Z',
}

export const syntheticLatestTelemetry: TelemetryRecord = {
  id: 'sync-uuid-001',
  vehicle_id: 'TEST-EV-001',
  timestamp: '2026-10-29T12:00:00Z',
  voltage: 395.5,
  current: 45.0,
  instantaneous_power_kw: 17.7975,
  battery_temperature: 28.5,
  soc: 82.0,
  speed: 65.0,
  odometer: 14250.0,
  ambient_temperature: 22.0,
  data_source: 'simulator_synthetic_fixture',
  created_at: '2026-10-29T12:00:01Z',
}

export const syntheticTelemetryHistory: TelemetryRecord[] = Array.from({ length: 5 }, (_, i) => ({
  id: `sync-uuid-${i}`,
  vehicle_id: 'TEST-EV-001',
  timestamp: new Date(Date.UTC(2026, 9, 29, 12, 0, i * 5)).toISOString(),
  voltage: 395.0 + i * 0.2,
  current: 40.0 + i * 2.0,
  instantaneous_power_kw: (395.0 * 40.0) / 1000,
  battery_temperature: 28.0 + i * 0.1,
  soc: 82.0 - i * 0.1,
  speed: 60.0 + i,
  odometer: 14250.0 + i * 0.1,
  ambient_temperature: 22.0,
  data_source: 'simulator_synthetic_fixture',
  created_at: '2026-10-29T12:00:01Z',
}))

export const syntheticTemperatureForecast: TemperatureForecast = {
  current_temperature: 28.5,
  forecast_temperature: 29.2,
  forecast_horizon_steps: 5,
  predicted_delta_deg: 0.7,
  baseline_persistence_temperature: 28.5,
  evaluation_metrics: {
    horizon_steps: 5,
    train_samples: 200,
    test_samples: 50,
    model_mae: 0.08,
    model_rmse: 0.11,
    baseline_persistence_mae: 0.05,
    baseline_persistence_rmse: 0.07,
    mae_improvement_percent: -60.0,
    data_provenance: 'synthetic_simulator_fixture',
    notes: 'Synthetic validation fixture',
  },
}

export const syntheticEnergySummary: EnergySummary = {
  vehicle_id: 'TEST-EV-001',
  start_time: '2026-10-29T11:00:00Z',
  end_time: '2026-10-29T12:00:00Z',
  discharge_kwh: 12.45,
  charge_kwh: 1.85,
  net_energy_kwh: 10.6,
  duration_seconds: 3600,
  active_driving_seconds: 2800,
  active_charging_seconds: 400,
  idle_seconds: 400,
  avg_discharge_power_kw: 16.0,
  avg_charge_power_kw: 16.65,
  peak_discharge_power_kw: 85.0,
  peak_charge_power_kw: 40.0,
  integrated_intervals: 120,
  skipped_large_gaps: 0,
  data_quality_issues: [],
}

export const syntheticRangeEstimation: RangeEstimation = {
  vehicle_id: 'TEST-EV-001',
  is_available: true,
  estimated_range_km: 260.5,
  min_range_km: 221.4,
  max_range_km: 299.6,
  usable_energy_kwh: 46.2,
  consumption_kwh_per_km: 0.177,
  consumption_source: 'empirical_driving',
  battery_soc_percent: 82.0,
  pack_capacity_kwh: 60.0,
  explanation: 'Estimated range computed from 46.2 kWh usable energy at 0.177 kWh/km.',
  limitations: ['Estimated range assumes steady driving without heavy HVAC.'],
}

export const syntheticAnomalyScanClean: AnomalyScanResult = {
  total_records_scanned: 50,
  anomaly_count: 0,
  fault_count: 0,
  is_clean: true,
  anomalies: [],
  data_quality_issues: [],
}

export const syntheticAnomalyScanWithFault: AnomalyScanResult = {
  total_records_scanned: 50,
  anomaly_count: 2,
  fault_count: 1,
  is_clean: false,
  anomalies: [
    {
      timestamp: '2026-10-29T12:00:05Z',
      signal: 'battery_temperature',
      observed_value: 58.0,
      threshold_or_expected: 55.0,
      detection_method: 'rule_threshold',
      severity: 'critical',
      is_fault: true,
      reason: 'Critical over-temperature breach at 58.0°C.',
    },
    {
      timestamp: '2026-10-29T12:00:10Z',
      signal: 'multivariate_telemetry',
      observed_value: -0.15,
      threshold_or_expected: 0.0,
      detection_method: 'isolation_forest',
      severity: 'medium',
      is_fault: false,
      reason: 'Statistical outlier detected by Isolation Forest.',
    },
  ],
  data_quality_issues: [],
}
