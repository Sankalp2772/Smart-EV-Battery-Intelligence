import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { SimulatorControlCard } from '../components/SimulatorControlCard'
import { api, ApiError } from '../services/api'
import { SimulatorBurstResponse, VehicleProfile } from '../types/telemetry'

describe('SimulatorControlCard Component', () => {
  const mockProfiles: VehicleProfile[] = [
    {
      id: 'p-1',
      vehicle_id: 'SIM-EV-001',
      display_name: 'Simulated EV #1',
      battery_pack_name: '400V Pack',
      data_source_type: 'simulator',
      created_at: '2026-10-24T10:00:00Z',
      updated_at: '2026-10-24T10:00:00Z',
    },
    {
      id: 'p-2',
      vehicle_id: 'EV-FIELD-001',
      display_name: 'Field Fleet Van',
      battery_pack_name: '60V Pack',
      data_source_type: 'uploaded_file',
      created_at: '2026-10-24T10:00:00Z',
      updated_at: '2026-10-24T10:00:00Z',
    },
  ]

  beforeEach(() => {
    vi.restoreAllMocks()
  })

  it('renders simulator control card with vehicle selector and burst controls', () => {
    render(
      <SimulatorControlCard
        currentVehicleId="SIM-EV-001"
        profiles={mockProfiles}
        onBurstSuccess={vi.fn()}
      />
    )

    expect(screen.getByText(/Data Source: Live Battery Telemetry Simulator/i)).toBeInTheDocument()
    expect(screen.getByTestId('sim-vehicle-select')).toBeInTheDocument()
    expect(screen.getByTestId('sim-mode-select')).toBeInTheDocument()
    expect(screen.getByTestId('sim-count-select')).toBeInTheDocument()
    expect(screen.getByTestId('sim-generate-btn')).toBeInTheDocument()
  })

  it('triggers simulator burst API and invokes onBurstSuccess callback with summary', async () => {
    const mockBurstResponse: SimulatorBurstResponse = {
      vehicle_id: 'SIM-EV-001',
      mode: 'driving',
      generated_count: 60,
      inserted_count: 60,
      duplicate_count: 0,
      latest_timestamp: '2026-11-11T18:00:00Z',
      total_generated: 60,
      invalid_count: 0,
      errors: [],
    }

    const simSpy = vi.spyOn(api, 'triggerSimulatorBurst').mockResolvedValue(mockBurstResponse)
    const onBurstSuccessMock = vi.fn()

    render(
      <SimulatorControlCard
        currentVehicleId="SIM-EV-001"
        profiles={mockProfiles}
        onBurstSuccess={onBurstSuccessMock}
      />
    )

    const generateBtn = screen.getByTestId('sim-generate-btn')
    fireEvent.click(generateBtn)

    await waitFor(() => {
      expect(simSpy).toHaveBeenCalledTimes(1)
    })
    expect(simSpy).toHaveBeenCalledWith({
      vehicle_id: 'SIM-EV-001',
      record_count: 60,
      mode: 'driving',
      interval_seconds: 1.0,
    })
    expect(onBurstSuccessMock).toHaveBeenCalledWith(mockBurstResponse)

    // Summary rendered
    expect(screen.getByTestId('sim-result-summary')).toBeInTheDocument()
    expect(screen.getByText(/60 telemetry records generated successfully/i)).toBeInTheDocument()
  })

  it('displays error banner if simulator burst fails', async () => {
    vi.spyOn(api, 'triggerSimulatorBurst').mockRejectedValue(
      new ApiError(500, 'Database transaction failure during simulation burst.')
    )

    render(
      <SimulatorControlCard
        currentVehicleId="SIM-EV-001"
        profiles={mockProfiles}
        onBurstSuccess={vi.fn()}
      />
    )

    fireEvent.click(screen.getByTestId('sim-generate-btn'))

    await waitFor(() => {
      expect(screen.getByRole('alert')).toBeInTheDocument()
      expect(screen.getByText(/Database transaction failure/i)).toBeInTheDocument()
    })
  })
})
