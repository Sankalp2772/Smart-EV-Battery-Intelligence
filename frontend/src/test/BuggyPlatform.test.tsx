import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { App } from '../App'
import { buggyApi, TOKEN_STORAGE_KEY } from '../services/buggyApi'

describe('Electric Buggy Thermal Intelligence Router & Pages', () => {
  beforeEach(() => {
    localStorage.clear()
    vi.restoreAllMocks()
  })

  it('redirects unauthenticated visitors to Login page', async () => {
    window.history.pushState({}, '', '/dashboard')
    render(<App />)

    await waitFor(() => {
      expect(screen.getByText(/Buggy Thermal Sign In/i)).toBeInTheDocument()
    })
    expect(screen.getByLabelText(/Email Address/i)).toBeInTheDocument()
  })

  it('renders authenticated Main Dashboard with active battery profile and forecasts', async () => {
    localStorage.setItem(TOKEN_STORAGE_KEY, 'fake-jwt-token')
    vi.spyOn(buggyApi, 'me').mockResolvedValue({
      id: 'u-1',
      email: 'driver@buggy.io',
      full_name: 'Buggy Lead',
      created_at: '2026-12-10T10:00:00Z',
    })
    vi.spyOn(buggyApi, 'listBatteries').mockResolvedValue([
      {
        id: 'b-1',
        user_id: 'u-1',
        name: 'Baja 16S LFP',
        chemistry: 'LiFePO4',
        series_count: 16,
        parallel_count: 4,
        nominal_cell_voltage: 3.2,
        max_cell_voltage: 3.65,
        min_cell_voltage: 2.5,
        nominal_voltage: 51.2,
        max_pack_voltage: 58.4,
        nominal_capacity: 100,
        total_energy_kwh: 5.12,
        electrical_limits: {
          max_continuous_discharge_a: 120,
          max_peak_discharge_a: 180,
          max_charge_current_a: 50,
          max_discharge_power_kw: 8,
        },
        thermal_limits: {
          max_cell_temp_c: 60,
          warning_temp_c: 45,
          critical_temp_c: 55,
          max_sensor_delta_c: 8,
          sensor_count: 2,
          sensor_locations: ['front', 'rear'],
          ambient_sensor_available: true,
        },
        cooling_configuration: { cooling_type: 'forced_air' },
        bms_configuration: {},
        thermal_model_params: { calibrated: false },
        is_active: true,
        created_at: '2026-12-10T10:00:00Z',
        updated_at: '2026-12-10T10:00:00Z',
      },
    ])
    vi.spyOn(buggyApi, 'getLatestTelemetry').mockResolvedValue({
      available: true,
      freshness_seconds: 2.0,
      is_stale: false,
      mqtt_status: { connected: true, status: 'connected' },
      telemetry: {
        voltage: 51.4,
        current: 65.0,
        max_battery_temp: 37.2,
      },
    })
    vi.spyOn(buggyApi, 'getLatestPrediction').mockResolvedValue({
      prediction_available: true,
      predicted_5m: 38.1,
      predicted_10m: 39.4,
      predicted_15m: 40.2,
      predicted_20m: 41.0,
      confidence: 'moderate',
    })
    vi.spyOn(buggyApi, 'getRecommendedCurrent').mockResolvedValue({
      available: true,
      recommended_max_current_a: 95.0,
      required_reduction_a: 0,
      reason: 'Safe operating current.',
    })
    vi.spyOn(buggyApi, 'listAlerts').mockResolvedValue({
      total: 0,
      unacknowledged: 0,
      items: [],
    })

    window.history.pushState({}, '', '/dashboard')
    render(<App />)

    await waitFor(() => {
      expect(screen.getByText(/Baja 16S LFP — Engineering Overview/i)).toBeInTheDocument()
      expect(screen.getByText('39.4 °C')).toBeInTheDocument()
      expect(screen.getByText('95 A')).toBeInTheDocument()
    })
  })
})
