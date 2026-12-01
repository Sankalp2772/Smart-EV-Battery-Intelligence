import React from 'react'
import { BatterySoHResponse } from '../types/telemetry'

interface BatterySoHCardProps {
  soh: BatterySoHResponse | null
  isLoading?: boolean
  error?: string | null
}

export const BatterySoHCard: React.FC<BatterySoHCardProps> = ({
  soh,
  isLoading = false,
  error = null,
}) => {
  if (isLoading && !soh) {
    return (
      <div className="card" style={{ padding: '2rem', textAlign: 'center' }}>
        <span className="spinner" style={{ margin: '0 auto 0.75rem auto', display: 'block' }} />
        <span style={{ fontSize: '0.9375rem', color: 'var(--muted)' }}>
          Calculating Battery State of Health &amp; Degradation...
        </span>
      </div>
    )
  }

  if (error) {
    return (
      <div className="card" style={{ padding: '1.5rem', borderLeft: '4px solid var(--accent-rose)' }}>
        <h3 style={{ fontSize: '1rem', fontWeight: 800, color: 'var(--accent-rose)', margin: 0 }}>
          Battery State of Health Unavailable
        </h3>
        <p style={{ fontSize: '0.9375rem', color: 'var(--muted)', marginTop: '0.25rem' }}>{error}</p>
      </div>
    )
  }

  if (!soh) {
    return (
      <div className="card" style={{ padding: '1.5rem', textAlign: 'center', color: 'var(--muted)' }}>
        <p style={{ fontSize: '0.9375rem', margin: 0 }}>No battery health data available for this vehicle profile.</p>
      </div>
    )
  }

  const getStatusBadge = (classification: string) => {
    switch (classification) {
      case 'EXCELLENT':
        return {
          bg: 'var(--tint-green)',
          color: '#34D399',
          border: 'rgba(52, 211, 153, 0.45)',
          dot: '#34D399',
          label: 'EXCELLENT (≥90%)',
        }
      case 'GOOD':
        return {
          bg: 'var(--tint-blue)',
          color: '#38BDF8',
          border: 'rgba(56, 189, 248, 0.45)',
          dot: '#38BDF8',
          label: 'GOOD (80–89%)',
        }
      case 'DEGRADED':
        return {
          bg: 'var(--tint-yellow)',
          color: '#FBBF24',
          border: 'rgba(251, 191, 36, 0.45)',
          dot: '#FBBF24',
          label: 'DEGRADED (70–79%)',
        }
      case 'REPLACE':
        return {
          bg: 'var(--tint-rose)',
          color: '#FB7185',
          border: 'rgba(251, 113, 133, 0.45)',
          dot: '#FB7185',
          label: 'REPLACE REQUIRED (<70%)',
        }
      default:
        return {
          bg: 'var(--surface-deep)',
          color: 'var(--muted)',
          border: 'var(--line)',
          dot: 'var(--muted)',
          label: 'INSUFFICIENT CYCLE DATA',
        }
    }
  }

  const badge = getStatusBadge(soh.health_classification)
  const sohDisplay =
    soh.soh_percentage !== null && soh.soh_percentage !== undefined
      ? `${soh.soh_percentage.toFixed(1)}%`
      : 'Pending Cycle'

  const radius = 40
  const circumference = 2 * Math.PI * radius
  const validPct = Math.min(Math.max(soh.soh_percentage ?? 0, 0), 100)
  const strokeDashoffset = circumference - (validPct / 100) * circumference

  const gaugeStrokeColor =
    soh.soh_percentage === null || soh.soh_percentage === undefined
      ? 'var(--muted)'
      : soh.soh_percentage >= 80
      ? '#34D399'
      : soh.soh_percentage >= 70
      ? '#FBBF24'
      : '#FB7185'

  return (
    <div className="card" style={{ padding: '1.5rem', marginBottom: '0.25rem' }}>
      {/* Header */}
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '0.75rem',
          paddingBottom: '0.85rem',
          borderBottom: '1px solid var(--line)',
          marginBottom: '1.1rem',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem' }}>
          <div
            style={{
              width: '40px',
              height: '40px',
              borderRadius: '12px',
              backgroundColor: 'var(--surface-deep)',
              border: '1px solid var(--line)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: '#34D399',
            }}
          >
            <svg
              style={{ width: '20px', height: '20px', display: 'block' }}
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z"
              />
            </svg>
          </div>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', flexWrap: 'wrap' }}>
              <h3 style={{ fontSize: '1.05rem', fontWeight: 800, textTransform: 'uppercase', color: 'var(--ink)', margin: 0 }}>
                Battery State of Health (SoH)
              </h3>
              <span
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '0.4rem',
                  padding: '0.2rem 0.65rem',
                  borderRadius: '8px',
                  fontFamily: 'var(--font-mono)',
                  fontSize: '0.875rem',
                  fontWeight: 500,
                  backgroundColor: badge.bg,
                  color: badge.color,
                  border: `1px solid ${badge.border}`,
                }}
              >
                <span
                  style={{
                    width: '7px',
                    height: '7px',
                    borderRadius: '2px',
                    backgroundColor: badge.dot,
                  }}
                />
                {badge.label}
              </span>
            </div>
            <p style={{ fontSize: '0.875rem', color: 'var(--muted)', margin: '0.2rem 0 0 0' }}>
              Coulomb-counted capacity retention, step-load internal resistance, and degradation lifecycle
            </p>
          </div>
        </div>

        <span
          style={{
            fontSize: '0.875rem',
            fontFamily: 'var(--font-mono)',
            padding: '0.25rem 0.65rem',
            borderRadius: '8px',
            backgroundColor: 'var(--surface-deep)',
            color: 'var(--accent)',
            border: '1px solid var(--line)',
          }}
        >
          Source: {soh.data_quality_status}
        </span>
      </div>

      {/* Main Grid: Left Gauge + Right Metric Tiles */}
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '1.5rem', alignItems: 'center' }}>
        <div
          style={{
            flex: '0 0 210px',
            maxWidth: '230px',
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            justifyContent: 'center',
            padding: '1.15rem',
            borderRadius: '16px',
            backgroundColor: 'var(--surface-deep)',
            border: '1px solid var(--line)',
          }}
        >
          <div style={{ position: 'relative', width: '108px', height: '108px' }}>
            <svg
              style={{
                width: '108px',
                height: '108px',
                transform: 'rotate(-90deg)',
                display: 'block',
              }}
              viewBox="0 0 100 100"
            >
              <circle
                cx="50"
                cy="50"
                r={radius}
                stroke="rgba(56, 189, 248, 0.16)"
                strokeWidth="8"
                fill="none"
              />
              <circle
                cx="50"
                cy="50"
                r={radius}
                stroke={gaugeStrokeColor}
                strokeWidth="8"
                strokeDasharray={circumference}
                strokeDashoffset={soh.soh_percentage !== null ? strokeDashoffset : circumference}
                strokeLinecap="round"
                fill="none"
                style={{ transition: 'stroke-dashoffset 0.8s ease' }}
              />
            </svg>
            <div
              style={{
                position: 'absolute',
                inset: 0,
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                justifyContent: 'center',
                textAlign: 'center',
              }}
            >
              <span
                style={{
                  fontSize: '1.25rem',
                  fontWeight: 500,
                  fontFamily: 'var(--font-mono)',
                  fontVariantNumeric: 'tabular-nums',
                  color: 'var(--ink)',
                  lineHeight: 1.05,
                }}
              >
                {sohDisplay}
              </span>
              <span
                style={{
                  fontSize: '0.875rem',
                  fontWeight: 700,
                  color: 'var(--muted)',
                  textTransform: 'uppercase',
                  marginTop: '0.2rem',
                }}
              >
                SoH
              </span>
            </div>
          </div>

          <div style={{ marginTop: '0.75rem', textAlign: 'center' }}>
            <span style={{ fontSize: '0.875rem', fontWeight: 500, fontFamily: 'var(--font-mono)', color: 'var(--muted)' }}>
              {soh.estimated_capacity_ah !== null && soh.rated_capacity_ah !== null
                ? `${soh.estimated_capacity_ah} Ah est. / ${soh.rated_capacity_ah} Ah rated`
                : soh.rated_capacity_ah !== null
                ? `Rated: ${soh.rated_capacity_ah} Ah`
                : 'Awaiting verified profile capacity'}
            </span>
          </div>
        </div>

        {/* Right Column: Key Diagnostic Metric Tiles */}
        <div
          style={{
            flex: '1 1 320px',
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))',
            gap: '0.85rem',
          }}
        >
          {/* Internal Resistance */}
          <div style={{ padding: '0.9rem', borderRadius: '14px', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)' }}>
            <span style={{ fontSize: '0.875rem', fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase' }}>
              Internal Resistance
            </span>
            <div style={{ marginTop: '0.4rem' }}>
              <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.25rem' }}>
                <span style={{ fontSize: '1.35rem', fontWeight: 500, fontFamily: 'var(--font-mono)', color: 'var(--accent)' }}>
                  {soh.estimated_internal_resistance_mohm !== null && soh.estimated_internal_resistance_mohm !== undefined
                    ? soh.estimated_internal_resistance_mohm.toFixed(1)
                    : '—'}
                </span>
                <span style={{ fontSize: '0.875rem', fontFamily: 'var(--font-mono)', color: 'var(--muted)' }}>mΩ</span>
              </div>
              <span style={{ fontSize: '0.875rem', color: 'var(--muted)', display: 'block', marginTop: '0.2rem' }}>
                {soh.resistance_transitions_analyzed > 0
                  ? `${soh.resistance_transitions_analyzed} step load events`
                  : 'Requires |ΔI| ≥ 5A step'}
              </span>
            </div>
          </div>

          {/* Equivalent Full Cycles */}
          <div style={{ padding: '0.9rem', borderRadius: '14px', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)' }}>
            <span style={{ fontSize: '0.875rem', fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase' }}>
              Equivalent Cycles
            </span>
            <div style={{ marginTop: '0.4rem' }}>
              <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.25rem' }}>
                <span style={{ fontSize: '1.35rem', fontWeight: 500, fontFamily: 'var(--font-mono)', color: 'var(--ink)' }}>
                  {soh.equivalent_full_cycles !== null && soh.equivalent_full_cycles !== undefined
                    ? soh.equivalent_full_cycles.toFixed(2)
                    : '—'}
                </span>
                <span style={{ fontSize: '0.875rem', fontFamily: 'var(--font-mono)', color: 'var(--muted)' }}>EFC</span>
              </div>
              <span style={{ fontSize: '0.875rem', color: 'var(--muted)', display: 'block', marginTop: '0.2rem' }}>
                {soh.discharge_throughput_ah > 0
                  ? `${soh.discharge_throughput_ah.toFixed(1)} Ah discharged`
                  : 'Awaiting drive telemetry'}
              </span>
            </div>
          </div>

          {/* Remaining Useful Life */}
          <div style={{ padding: '0.9rem', borderRadius: '14px', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)' }}>
            <span style={{ fontSize: '0.875rem', fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase' }}>
              Remaining Useful Life
            </span>
            <div style={{ marginTop: '0.4rem' }}>
              <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.25rem' }}>
                <span style={{ fontSize: '1.35rem', fontWeight: 500, fontFamily: 'var(--font-mono)', color: 'var(--accent)' }}>
                  {soh.estimated_rul_cycles !== null && soh.estimated_rul_cycles !== undefined
                    ? soh.estimated_rul_cycles
                    : '—'}
                </span>
                <span style={{ fontSize: '0.875rem', fontFamily: 'var(--font-mono)', color: 'var(--muted)' }}>cycles</span>
              </div>
              <span style={{ fontSize: '0.875rem', color: 'var(--muted)', display: 'block', marginTop: '0.2rem' }}>
                Target: 80% EOL Retention
              </span>
            </div>
          </div>

          {/* Cumulative Charge Throughput */}
          <div style={{ padding: '0.9rem', borderRadius: '14px', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)' }}>
            <span style={{ fontSize: '0.875rem', fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase' }}>
              Charge Throughput
            </span>
            <div style={{ marginTop: '0.4rem' }}>
              <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.25rem' }}>
                <span style={{ fontSize: '1.35rem', fontWeight: 500, fontFamily: 'var(--font-mono)', color: 'var(--ink)' }}>
                  {soh.charge_throughput_ah.toFixed(1)}
                </span>
                <span style={{ fontSize: '0.875rem', fontFamily: 'var(--font-mono)', color: 'var(--muted)' }}>Ah</span>
              </div>
              <span style={{ fontSize: '0.875rem', color: 'var(--muted)', display: 'block', marginTop: '0.2rem' }}>
                Delivered into pack
              </span>
            </div>
          </div>

          {/* Cumulative Discharge Throughput */}
          <div style={{ padding: '0.9rem', borderRadius: '14px', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)' }}>
            <span style={{ fontSize: '0.875rem', fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase' }}>
              Discharge Throughput
            </span>
            <div style={{ marginTop: '0.4rem' }}>
              <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.25rem' }}>
                <span style={{ fontSize: '1.35rem', fontWeight: 500, fontFamily: 'var(--font-mono)', color: 'var(--ink)' }}>
                  {soh.discharge_throughput_ah.toFixed(1)}
                </span>
                <span style={{ fontSize: '0.875rem', fontFamily: 'var(--font-mono)', color: 'var(--muted)' }}>Ah</span>
              </div>
              <span style={{ fontSize: '0.875rem', color: 'var(--muted)', display: 'block', marginTop: '0.2rem' }}>
                Drawn by motor / loads
              </span>
            </div>
          </div>

          {/* Capacity Retention */}
          <div style={{ padding: '0.9rem', borderRadius: '14px', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)' }}>
            <span style={{ fontSize: '0.875rem', fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase' }}>
              Capacity Retention
            </span>
            <div style={{ marginTop: '0.4rem' }}>
              <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.25rem' }}>
                <span style={{ fontSize: '1.35rem', fontWeight: 500, fontFamily: 'var(--font-mono)', color: 'var(--ink)' }}>
                  {soh.capacity_retention_pct !== null && soh.capacity_retention_pct !== undefined
                    ? `${soh.capacity_retention_pct.toFixed(1)}%`
                    : '—'}
                </span>
              </div>
              <span style={{ fontSize: '0.875rem', color: 'var(--muted)', display: 'block', marginTop: '0.2rem' }}>
                vs. Factory Rated Ah
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Explanatory Note Footer */}
      {soh.explanation && (
        <div
          style={{
            marginTop: '1.1rem',
            paddingTop: '0.85rem',
            borderTop: '1px solid var(--line)',
            display: 'flex',
            alignItems: 'flex-start',
            gap: '0.5rem',
            fontSize: '0.875rem',
            color: 'var(--muted)',
          }}
        >
          <svg
            style={{ width: '16px', height: '16px', flexShrink: 0, marginTop: '3px', color: 'var(--accent)' }}
            fill="none"
            viewBox="0 0 24 24"
            stroke="currentColor"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2}
              d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"
            />
          </svg>
          <span style={{ lineHeight: 1.45 }}>
            <strong style={{ color: 'var(--ink)', fontWeight: 700 }}>Diagnostic Note:</strong> {soh.explanation}
          </span>
        </div>
      )}
    </div>
  )
}
