import { render, screen } from '@testing-library/react'
import { describe, it, expect } from 'vitest'
import { OverviewCards } from '../components/OverviewCards'
import { syntheticLatestTelemetry } from './fixtures'

describe('OverviewCards Component', () => {
  it('renders empty state when telemetry is null', () => {
    render(<OverviewCards telemetry={null} />)
    expect(screen.getByText('No Active Telemetry')).toBeInTheDocument()
  })

  it('renders all key telemetry metrics with units and sign badges', () => {
    render(<OverviewCards telemetry={syntheticLatestTelemetry} />)

    // SOC
    expect(screen.getByText('State of Charge (SOC)')).toBeInTheDocument()
    expect(screen.getByText('82.0')).toBeInTheDocument()

    // Voltage & Current
    expect(screen.getByText('395.5')).toBeInTheDocument()
    expect(screen.getByText('Current: +45.0 A')).toBeInTheDocument()

    // Instantaneous power (17.80 kW) & Discharge badge
    expect(screen.getByText('17.80')).toBeInTheDocument()
    expect(screen.getByText(/Discharging/i)).toBeInTheDocument()

    // Temperature
    expect(screen.getByText('28.5')).toBeInTheDocument()
    expect(screen.getByText(/Ambient: 22.0°C/i)).toBeInTheDocument()

    // Speed
    expect(screen.getByText('65.0')).toBeInTheDocument()
    expect(screen.getByText(/Odometer: 14250.0 km/i)).toBeInTheDocument()
  })

  it('correctly displays charging badge when current is negative', () => {
    const chargingTelemetry = {
      ...syntheticLatestTelemetry,
      current: -50.0,
      instantaneous_power_kw: -19.75,
    }
    render(<OverviewCards telemetry={chargingTelemetry} />)
    expect(screen.getByText(/Regenerating \/ Charge/i)).toBeInTheDocument()
  })
})
