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
      <div className="card empty-state">
        <p className="empty-state-title">Computing Temperature Forecast...</p>
      </div>
    )
  }

  if (error || !forecast) {
    return (
      <div className="card empty-state">
        <ThermometerSnowflake size={32} color="#64748b" />
        <p className="empty-state-title">Forecast Unavailable</p>
        <p style={{ fontSize: '0.8125rem' }}>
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

  return (
    <div className="card" aria-label="Temperature Forecast Module">
      <div className="card-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <ThermometerSnowflake size={18} color="#38bdf8" />
          <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>
            Predictive Temperature Forecast
          </span>
        </div>
        <span className="status-pill status-healthy" style={{ fontSize: '0.7rem' }}>
          Horizon: +{forecast_horizon_steps} steps
        </span>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem', margin: '0.5rem 0' }}>
        {/* Current Observed */}
        <div style={{ padding: '0.75rem', backgroundColor: 'var(--bg-subtle)', borderRadius: '8px' }}>
          <p style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>Current Observed Temp</p>
          <p style={{ fontSize: '1.5rem', fontWeight: 700, fontFamily: 'var(--font-mono)' }}>
            {current_temperature.toFixed(2)} <span style={{ fontSize: '0.85rem' }}>°C</span>
          </p>
        </div>

        {/* Forecasted Value */}
        <div style={{ padding: '0.75rem', backgroundColor: 'var(--bg-subtle)', borderRadius: '8px' }}>
          <p style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>
            Forecast (+{forecast_horizon_steps}s)
          </p>
          <p style={{ fontSize: '1.5rem', fontWeight: 700, fontFamily: 'var(--font-mono)', color: 'var(--accent-blue)' }}>
            {forecast_temperature.toFixed(2)} <span style={{ fontSize: '0.85rem' }}>°C</span>
          </p>
        </div>
      </div>

      {/* Delta trend */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.8125rem' }}>
        {isRising ? (
          <>
            <TrendingUp size={16} color="var(--accent-rose)" />
            <span style={{ color: 'var(--accent-rose)' }}>
              Projected warming of +{predicted_delta_deg.toFixed(2)}°C over horizon
            </span>
          </>
        ) : isFalling ? (
          <>
            <TrendingDown size={16} color="var(--accent-blue)" />
            <span style={{ color: 'var(--accent-blue)' }}>
              Projected cooling of {predicted_delta_deg.toFixed(2)}°C over horizon
            </span>
          </>
        ) : (
          <>
            <Minus size={16} color="var(--text-muted)" />
            <span style={{ color: 'var(--text-muted)' }}>Steady thermal equilibrium</span>
          </>
        )}
      </div>

      {/* Model vs Persistence Baseline Comparison */}
      <div
        style={{
          fontSize: '0.75rem',
          padding: '0.6rem 0.8rem',
          backgroundColor: 'rgba(56, 189, 248, 0.05)',
          borderRadius: '6px',
          border: '1px solid rgba(56, 189, 248, 0.15)',
          marginTop: '0.25rem',
        }}
      >
        <p style={{ color: 'var(--text-secondary)', marginBottom: '0.2rem' }}>
          <strong>Persistence Baseline (Current Temp):</strong> {baseline_persistence_temperature.toFixed(2)}°C
        </p>
        {evaluation_metrics && (
          <div style={{ color: 'var(--text-muted)', display: 'flex', flexDirection: 'column', gap: '0.2rem' }}>
            <span>
              Validation Test MAE: {evaluation_metrics.model_mae.toFixed(4)}°C | Baseline MAE:{' '}
              {evaluation_metrics.baseline_persistence_mae.toFixed(4)}°C
            </span>
            <span style={{ fontStyle: 'italic', fontSize: '0.7rem' }}>
              <Info size={11} style={{ display: 'inline', marginRight: '3px' }} />
              {evaluation_metrics.notes}
            </span>
          </div>
        )}
      </div>
    </div>
  )
}
