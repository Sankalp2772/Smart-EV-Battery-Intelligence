import React from 'react'
import { Navigation, AlertCircle } from 'lucide-react'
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
      <div className="card empty-state" style={{ minHeight: '320px' }}>
        <p className="empty-state-title">Loading Energy & Range Analysis...</p>
      </div>
    )
  }

  const rangeAny = range as (RangeEstimation & { fallback_reason?: string; consumption_wh_per_km?: number }) | null
  const energyAny = energy as (EnergySummary & { total_energy_discharged_kwh?: number; total_energy_charged_kwh?: number }) | null

  return (
    <div className="card" aria-label="Energy and Remaining Range Module">
      <div className="card-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
          <div style={{ padding: '4px', borderRadius: '8px', background: 'rgba(5, 150, 105, 0.1)' }}>
            <Navigation size={18} color="#059669" />
          </div>
          <span style={{ fontWeight: 700, fontSize: '0.95rem', color: 'var(--text-primary)' }}>
            Energy & Remaining Range Analysis
          </span>
        </div>
      </div>

      {/* Remaining Range Block */}
      <div
        style={{
          padding: '1.1rem 1.25rem',
          backgroundColor: '#f8fafc',
          border: '1px solid var(--border-color)',
          borderRadius: '12px',
          display: 'flex',
          flexDirection: 'column',
          gap: '0.6rem',
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span style={{ fontSize: '0.825rem', fontWeight: 600, color: 'var(--text-secondary)' }}>
            Estimated Remaining Range
          </span>
          {range?.is_available ? (
            <span
              className="badge badge-green"
              style={{ fontSize: '0.725rem', textTransform: 'capitalize' }}
            >
              {range.consumption_source.replace('_', ' ')}
            </span>
          ) : (
            <span className="badge badge-yellow" style={{ fontSize: '0.725rem' }}>
              Unavailable
            </span>
          )}
        </div>

        {range?.is_available && range.estimated_range_km != null ? (
          <div>
            <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.4rem', flexWrap: 'wrap' }}>
              <span style={{ fontSize: '2.5rem', fontWeight: 800, fontFamily: 'var(--font-mono)', color: '#059669', letterSpacing: '-0.03em' }}>
                {range.estimated_range_km.toFixed(1)}
              </span>
              <span style={{ fontSize: '1.05rem', fontWeight: 600, color: 'var(--text-secondary)' }}>km</span>
              {range.min_range_km != null && range.max_range_km != null && (
                <span style={{ fontSize: '0.825rem', color: 'var(--text-muted)', marginLeft: '0.5rem', background: '#ffffff', padding: '2px 8px', borderRadius: '6px', border: '1px solid var(--border-color)' }}>
                  ({Math.round(range.min_range_km)} – {Math.round(range.max_range_km)} km band)
                </span>
              )}
            </div>
          </div>
        ) : (
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: '#b45309', padding: '0.5rem 0' }}>
            <AlertCircle size={16} />
            <span style={{ fontSize: '0.825rem' }}>
              {range?.explanation || rangeAny?.fallback_reason || 'Requires at least 2 moving telemetry points with distance and energy drain.'}
            </span>
          </div>
        )}
      </div>

      {/* Energy Metrics Grid */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.85rem', marginTop: '1rem' }}>
        {/* Usable Remaining Energy */}
        <div style={{ padding: '0.85rem 1rem', backgroundColor: '#f8fafc', border: '1px solid var(--border-color)', borderRadius: '10px' }}>
          <p style={{ fontSize: '0.775rem', fontWeight: 600, color: 'var(--text-secondary)' }}>Usable Energy</p>
          <p style={{ fontSize: '1.35rem', fontWeight: 750, color: 'var(--text-primary)', fontFamily: 'var(--font-mono)', marginTop: '0.2rem' }}>
            {range?.usable_energy_kwh != null
              ? `${range.usable_energy_kwh.toFixed(1)} kWh`
              : '--'}
          </p>
        </div>

        {/* Dynamic Consumption Rate */}
        <div style={{ padding: '0.85rem 1rem', backgroundColor: '#f8fafc', border: '1px solid var(--border-color)', borderRadius: '10px' }}>
          <p style={{ fontSize: '0.775rem', fontWeight: 600, color: 'var(--text-secondary)' }}>Avg Consumption Rate</p>
          <p style={{ fontSize: '1.35rem', fontWeight: 750, color: 'var(--text-primary)', fontFamily: 'var(--font-mono)', marginTop: '0.2rem' }}>
            {range?.consumption_kwh_per_km != null
              ? `${range.consumption_kwh_per_km.toFixed(3)} kWh/km`
              : rangeAny?.consumption_wh_per_km != null
              ? `${(rangeAny.consumption_wh_per_km / 1000).toFixed(3)} kWh/km`
              : '--'}
          </p>
        </div>
      </div>

      {/* Accumulated Session Energy Details */}
      {energy && (
        <div
          style={{
            marginTop: '1rem',
            paddingTop: '0.85rem',
            borderTop: '1px solid var(--border-color)',
            display: 'grid',
            gridTemplateColumns: 'repeat(3, 1fr)',
            gap: '0.5rem',
            fontSize: '0.8rem',
            color: 'var(--text-secondary)',
          }}
        >
          <div style={{ display: 'flex', flexDirection: 'column' }}>
            <span style={{ fontSize: '0.725rem', color: 'var(--text-muted)' }}>Drawn (Discharge)</span>
            <strong style={{ color: '#0284c7', fontFamily: 'var(--font-mono)', fontSize: '0.95rem' }}>
              {(energy.discharge_kwh ?? energyAny?.total_energy_discharged_kwh ?? 0).toFixed(3)}
            </strong>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column' }}>
            <span style={{ fontSize: '0.725rem', color: 'var(--text-muted)' }}>Regen Charged</span>
            <strong style={{ color: '#059669', fontFamily: 'var(--font-mono)', fontSize: '0.95rem' }}>
              {(energy.charge_kwh ?? energyAny?.total_energy_charged_kwh ?? 0).toFixed(3)}
            </strong>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column' }}>
            <span style={{ fontSize: '0.725rem', color: 'var(--text-muted)' }}>Net Energy</span>
            <strong style={{ color: 'var(--text-primary)', fontFamily: 'var(--font-mono)', fontSize: '0.95rem' }}>
              {(energy.net_energy_kwh ?? 0).toFixed(3)}
            </strong>
          </div>
        </div>
      )}
    </div>
  )
}
