import { render, screen } from '@testing-library/react'
import { describe, it, expect } from 'vitest'
import { TemperatureForecastCard } from '../components/TemperatureForecastCard'
import { syntheticTemperatureForecast } from './fixtures'

describe('TemperatureForecastCard Component', () => {
  it('renders unavailable state when forecast is null or has error', () => {
    render(<TemperatureForecastCard forecast={null} isLoading={false} error="Insufficient telemetry" />)
    expect(screen.getByText('Forecast Unavailable')).toBeInTheDocument()
    expect(screen.getByText('Insufficient telemetry')).toBeInTheDocument()
  })

  it('renders observed temperature, forecast, horizon, and persistence baseline', () => {
    render(<TemperatureForecastCard forecast={syntheticTemperatureForecast} isLoading={false} error={null} />)

    expect(screen.getByText('Predictive Temperature Forecast')).toBeInTheDocument()
    expect(screen.getByText('Horizon: +5 steps')).toBeInTheDocument()
    expect(screen.getByText('28.50')).toBeInTheDocument()
    expect(screen.getByText('29.20')).toBeInTheDocument()
    expect(screen.getByText(/Persistence Baseline/i)).toBeInTheDocument()
    expect(screen.getByText(/Validation Test MAE: 0.0800°C/i)).toBeInTheDocument()
  })
})
