import { render, screen } from '@testing-library/react'
import { describe, it, expect } from 'vitest'
import { EnergyRangeCard } from '../components/EnergyRangeCard'
import { syntheticEnergySummary, syntheticRangeEstimation } from './fixtures'

describe('EnergyRangeCard Component', () => {
  it('renders estimated range, uncertainty interval, usable energy, and rate', () => {
    render(
      <EnergyRangeCard
        energy={syntheticEnergySummary}
        range={syntheticRangeEstimation}
        isLoading={false}
      />,
    )

    expect(screen.getByText('Energy & Remaining Range Analysis')).toBeInTheDocument()
    expect(screen.getByText('260.5')).toBeInTheDocument()
    expect(screen.getByText(/(221 – 300 km band)/i)).toBeInTheDocument()
    expect(screen.getAllByText(/46.2 kWh/i).length).toBeGreaterThanOrEqual(1)
    expect(screen.getAllByText(/0.177 kWh\/km/i).length).toBeGreaterThanOrEqual(1)

    // Energy Integration blocks
    expect(screen.getByText('12.450')).toBeInTheDocument() // Discharge drawn
    expect(screen.getByText('1.850')).toBeInTheDocument()  // Regen charged
    expect(screen.getByText('10.600')).toBeInTheDocument() // Net energy
  })

  it('renders unavailable warning when range estimation is unavailable', () => {
    const unavailableRange = {
      ...syntheticRangeEstimation,
      is_available: false,
      estimated_range_km: null,
      explanation: 'Vehicle has zero distance history.',
    }

    render(
      <EnergyRangeCard
        energy={null}
        range={unavailableRange}
        isLoading={false}
      />,
    )

    expect(screen.getByText('Unavailable')).toBeInTheDocument()
    expect(screen.getByText('Vehicle has zero distance history.')).toBeInTheDocument()
  })
})
