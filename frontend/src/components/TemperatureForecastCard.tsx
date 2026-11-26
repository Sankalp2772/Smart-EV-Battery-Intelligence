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
        <div style={{ padding: '8px', borderRadius: '50%', background: '#f1f5f9' }}>
          <ThermometerSnowflake size={32} color="#64748b" />
        </div>
        <p className="empty-state-title">Forecast Unavailable</p>
        <p style={{ fontSize: '0.825rem', color: 'var(--text-muted)' }}>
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
          <div style={{ padding: '4px', borderRadius: '8px', background: 'rgba(2, 132, 199, 0.1)' }}>
            <ThermometerSnowflake size={18} color="#0284c7" />
          </div>
          <span style={{ fontWeight: 700, fontSize: '0.95rem', color: 'var(--text-primary)' }}>
            Predictive Temperature Forecast
          </span>
        </div>
        <span className="badge badge-blue" style={{ fontSize: '0.725rem' }}>
          Horizon: +{forecast_horizon_steps} steps
        </span>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.85rem', margin: '0.75rem 0' }}>
        {/* Current Observed */}
        <div style={{ padding: '0.85rem 1rem', backgroundColor: '#f8fafc', border: '1px solid var(--border-color)', borderRadius: '10px' }}>
          <p style={{ fontSize: '0.775rem', fontWeight: 600, color: 'var(--text-secondary)' }}>Current Observed Temp</p>
          <p style={{ fontSize: '1.65rem', fontWeight: 750, color: 'var(--text-primary)', fontFamily: 'var(--font-mono)', marginTop: '0.2rem' }}>
            {current_temperature.toFixed(2)} <span style={{ fontSize: '0.85rem', fontWeight: 500, color: 'var(--text-muted)' }}>°C</span>
          </p>
        </div>

        {/* Forecasted Next */}
        <div
          style={{
            padding: '0.85rem 1rem',
            backgroundColor: isRising ? '#fff1f2' : isFalling ? '#f0fdf4' : '#f8fafc',
            border: `1px solid ${isRising ? '#fecdd3' : isFalling ? '#bbf7d0' : 'var(--border-color)'}`,
            borderRadius: '10px',
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <p style={{ fontSize: '0.775rem', fontWeight: 600, color: isRising ? '#be123c' : isFalling ? '#15803d' : 'var(--text-secondary)' }}>
              Projected (+{forecast_horizon_steps})
            </p>
            {isRising && <TrendingUp size={16} color="#e11d48" />}
            {isFalling && <TrendingDown size={16} color="#059669" />}
            {!isRising && !isFalling && <Minus size={16} color="#64748b" />}
          </div>
          <p
            style={{
              fontSize: '1.65rem',
              fontWeight: 750,
              fontFamily: 'var(--font-mono)',
              color: isRising ? '#e11d48' : isFalling ? '#059669' : 'var(--text-primary)',
              marginTop: '0.2rem',
            }}
          >
            {forecast_temperature.toFixed(2)}{' '}
            <span style={{ fontSize: '0.85rem', fontWeight: 500 }}>°C</span>
          </p>
        </div>
      </div>

      {/* Delta explanation and Persistence Baseline */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: '0.5rem',
          fontSize: '0.825rem',
          padding: '0.65rem 0.85rem',
          backgroundColor: '#f1f5f9',
          border: '1px solid var(--border-color)',
          borderRadius: '8px',
          color: 'var(--text-secondary)',
        }}
      >
        <Info size={16} color="#0284c7" />
        <span>
          Expected Thermal Delta:{' '}
          <strong
            style={{
              color: isRising ? '#e11d48' : isFalling ? '#059669' : 'var(--text-primary)',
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
            marginTop: '0.75rem',
            paddingTop: '0.65rem',
            borderTop: '1px solid var(--border-color)',
            display: 'flex',
            justifyContent: 'space-between',
            fontSize: '0.75rem',
            color: 'var(--text-muted)',
            flexWrap: 'wrap',
            gap: '0.4rem',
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
