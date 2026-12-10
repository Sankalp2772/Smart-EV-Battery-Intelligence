import React from 'react'
import { ShieldAlert, Gauge, CheckCircle2, Flame } from 'lucide-react'
import { BmsPowerLimitResponse } from '../types/telemetry'

interface BmsPowerLimitCardProps {
  powerLimit: BmsPowerLimitResponse | null
  isLoading: boolean
  error?: string | null
}

export const BmsPowerLimitCard: React.FC<BmsPowerLimitCardProps> = ({
  powerLimit,
  isLoading,
  error = null,
}) => {
  if (isLoading && !powerLimit) {
    return (
      <div className="card empty-state" style={{ minHeight: '320px' }}>
        <p className="empty-state-title">Calculating Safe BMS Power Limit...</p>
      </div>
    )
  }

  if (error || !powerLimit) {
    return (
      <div className="card empty-state" style={{ minHeight: '320px' }}>
        <div
          style={{
            padding: '10px',
            borderRadius: '14px',
            backgroundColor: 'var(--surface-deep)',
            border: '1px solid var(--line)',
          }}
        >
          <Gauge size={32} color="#38BDF8" />
        </div>
        <p className="empty-state-title">BMS Power Limit Unavailable</p>
        <p style={{ fontSize: '0.9375rem', color: 'var(--muted)' }}>
          {error || 'Ingest telemetry data to predict the safe BMS thermal power ceiling.'}
        </p>
      </div>
    )
  }

  const isCritical = powerLimit.status === 'CRITICAL_THROTTLE'
  const isDerate = powerLimit.status === 'DERATE_REQUIRED'
  const isCaution = powerLimit.status === 'CAUTION'

  const statusColor = isCritical
    ? '#FB7185'
    : isDerate || isCaution
    ? '#FBBF24'
    : '#34D399'

  const badgeClass = isCritical
    ? 'badge-rose'
    : isDerate || isCaution
    ? 'badge-yellow'
    : 'badge-green'

  const statusLabel =
    powerLimit.status === 'CRITICAL_THROTTLE'
      ? 'Critical Cutoff'
      : powerLimit.status === 'DERATE_REQUIRED'
      ? `Derate -${powerLimit.derating_percent.toFixed(0)}%`
      : powerLimit.status === 'CAUTION'
      ? 'Caution Cap'
      : 'Full Power Safe'

  const safeRatio =
    powerLimit.rated_max_power_kw > 0
      ? Math.min(100, Math.max(0, (powerLimit.recommended_max_power_kw / powerLimit.rated_max_power_kw) * 100))
      : 100

  return (
    <div className="card" aria-label="BMS Power Limit Module">
      <div className="card-header" style={{ flexWrap: 'wrap', gap: '0.5rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
          <div
            style={{
              padding: '6px',
              borderRadius: '10px',
              backgroundColor: 'var(--surface-deep)',
              border: '1px solid var(--line)',
            }}
          >
            {isCritical || isDerate ? (
              <ShieldAlert size={18} color={statusColor} />
            ) : (
              <CheckCircle2 size={18} color={statusColor} />
            )}
          </div>
          <span style={{ fontWeight: 800, fontSize: '1rem', color: 'var(--ink)' }}>
            BMS Safe Power Limit
          </span>
        </div>
        <span className={`badge ${badgeClass}`}>{statusLabel}</span>
      </div>

      {/* Recommended Max Power Block */}
      <div
        style={{
          padding: '1.15rem 1.25rem',
          backgroundColor: isCritical ? 'var(--tint-rose)' : isDerate ? 'var(--tint-yellow)' : 'var(--surface-deep)',
          border: `1px solid ${isCritical ? 'var(--accent-rose)' : isDerate ? 'var(--accent-yellow)' : 'var(--line)'}`,
          borderRadius: '16px',
          display: 'flex',
          flexDirection: 'column',
          gap: '0.55rem',
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
          <span style={{ fontSize: '0.875rem', fontWeight: 700, textTransform: 'uppercase', color: 'var(--muted)' }}>
            Max Safe BMS Limit (To Stay &lt; {powerLimit.temp_limit_c.toFixed(0)}°C)
          </span>
          <span style={{ fontSize: '0.875rem', fontFamily: 'var(--font-mono)', color: 'var(--muted)' }}>
            Rated: {powerLimit.rated_max_power_kw.toFixed(2)} kW
          </span>
        </div>

        <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.5rem', flexWrap: 'wrap' }}>
          <span
            style={{
              fontSize: '2.35rem',
              fontWeight: 500,
              fontFamily: 'var(--font-mono)',
              fontVariantNumeric: 'tabular-nums',
              color: statusColor,
              letterSpacing: '-0.02em',
            }}
          >
            {powerLimit.recommended_max_power_kw.toFixed(2)}
          </span>
          <span style={{ fontSize: '1.05rem', fontWeight: 500, fontFamily: 'var(--font-mono)', color: 'var(--muted)' }}>
            kW
          </span>
          <span
            style={{
              fontSize: '0.875rem',
              fontFamily: 'var(--font-mono)',
              color: 'var(--ink)',
              backgroundColor: 'var(--paper)',
              padding: '3px 10px',
              borderRadius: '8px',
              border: '1px solid var(--line)',
            }}
          >
            {Math.round(powerLimit.recommended_max_power_w)} W · {powerLimit.recommended_max_current_a.toFixed(1)} A
          </span>
        </div>

        {/* Safe Power Ceiling Progress Bar */}
        <div className="soc-progress-track" style={{ height: '12px', margin: '0.25rem 0 0 0' }}>
          <div
            className="soc-progress-fill"
            style={{
              width: `${safeRatio}%`,
              backgroundColor: statusColor,
            }}
          />
        </div>
      </div>

      {/* Thermal & Load Comparison */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.85rem', marginTop: '0.95rem' }}>
        <div style={{ padding: '0.9rem 1rem', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)', borderRadius: '14px' }}>
          <p style={{ fontSize: '0.875rem', fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase' }}>
            Current Draw
          </p>
          <p
            style={{
              fontSize: '1.3rem',
              fontWeight: 500,
              color: powerLimit.current_power_kw > powerLimit.recommended_max_power_kw ? '#FB7185' : 'var(--ink)',
              fontFamily: 'var(--font-mono)',
              fontVariantNumeric: 'tabular-nums',
              marginTop: '0.2rem',
            }}
          >
            {powerLimit.current_power_kw.toFixed(2)} kW
          </p>
        </div>

        <div style={{ padding: '0.9rem 1rem', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)', borderRadius: '14px' }}>
          <p style={{ fontSize: '0.875rem', fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase' }}>
            Thermal Headroom
          </p>
          <p
            style={{
              fontSize: '1.3rem',
              fontWeight: 500,
              color: powerLimit.thermal_headroom_c <= 3 ? '#FB7185' : '#34D399',
              fontFamily: 'var(--font-mono)',
              fontVariantNumeric: 'tabular-nums',
              marginTop: '0.2rem',
            }}
          >
            {powerLimit.thermal_headroom_c.toFixed(1)} °C
          </p>
        </div>
      </div>

      {/* Explanation */}
      <div
        style={{
          marginTop: '0.95rem',
          paddingTop: '0.75rem',
          borderTop: '1px solid var(--line)',
          display: 'flex',
          alignItems: 'flex-start',
          gap: '0.5rem',
          fontSize: '0.875rem',
          color: 'var(--muted)',
        }}
      >
        <Flame size={17} color={statusColor} style={{ flexShrink: 0, marginTop: '2px' }} />
        <span style={{ lineHeight: 1.45 }}>{powerLimit.explanation}</span>
      </div>
    </div>
  )
}
