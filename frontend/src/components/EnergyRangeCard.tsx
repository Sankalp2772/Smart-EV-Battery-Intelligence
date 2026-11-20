import React from 'react'
import { BatteryWarning, Navigation, AlertCircle } from 'lucide-react'
import { EnergySummary, RangeEstimation } from '../types/telemetry'

interface EnergyRangeCardProps {
  energy: EnergySummary | null
  range: RangeEstimation | null
  isLoading: boolean
}

export const EnergyRangeCard: React.FC<EnergyRangeCardProps> = ({
  energy,
  range,
  isLoading,
}) => {
  if (isLoading && !energy && !range) {
    return (
      <div className="card empty-state">
        <p className="empty-state-title">Loading Energy & Range Analysis...</p>
      </div>
    )
  }

  return (
    <div className="card" aria-label="Energy and Remaining Range Module">
      <div className="card-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <Navigation size={18} color="#10b981" />
          <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>
            Energy & Remaining Range Analysis
          </span>
        </div>
      </div>

      {/* Remaining Range Block */}
      <div
        style={{
          padding: '1rem',
          backgroundColor: 'var(--bg-subtle)',
          borderRadius: '8px',
          display: 'flex',
          flexDirection: 'column',
          gap: '0.5rem',
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)' }}>Estimated Remaining Range</span>
          {range?.is_available ? (
            <span
              className="status-pill status-healthy"
              style={{ fontSize: '0.7rem', textTransform: 'capitalize' }}
            >
              {range.consumption_source.replace('_', ' ')}
            </span>
          ) : (
            <span className="status-pill status-degraded" style={{ fontSize: '0.7rem' }}>
              Unavailable
            </span>
          )}
        </div>

        {range?.is_available && range.estimated_range_km != null ? (
          <div>
            <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.4rem' }}>
              <span style={{ fontSize: '2.25rem', fontWeight: 800, fontFamily: 'var(--font-mono)', color: 'var(--accent-green)' }}>
                {range.estimated_range_km.toFixed(1)}
              </span>
              <span style={{ fontSize: '1rem', color: 'var(--text-secondary)' }}>km</span>
              {range.min_range_km != null && range.max_range_km != null && (
                <span style={{ fontSize: '0.8125rem', color: 'var(--text-muted)', marginLeft: '0.5rem' }}>
                  ({range.min_range_km.toFixed(0)} – {range.max_range_km.toFixed(0)} km band)
                </span>
              )}
            </div>

            <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', display: 'flex', gap: '1rem', marginTop: '0.25rem' }}>
              <span>Usable Energy: <strong>{range.usable_energy_kwh?.toFixed(1)} kWh</strong></span>
              <span>Rate: <strong>{range.consumption_kwh_per_km?.toFixed(3)} kWh/km</strong></span>
            </div>

            <p style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: '0.4rem' }}>
              {range.explanation}
            </p>
          </div>
        ) : (
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: 'var(--text-muted)', fontSize: '0.8125rem' }}>
            <BatteryWarning size={18} color="var(--accent-yellow)" />
            <span>{range?.explanation || 'Insufficient telemetry to calculate driving range.'}</span>
          </div>
        )}
      </div>

      {/* Energy Integration Summary Block */}
      {energy ? (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.75rem', marginTop: '0.5rem' }}>
          {/* Discharge Energy */}
          <div style={{ padding: '0.75rem', backgroundColor: 'var(--bg-subtle)', borderRadius: '6px' }}>
            <span style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>Discharge Drawn</span>
            <p style={{ fontSize: '1.25rem', fontWeight: 700, fontFamily: 'var(--font-mono)', color: 'var(--accent-blue)' }}>
              {energy.discharge_kwh.toFixed(3)} <span style={{ fontSize: '0.75rem' }}>kWh</span>
            </p>
            <span style={{ fontSize: '0.6875rem', color: 'var(--text-muted)' }}>
              Avg: {energy.avg_discharge_power_kw.toFixed(1)} kW
            </span>
          </div>

          {/* Regenerated Energy */}
          <div style={{ padding: '0.75rem', backgroundColor: 'var(--bg-subtle)', borderRadius: '6px' }}>
            <span style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>Regen / Charged</span>
            <p style={{ fontSize: '1.25rem', fontWeight: 700, fontFamily: 'var(--font-mono)', color: 'var(--accent-green)' }}>
              {energy.charge_kwh.toFixed(3)} <span style={{ fontSize: '0.75rem' }}>kWh</span>
            </p>
            <span style={{ fontSize: '0.6875rem', color: 'var(--text-muted)' }}>
              Peak: {energy.peak_charge_power_kw.toFixed(1)} kW
            </span>
          </div>

          {/* Net Energy Change */}
          <div style={{ padding: '0.75rem', backgroundColor: 'var(--bg-subtle)', borderRadius: '6px' }}>
            <span style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>Net Energy Net</span>
            <p style={{ fontSize: '1.25rem', fontWeight: 700, fontFamily: 'var(--font-mono)' }}>
              {energy.net_energy_kwh.toFixed(3)} <span style={{ fontSize: '0.75rem' }}>kWh</span>
            </p>
            <span style={{ fontSize: '0.6875rem', color: 'var(--text-muted)' }}>
              {energy.integrated_intervals} intervals
            </span>
          </div>
        </div>
      ) : (
        <div style={{ padding: '0.75rem', color: 'var(--text-muted)', fontSize: '0.75rem', textAlign: 'center' }}>
          No numerical energy data available for this observation window.
        </div>
      )}

      {/* Limitations note */}
      {range?.limitations && range.limitations.length > 0 && (
        <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)', borderTop: '1px solid var(--border-color)', paddingTop: '0.5rem' }}>
          <AlertCircle size={11} style={{ display: 'inline', marginRight: '4px' }} />
          <span>{range.limitations[0]}</span>
        </div>
      )}
    </div>
  )
}
