import { render, screen } from '@testing-library/react'
import { describe, it, expect } from 'vitest'
import { AnomalyAlertsCard } from '../components/AnomalyAlertsCard'
import { syntheticAnomalyScanClean, syntheticAnomalyScanWithFault } from './fixtures'

describe('AnomalyAlertsCard Component', () => {
  it('renders clean state when 0 alerts are returned with disclaimer', () => {
    render(<AnomalyAlertsCard scanResult={syntheticAnomalyScanClean} isLoading={false} />)

    expect(screen.getByText('Safety Alerts & Anomaly Feed')).toBeInTheDocument()
    expect(screen.getByText('No Active Safety Alerts')).toBeInTheDocument()
    expect(screen.getByText(/0 Total Flags/i)).toBeInTheDocument()
    expect(screen.getByText(/All observed battery parameters.*remain within engineering safety bounds/i)).toBeInTheDocument()
  })

  it('renders confirmed faults and statistical anomalies with badges and reasons', () => {
    render(<AnomalyAlertsCard scanResult={syntheticAnomalyScanWithFault} isLoading={false} />)

    expect(screen.getByText('1 Critical Fault')).toBeInTheDocument()
    expect(screen.getByText('2 Total Flags')).toBeInTheDocument()

    // Fault badge and reason
    expect(screen.getByText('Confirmed Fault')).toBeInTheDocument()
    expect(screen.getByText(/Critical over-temperature breach at 58.0°C/i)).toBeInTheDocument()

    // Statistical anomaly badge and reason
    expect(screen.getByText('Statistical Anomaly')).toBeInTheDocument()
    expect(screen.getByText(/Statistical outlier detected by Isolation Forest/i)).toBeInTheDocument()
  })
})
