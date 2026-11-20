import { render, screen, fireEvent } from '@testing-library/react'
import { describe, it, expect, vi } from 'vitest'
import { Header } from '../components/Header'
import { syntheticHealthyStatus, syntheticDegradedStatus } from './fixtures'

describe('Header Component', () => {
  it('renders brand title, vehicle selector, and status indicators', () => {
    const handleVehicleChange = vi.fn()
    const handleTogglePolling = vi.fn()
    const handleRefresh = vi.fn()

    render(
      <Header
        vehicleId="EV-BAT-001"
        onVehicleChange={handleVehicleChange}
        health={syntheticHealthyStatus}
        isPolling={true}
        onTogglePolling={handleTogglePolling}
        onManualRefresh={handleRefresh}
        isLoading={false}
      />,
    )

    expect(screen.getByText('Smart EV Battery Intelligence')).toBeInTheDocument()
    expect(screen.getByText('API: healthy')).toBeInTheDocument()
    expect(screen.getByText('DB: connected')).toBeInTheDocument()
    expect(screen.getByText('Live Polling')).toBeInTheDocument()
  })

  it('reflects degraded database status when DB is offline', () => {
    render(
      <Header
        vehicleId="EV-BAT-001"
        onVehicleChange={vi.fn()}
        health={syntheticDegradedStatus}
        isPolling={false}
        onTogglePolling={vi.fn()}
        onManualRefresh={vi.fn()}
        isLoading={false}
      />,
    )

    expect(screen.getByText('API: degraded')).toBeInTheDocument()
    expect(screen.getByText('DB: disconnected')).toBeInTheDocument()
    expect(screen.getByText('Paused')).toBeInTheDocument()
  })

  it('triggers vehicle selection and refresh button callbacks', () => {
    const handleVehicleChange = vi.fn()
    const handleRefresh = vi.fn()

    render(
      <Header
        vehicleId="EV-BAT-001"
        onVehicleChange={handleVehicleChange}
        health={syntheticHealthyStatus}
        isPolling={true}
        onTogglePolling={vi.fn()}
        onManualRefresh={handleRefresh}
        isLoading={false}
      />,
    )

    const select = screen.getByLabelText('Vehicle Selector')
    fireEvent.change(select, { target: { value: 'SIM-EV-001' } })
    expect(handleVehicleChange).toHaveBeenCalledWith('SIM-EV-001')

    const refreshBtn = screen.getByRole('button', { name: /Refresh/i })
    fireEvent.click(refreshBtn)
    expect(handleRefresh).toHaveBeenCalled()
  })
})
