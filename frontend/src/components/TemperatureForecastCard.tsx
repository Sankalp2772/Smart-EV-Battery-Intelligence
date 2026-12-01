import React from 'react'
import { ThermometerSnowflake, TrendingUp, TrendingDown, Minus, Info } from 'lucide-react'
import { TemperatureForecast } from '../types/telemetry'

interface TemperatureForecastCardProps {
  forecast: TemperatureForecast | null
  isLoading: boolean
  error: string | null
}

export const TemperatureForecastCard: React.FC<TemperatureForecastCardProps> = ({
  forecast,
  isLoading,
  error,
}) => {
  if (isLoading && !forecast) {
    return (
      <div className="card empty-state" style={{ minHeight: '320px' }}>
        <p className="empty-state-title">Computing Temperature Forecast...</p>
      </div>
    )
  }

  if (error || !forecast) {
    return (
      <div className="card empty-state" style={{ minHeight: '320px' }}>
        <div style={{ padding: '10px', borderRadius: '14px', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)' }}>
          <ThermometerSnowflake size={32} color="#38BDF8" />
        </div>
        <p className="empty-state-title">Forecast Unavailable</p>
        <p style={{ fontSize: '0.9375rem', color: 'var(--muted)' }}>
          {error || 'Insufficient history to compute causal temperature lags (minimum 5 observations required).'}
        </p>
      </div>
    )
  }

  const {
    current_temperature,
    forecast_temperature,
    forecast_horizon_steps,
    predicted_delta_deg,
    baseline_persistence_temperature,
    evaluation_metrics,
  } = forecast

  const isRising = predicted_delta_deg > 0.05
  const isFalling = predicted_delta_deg < -0.05

  const evalAny = evaluation_metrics as Record<string, unknown> | null | undefined
  const testMae = evalAny
    ? ((evalAny.model_mae as number | undefined) ?? (evalAny.mae as number | undefined))
    : null
  const r2Score = evalAny ? (evalAny.r2 as number | undefined) : null

  return (
    <div className="card" aria-label="Temperature Forecast Module">
      <div className="card-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
          <div style={{ padding: '6px', borderRadius: '10px', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)' }}>
            <ThermometerSnowflake size={18} color="#38BDF8" />
          </div>
          <span style={{ fontWeight: 800, fontSize: '1rem', color: 'var(--ink)' }}>
            Predictive Temperature Forecast
          </span>
        </div>
        <span className="badge badge-blue">
          Horizon: +{forecast_horizon_steps} steps
        </span>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.85rem', margin: '0.85rem 0' }}>
        {/* Current Observed */}
        <div style={{ padding: '0.95rem 1.05rem', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)', borderRadius: '14px' }}>
          <p style={{ fontSize: '0.875rem', fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase' }}>
            Current Observed Temp
          </p>
          <p
            style={{
              fontSize: '1.75rem',
              fontWeight: 500,
              color: 'var(--ink)',
              fontFamily: 'var(--font-mono)',
              fontVariantNumeric: 'tabular-nums',
              marginTop: '0.25rem',
            }}
          >
            {current_temperature.toFixed(2)}{' '}
            <span style={{ fontSize: '0.9375rem', fontWeight: 500, color: 'var(--muted)' }}>°C</span>
          </p>
        </div>

        {/* Forecasted Next */}
        <div
          style={{
            padding: '0.95rem 1.05rem',
            backgroundColor: isRising ? 'var(--tint-rose)' : isFalling ? 'var(--tint-green)' : 'var(--surface-deep)',
            border: `1px solid ${isRising ? 'var(--accent-rose)' : isFalling ? 'var(--accent)' : 'var(--line)'}`,
            borderRadius: '14px',
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <p
              style={{
                fontSize: '0.875rem',
                fontWeight: 700,
                textTransform: 'uppercase',
                color: isRising ? '#FB7185' : isFalling ? '#34D399' : 'var(--muted)',
              }}
            >
              Projected (+{forecast_horizon_steps})
            </p>
            {isRising && <TrendingUp size={18} color="#FB7185" />}
            {isFalling && <TrendingDown size={18} color="#34D399" />}
            {!isRising && !isFalling && <Minus size={18} color="var(--muted)" />}
          </div>
          <p
            style={{
              fontSize: '1.75rem',
              fontWeight: 500,
              fontFamily: 'var(--font-mono)',
              fontVariantNumeric: 'tabular-nums',
              color: isRising ? '#FB7185' : isFalling ? '#34D399' : 'var(--ink)',
              marginTop: '0.25rem',
            }}
          >
            {forecast_temperature.toFixed(2)}{' '}
            <span style={{ fontSize: '0.9375rem', fontWeight: 500 }}>°C</span>
          </p>
        </div>
      </div>

      {/* Delta explanation and Persistence Baseline */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: '0.55rem',
          fontSize: '0.875rem',
          padding: '0.75rem 0.95rem',
          backgroundColor: 'var(--surface-deep)',
          border: '1px solid var(--line)',
          borderRadius: '14px',
          color: 'var(--ink)',
        }}
      >
        <Info size={18} color="#38BDF8" style={{ flexShrink: 0 }} />
        <span>
          Expected Thermal Delta:{' '}
          <strong
            style={{
              color: isRising ? '#FB7185' : isFalling ? '#34D399' : 'var(--ink)',
              fontFamily: 'var(--font-mono)',
            }}
          >
            {predicted_delta_deg >= 0 ? `+${predicted_delta_deg.toFixed(2)}` : predicted_delta_deg.toFixed(2)} °C
          </strong>{' '}
          (vs Persistence Baseline: {baseline_persistence_temperature.toFixed(2)} °C)
        </span>
      </div>

      {/* Model Performance Meta */}
      {evaluation_metrics && (
        <div
          style={{
            marginTop: '0.85rem',
            paddingTop: '0.75rem',
            borderTop: '1px solid var(--line)',
            display: 'flex',
            justifyContent: 'space-between',
            fontFamily: 'var(--font-mono)',
            fontSize: '0.875rem',
            color: 'var(--muted)',
            flexWrap: 'wrap',
            gap: '0.5rem',
          }}
        >
          <span>Model: Ridge Regression (L2)</span>
          {testMae != null && (
            <span>Validation Test MAE: {testMae.toFixed(4)}°C</span>
          )}
          {r2Score != null && <span>R² Score: {r2Score.toFixed(3)}</span>}
        </div>
      )}
    </div>
  )
}
