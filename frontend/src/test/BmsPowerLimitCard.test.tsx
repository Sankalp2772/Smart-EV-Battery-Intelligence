import { render, screen } from '@testing-library/react'
import { describe, it, expect } from 'vitest'
import { BmsPowerLimitCard } from '../components/BmsPowerLimitCard'
import { BmsPowerLimitResponse } from '../types/telemetry'

describe('BmsPowerLimitCard Component', () => {
  it('renders unavailable empty state when powerLimit is null', () => {
    render(<BmsPowerLimitCard powerLimit={null} isLoading={false} />)
    expect(screen.getByText('BMS Power Limit Unavailable')).toBeInTheDocument()
  })

  it('renders safe BMS power cap and derating alert when approaching thermal limit', () => {
    const mockLimit: BmsPowerLimitResponse = {
      vehicle_id: 'ESP32-EV-001',
      is_available: true,
      recommended_max_power_kw: 1.85,
      recommended_max_power_w: 1850,
      recommended_max_current_a: 35.7,
      rated_max_power_kw: 3.11,
      current_power_kw: 2.45,
      current_power_w: 2450,
      current_temperature_c: 47.5,
      predicted_temperature_c: 49.1,
      temp_limit_c: 50.0,
      temp_critical_c: 60.0,
      thermal_headroom_c: 2.5,
      derating_required: true,
      derating_percent: 40.5,
      status: 'DERATE_REQUIRED',
      method: 'ridge_thermal_sweep_plus_headroom_guard',
      explanation: 'Current draw (2.45 kW) risks exceeding 50.0°C limit. Cap BMS output at 1.85 kW.',
    }

    render(<BmsPowerLimitCard powerLimit={mockLimit} isLoading={false} />)

    expect(screen.getByText('BMS Safe Power Limit')).toBeInTheDocument()
    expect(screen.getByText('1.85')).toBeInTheDocument()
    expect(screen.getByText(/1850 W · 35\.7 A/i)).toBeInTheDocument()
    expect(screen.getByText(/Derate -41%/i)).toBeInTheDocument()
    expect(screen.getByText('2.5 °C')).toBeInTheDocument()
  })
})
