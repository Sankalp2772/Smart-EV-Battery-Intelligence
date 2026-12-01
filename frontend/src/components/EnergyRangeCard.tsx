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
        <p className="empty-state-title">Loading Energy &amp; Range Analysis...</p>
      </div>
    )
  }

  const rangeAny = range as (RangeEstimation & { fallback_reason?: string; consumption_wh_per_km?: number }) | null
  const energyAny = energy as (EnergySummary & { total_energy_discharged_kwh?: number; total_energy_charged_kwh?: number }) | null

  return (
    <div className="card" aria-label="Energy and Remaining Range Module">
      <div className="card-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
          <div style={{ padding: '6px', borderRadius: '10px', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)' }}>
            <Navigation size={18} color="#34D399" />
          </div>
          <span style={{ fontWeight: 800, fontSize: '1rem', color: 'var(--ink)' }}>
            Energy &amp; Remaining Range Analysis
          </span>
        </div>
      </div>

      {/* Remaining Range Block */}
      <div
        style={{
          padding: '1.15rem 1.25rem',
          backgroundColor: 'var(--surface-deep)',
          border: '1px solid var(--line)',
          borderRadius: '16px',
          display: 'flex',
          flexDirection: 'column',
          gap: '0.6rem',
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem' }}>
          <span style={{ fontSize: '0.875rem', fontWeight: 700, textTransform: 'uppercase', color: 'var(--muted)' }}>
            Estimated Remaining Range
          </span>
          {range?.is_available ? (
            <span className="badge badge-green" style={{ textTransform: 'capitalize' }}>
              {range.consumption_source.replace('_', ' ')}
            </span>
          ) : (
            <span className="badge badge-yellow">Unavailable</span>
          )}
        </div>

        {range?.is_available && range.estimated_range_km != null ? (
          <div>
            <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.45rem', flexWrap: 'wrap' }}>
              <span
                style={{
                  fontSize: '2.5rem',
                  fontWeight: 500,
                  fontFamily: 'var(--font-mono)',
                  fontVariantNumeric: 'tabular-nums',
                  color: '#34D399',
                  letterSpacing: '-0.02em',
                }}
              >
                {range.estimated_range_km.toFixed(1)}
              </span>
              <span style={{ fontSize: '1.05rem', fontWeight: 500, fontFamily: 'var(--font-mono)', color: 'var(--muted)' }}>
                km
              </span>
              {range.min_range_km != null && range.max_range_km != null && (
                <span
                  style={{
                    fontSize: '0.875rem',
                    fontFamily: 'var(--font-mono)',
                    color: 'var(--ink)',
                    marginLeft: '0.4rem',
                    backgroundColor: 'var(--paper)',
                    padding: '3px 10px',
                    borderRadius: '8px',
                    border: '1px solid var(--line)',
                  }}
                >
                  ({Math.round(range.min_range_km)} – {Math.round(range.max_range_km)} km band)
                </span>
              )}
            </div>
          </div>
        ) : (
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: '#FBBF24', padding: '0.5rem 0' }}>
            <AlertCircle size={18} />
            <span style={{ fontSize: '0.875rem' }}>
              {range?.explanation || rangeAny?.fallback_reason || 'Requires at least 2 moving telemetry points with distance and energy drain.'}
            </span>
          </div>
        )}
      </div>

      {/* Energy Metrics Grid */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.85rem', marginTop: '1rem' }}>
        <div style={{ padding: '0.95rem 1.05rem', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)', borderRadius: '14px' }}>
          <p style={{ fontSize: '0.875rem', fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase' }}>
            Usable Energy
          </p>
          <p
            style={{
              fontSize: '1.35rem',
              fontWeight: 500,
              color: 'var(--ink)',
              fontFamily: 'var(--font-mono)',
              fontVariantNumeric: 'tabular-nums',
              marginTop: '0.25rem',
            }}
          >
            {range?.usable_energy_kwh != null ? `${range.usable_energy_kwh.toFixed(1)} kWh` : '--'}
          </p>
        </div>

        <div style={{ padding: '0.95rem 1.05rem', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)', borderRadius: '14px' }}>
          <p style={{ fontSize: '0.875rem', fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase' }}>
            Avg Consumption Rate
          </p>
          <p
            style={{
              fontSize: '1.35rem',
              fontWeight: 500,
              color: 'var(--ink)',
              fontFamily: 'var(--font-mono)',
              fontVariantNumeric: 'tabular-nums',
              marginTop: '0.25rem',
            }}
          >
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
            paddingTop: '0.95rem',
            borderTop: '1px solid var(--line)',
            display: 'grid',
            gridTemplateColumns: 'repeat(3, 1fr)',
            gap: '0.65rem',
            fontSize: '0.875rem',
            color: 'var(--muted)',
          }}
        >
          <div style={{ display: 'flex', flexDirection: 'column' }}>
            <span style={{ fontSize: '0.875rem', color: 'var(--muted)' }}>Drawn (Discharge)</span>
            <strong style={{ color: '#38BDF8', fontFamily: 'var(--font-mono)', fontSize: '1rem', fontVariantNumeric: 'tabular-nums' }}>
              {(energy.discharge_kwh ?? energyAny?.total_energy_discharged_kwh ?? 0).toFixed(3)}
            </strong>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column' }}>
            <span style={{ fontSize: '0.875rem', color: 'var(--muted)' }}>Regen Charged</span>
            <strong style={{ color: '#34D399', fontFamily: 'var(--font-mono)', fontSize: '1rem', fontVariantNumeric: 'tabular-nums' }}>
              {(energy.charge_kwh ?? energyAny?.total_energy_charged_kwh ?? 0).toFixed(3)}
            </strong>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column' }}>
            <span style={{ fontSize: '0.875rem', color: 'var(--muted)' }}>Net Energy</span>
            <strong style={{ color: 'var(--ink)', fontFamily: 'var(--font-mono)', fontSize: '1rem', fontVariantNumeric: 'tabular-nums' }}>
              {(energy.net_energy_kwh ?? 0).toFixed(3)}
            </strong>
          </div>
        </div>
      )}
    </div>
  )
}
