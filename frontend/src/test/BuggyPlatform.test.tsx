import { describe, it, expect, vi, beforeEach } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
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
    vi.spyOn(buggyApi, 'listAgentRuns').mockResolvedValue({
      pending_approvals: 0,
      items: [],
    })

    window.history.pushState({}, '', '/dashboard')
    render(<App />)

    await waitFor(() => {
      expect(screen.getByText(/Baja 16S LFP — Engineering Overview/i)).toBeInTheDocument()
      expect(screen.getByText('39.4 °C')).toBeInTheDocument()
      expect(screen.getByText('95 A')).toBeInTheDocument()
      expect(screen.getByText(/Autonomous Pit-Crew Thermal Triage Agent/i)).toBeInTheDocument()
    })
  })

  it('renders Pit-Crew AI Triage page with what-if matrix and HITL approval flow', async () => {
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

    const pendingRun = {
      id: 'run-1',
      user_id: 'u-1',
      battery_profile_id: 'b-1',
      trigger_source: 'alert',
      alert_ids_json: ['a-1'],
      status: 'awaiting_approval' as const,
      root_cause: 'electrical_heating',
      severity: 'warning',
      diagnosis_summary: 'Sustained 110A discharge driving I²R heating toward 45°C limit.',
      tool_trace_json: [
        {
          step: '1. Gather Telemetry Context',
          tool: 'fetch_telemetry_window',
          timestamp: '2026-12-16T14:50:00Z',
          summary: 'Loaded 12 samples.',
        },
      ],
      what_if_matrix_json: [
        {
          label: 'Present Load',
          current_a: 110,
          t_5m: 44.2,
          t_10m: 46.8,
          t_15m: 49.0,
          t_20m: 51.1,
          peak_20m_c: 51.1,
          status: 'warning',
        },
      ],
      proposed_action_json: {
        action_type: 'apply_current_cap_advisory',
        headline: 'Adopt advisory max discharge cap of 75 A',
        recommended_max_current_a: 75,
        correlated_alert_count: 1,
        advisory_only: true,
        requires_human_approval: true,
        refinement_iterations: 2,
        self_critique: {
          passed: true,
          needs_refinement: false,
          issues: ['Initial 10m Safe Max Cap climbed near warning at +20m; refined to 20m horizon.'],
        },
        model_drift_audit: {
          evaluated_pairs: 4,
          mae_10m_c: 2.3,
          drift_detected: true,
          status: 'drift_detected',
        },
        feedback_memory_count: 1,
      },
      llm_mode: 'deterministic_reflective',
      created_at: '2026-12-16T14:50:00Z',
      updated_at: '2026-12-16T14:50:00Z',
    }

    const listSpy = vi.spyOn(buggyApi, 'listAgentRuns').mockResolvedValue({
      pending_approvals: 1,
      items: [pendingRun],
    })
    const approveSpy = vi.spyOn(buggyApi, 'approveAgentRun').mockResolvedValue({
      ...pendingRun,
      status: 'approved',
      reviewed_by: 'driver@buggy.io',
      review_note: 'Approved',
    })

    window.history.pushState({}, '', '/triage')
    render(<App />)

    await waitFor(() => {
      expect(screen.getByText(/Autonomous Pit-Crew Thermal Triage Agent/i)).toBeInTheDocument()
      expect(screen.getByText(/Sustained 110A discharge/i)).toBeInTheDocument()
      expect(screen.getByText('Present Load')).toBeInTheDocument()
      expect(screen.getByText(/1\. Gather Telemetry Context/i)).toBeInTheDocument()
      expect(screen.getByText(/Self-Critique Loop: 2 Passes/i)).toBeInTheDocument()
      expect(screen.getByRole('button', { name: /Re-run with Feedback/i })).toBeInTheDocument()
    })

    fireEvent.click(screen.getByRole('button', { name: /Approve & Acknowledge Alerts/i }))
    await waitFor(() => {
      expect(approveSpy).toHaveBeenCalledWith('run-1', undefined, true)
      expect(listSpy).toHaveBeenCalledTimes(2)
    })
  })
})
