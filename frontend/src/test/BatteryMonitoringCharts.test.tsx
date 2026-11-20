import { render, screen, fireEvent } from '@testing-library/react'
import { describe, it, expect } from 'vitest'
import { BatteryMonitoringCharts } from '../components/BatteryMonitoringCharts'
import { syntheticTelemetryHistory } from './fixtures'

describe('BatteryMonitoringCharts Component', () => {
  it('renders empty state when history is empty', () => {
    render(<BatteryMonitoringCharts history={[]} isLoading={false} />)
    expect(screen.getByText('No Historical Telemetry')).toBeInTheDocument()
  })

  it('renders chart controls and sample counter when data is present', () => {
    render(<BatteryMonitoringCharts history={syntheticTelemetryHistory} isLoading={false} />)

    expect(screen.getByText('Battery Pack Time-Series Telemetry')).toBeInTheDocument()
    expect(screen.getByText('(5 samples)')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Thermal & SOC' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Voltage & Current' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Instantaneous Power' })).toBeInTheDocument()
  })

  it('switches chart views on tab click', () => {
    render(<BatteryMonitoringCharts history={syntheticTelemetryHistory} isLoading={false} />)

    const voltBtn = screen.getByRole('button', { name: 'Voltage & Current' })
    fireEvent.click(voltBtn)
    expect(voltBtn).toHaveClass('btn-active')

    const powerBtn = screen.getByRole('button', { name: 'Instantaneous Power' })
    fireEvent.click(powerBtn)
    expect(powerBtn).toHaveClass('btn-active')
  })
})
