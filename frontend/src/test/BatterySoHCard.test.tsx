import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { BatterySoHCard } from '../components/BatterySoHCard'
import { BatterySoHResponse } from '../types/telemetry'

describe('BatterySoHCard Component', () => {
  it('renders loading state cleanly', () => {
    render(<BatterySoHCard soh={null} isLoading={true} />)
    expect(screen.getByText(/Calculating Battery State of Health/i)).toBeInTheDocument()
  })

  it('renders empty/pending state when no data exists', () => {
    render(<BatterySoHCard soh={null} isLoading={false} />)
    expect(screen.getByText(/No battery health data available/i)).toBeInTheDocument()
  })

  it('renders validated SoH metrics and health badge', () => {
    const mockSoh: BatterySoHResponse = {
      vehicle_id: 'EV-FIELD-001',
      timestamp: '2026-11-26T10:00:00Z',
      soh_percentage: 92.4,
      capacity_retention_pct: 92.4,
      estimated_capacity_ah: 46.2,
      rated_capacity_ah: 50.0,
      charge_throughput_ah: 120.5,
      discharge_throughput_ah: 245.0,
      equivalent_full_cycles: 4.9,
      estimated_internal_resistance_mohm: 45.2,
      resistance_transitions_analyzed: 8,
      health_classification: 'EXCELLENT',
      estimated_rul_cycles: 380,
      rul_confidence: 'MODERATE',
      data_quality_status: 'VALIDATED',
      explanation: 'SoH validated via continuous cycle analysis.',
      recent_resistance_events: [],
      degradation_history: [],
    }

    render(<BatterySoHCard soh={mockSoh} isLoading={false} />)

    expect(screen.getByText(/Battery State of Health \(SoH\)/i)).toBeInTheDocument()
    expect(screen.getAllByText('92.4%').length).toBeGreaterThanOrEqual(1)
    expect(screen.getByText(/EXCELLENT \(≥90%\)/i)).toBeInTheDocument()
    expect(screen.getByText('45.2')).toBeInTheDocument() // Internal resistance
    expect(screen.getByText('4.90')).toBeInTheDocument() // Equivalent full cycles
    expect(screen.getByText('380')).toBeInTheDocument()  // RUL
  })

  it('renders uncalibrated or pending cycle without fabricating values', () => {
    const mockPendingSoh: BatterySoHResponse = {
      vehicle_id: 'EV-FIELD-001',
      timestamp: '2026-11-26T10:00:00Z',
      soh_percentage: null,
      capacity_retention_pct: null,
      estimated_capacity_ah: null,
      rated_capacity_ah: 50.0,
      charge_throughput_ah: 10.0,
      discharge_throughput_ah: 12.0,
      equivalent_full_cycles: 0.24,
      estimated_internal_resistance_mohm: null,
      resistance_transitions_analyzed: 0,
      health_classification: 'UNAVAILABLE',
      estimated_rul_cycles: null,
      rul_confidence: 'UNAVAILABLE',
      data_quality_status: 'INSUFFICIENT_DATA',
      explanation: 'No full continuous charge/discharge cycle observed.',
      recent_resistance_events: [],
      degradation_history: [],
    }

    render(<BatterySoHCard soh={mockPendingSoh} isLoading={false} />)
    expect(screen.getByText(/Pending Cycle/i)).toBeInTheDocument()
    expect(screen.getByText(/INSUFFICIENT CYCLE DATA/i)).toBeInTheDocument()
  })
})
