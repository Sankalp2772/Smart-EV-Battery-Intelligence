import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { TwoPageLabApp as App } from '../TwoPageLabApp'
import { api } from '../services/api'
import {
  syntheticHealthyStatus,
  syntheticLatestTelemetry,
  syntheticTemperatureForecast,
  syntheticEnergySummary,
  syntheticRangeEstimation,
  syntheticAnomalyScanClean,
} from './fixtures'

describe('Two-Page App Flow (Simulation & CSV vs Live Integration)', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    vi.spyOn(api, 'getHealth').mockResolvedValue(syntheticHealthyStatus)
    vi.spyOn(api, 'getProfiles').mockResolvedValue({ total: 0, items: [] })
    vi.spyOn(api, 'getProfile').mockRejectedValue(new Error('Not found'))
    vi.spyOn(api, 'getLatestTelemetry').mockResolvedValue(syntheticLatestTelemetry)
    vi.spyOn(api, 'getHistoricalTelemetry').mockResolvedValue({
      items: [syntheticLatestTelemetry],
      total: 1,
      page: 1,
      page_size: 50,
      total_pages: 1,
    })
    vi.spyOn(api, 'getTemperatureForecast').mockResolvedValue(syntheticTemperatureForecast)
    vi.spyOn(api, 'getBmsPowerLimit').mockResolvedValue({
      vehicle_id: 'EV-FIELD-001',
      is_available: true,
      recommended_max_power_kw: 2.5,
      recommended_max_power_w: 2500,
      recommended_max_current_a: 48.3,
      rated_max_power_kw: 3.1,
      current_power_kw: 1.8,
      current_power_w: 1800,
      current_temperature_c: 28.5,
      predicted_temperature_c: 29.2,
      temp_limit_c: 50.0,
      temp_critical_c: 60.0,
      thermal_headroom_c: 21.5,
      derating_required: false,
      derating_percent: 0,
      status: 'OPTIMAL',
      method: 'physics_thermal_headroom_guard',
      explanation: 'Ample thermal margin.',
    })
    vi.spyOn(api, 'getEnergySummary').mockResolvedValue(syntheticEnergySummary)
    vi.spyOn(api, 'getRemainingRange').mockResolvedValue(syntheticRangeEstimation)
    vi.spyOn(api, 'getAnomalyScan').mockResolvedValue(syntheticAnomalyScanClean)
    vi.spyOn(api, 'getBatterySoH').mockResolvedValue({
      vehicle_id: 'EV-FIELD-001',
      timestamp: '2026-12-10T10:00:00Z',
      soh_percentage: 95.0,
      capacity_retention_pct: 95.0,
      estimated_capacity_ah: 47.5,
      rated_capacity_ah: 50.0,
      charge_throughput_ah: 20.0,
      discharge_throughput_ah: 40.0,
      equivalent_full_cycles: 0.8,
      estimated_internal_resistance_mohm: 42.0,
      resistance_transitions_analyzed: 4,
      health_classification: 'EXCELLENT',
      estimated_rul_cycles: 400,
      rul_confidence: 'MODERATE',
      data_quality_status: 'VALIDATED',
      explanation: 'Pack healthy.',
      recent_resistance_events: [],
      degradation_history: [],
    })
  })

  it('defaults to Simulation & CSV page and switches cleanly to Live Integration page', async () => {
    render(<App />)

    await waitFor(() => {
      expect(screen.getByLabelText('Simulation and CSV Analysis Page')).toBeInTheDocument()
    })

    // Main expected outputs visible on Page 1
    expect(screen.getByText('Predictive Temperature Forecast')).toBeInTheDocument()
    expect(screen.getByText('BMS Safe Power Limit')).toBeInTheDocument()
    expect(screen.getByText('Energy & Remaining Range Analysis')).toBeInTheDocument()

    // Switch to Page 2: Live Integration
    fireEvent.click(screen.getByTestId('nav-page-live'))

    await waitFor(() => {
      expect(screen.getByLabelText('Live Hardware Integration Page')).toBeInTheDocument()
    })
    expect(screen.getByText(/Step 1: Live Vehicle & Battery Specifications/i)).toBeInTheDocument()
  })

  it('saves battery specs via BatteryDetailsForm on Live Integration page', async () => {
    const upsertSpy = vi.spyOn(api, 'upsertProfile').mockResolvedValue({
      id: 'prof-live-1',
      vehicle_id: 'ESP32-EV-001',
      display_name: 'My Live EV',
      battery_pack_name: '14S Li-ion Pack',
      nominal_voltage_v: 51.8,
      minimum_voltage_v: 42.0,
      maximum_voltage_v: 58.8,
      battery_capacity_kwh: 2.5,
      usable_capacity_kwh: 2.3,
      temperature_warning_c: 50.0,
      temperature_critical_c: 60.0,
      maximum_discharge_current_a: 60.0,
      data_source_type: 'hardware',
      created_at: '2026-12-10T10:00:00Z',
      updated_at: '2026-12-10T10:00:00Z',
    })

    render(<App />)
    fireEvent.click(screen.getByTestId('nav-page-live'))

    await waitFor(() => {
      expect(screen.getByTestId('intake-vehicle-name')).toBeInTheDocument()
    })

    fireEvent.change(screen.getByTestId('intake-vehicle-name'), {
      target: { value: 'My Live EV' },
    })
    fireEvent.click(screen.getByTestId('intake-save-btn'))

    await waitFor(() => {
      expect(upsertSpy).toHaveBeenCalledTimes(1)
    })
    expect(upsertSpy).toHaveBeenCalledWith(
      expect.objectContaining({
        vehicle_id: 'ESP32-EV-001',
        display_name: 'My Live EV',
        data_source_type: 'hardware',
      })
    )
  })
})
