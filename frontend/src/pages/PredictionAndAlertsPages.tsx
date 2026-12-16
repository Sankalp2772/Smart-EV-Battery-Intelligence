import React, { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from 'recharts'
import { Thermometer, ShieldAlert, CheckCircle2, BellRing, Bot } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { buggyApi } from '../services/buggyApi'

export const TemperaturePredictionPage: React.FC = () => {
  const { activeBattery } = useAuth()
  const [pred, setPred] = useState<any>(null)
  const [history, setHistory] = useState<any[]>([])
  const [metrics, setMetrics] = useState<any>(null)
  const [safeCurr, setSafeCurr] = useState<any>(null)

  const load = useCallback(async () => {
    if (!activeBattery) return
    const [p, h, m, sc] = await Promise.allSettled([
      buggyApi.getLatestPrediction(activeBattery.id),
      buggyApi.getPredictionHistory(activeBattery.id),
      buggyApi.getPredictionMetrics(activeBattery.id),
      buggyApi.getRecommendedCurrent(activeBattery.id, 10),
    ])
    if (p.status === 'fulfilled') setPred(p.value)
    if (h.status === 'fulfilled') setHistory(h.value.items || [])
    if (m.status === 'fulfilled') setMetrics(m.value)
    if (sc.status === 'fulfilled') setSafeCurr(sc.value)
  }, [activeBattery])

  useEffect(() => {
    load()
  }, [load])

  const comparisonData = history.map((item) => ({
    time: new Date(item.timestamp).toLocaleTimeString([], { hour12: false, hour: '2-digit', minute: '2-digit' }),
    actual: item.actual_temperature,
    pred5m: item.predicted_5m,
    pred10m: item.predicted_10m,
    pred20m: item.predicted_20m,
  }))

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      <div>
        <h1 style={{ fontSize: '1.5rem', fontWeight: 800, textTransform: 'uppercase' }}>
          Battery Temperature Prediction (5 / 10 / 15 / 20 Min)
        </h1>
        <p style={{ color: 'var(--muted)', fontSize: '0.9rem' }}>
          Hybrid physics-informed + XGBoost thermal forecasting with dynamic safe discharge current advisory.
        </p>
      </div>

      {/* Multi-Horizon Forecast Cards */}
      <div className="card">
        <div className="card-header">
          <span><Thermometer size={18} style={{ marginRight: '6px', verticalAlign: 'text-bottom' }} />Forecast Horizons</span>
          <span className="badge badge-blue">Model: {pred?.model_version || 'unavailable'} ({pred?.confidence || 'unavailable'})</span>
        </div>

        {pred?.prediction_available ? (
          <>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))', gap: '0.85rem' }}>
              {[
                ['Current Temp', `${pred.current_temperature}°C`],
                ['+5 Min Forecast', `${pred.predicted_5m}°C`],
                ['+10 Min Forecast', `${pred.predicted_10m}°C`],
                ['+15 Min Forecast', `${pred.predicted_15m}°C`],
                ['+20 Min Forecast', `${pred.predicted_20m}°C`],
                ['Expected Peak (20m)', `${pred.predicted_peak_20m}°C`],
                ['Rise Rate', `${pred.temp_rise_rate_c_per_min} °C/min`],
                ['Time to Warn / Crit', `${pred.time_to_warning_min ?? 'Safe'}m / ${pred.time_to_critical_min ?? 'Safe'}m`],
              ].map(([k, v]) => (
                <div key={String(k)} style={{ padding: '0.9rem', borderRadius: '14px', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)' }}>
                  <div style={{ fontSize: '0.78rem', color: 'var(--muted)', textTransform: 'uppercase' }}>{k}</div>
                  <div style={{ fontSize: '1.3rem', fontFamily: 'var(--font-mono)', color: 'var(--ink)', marginTop: '0.25rem' }}>{v}</div>
                </div>
              ))}
            </div>
            {pred.reason && (
              <p style={{ marginTop: '0.85rem', fontSize: '0.875rem', color: '#FBBF24' }}>{pred.reason}</p>
            )}
          </>
        ) : (
          <p style={{ color: 'var(--muted)' }}>{pred?.reason || 'No prediction available yet.'}</p>
        )}
      </div>

      {/* Dynamic Safe Current Recommendation */}
      <div className="card" style={{ borderLeft: '4px solid #38BDF8' }}>
        <div className="card-header">
          <span>Dynamic Safe Current Recommendation (Advisory Only)</span>
          <span className={`badge ${safeCurr?.required_reduction_a > 0 ? 'badge-yellow' : 'badge-green'}`}>
            {safeCurr?.available ? safeCurr.confidence : 'UNAVAILABLE'}
          </span>
        </div>
        {safeCurr?.available ? (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '0.85rem' }}>
            <div style={{ padding: '0.9rem', borderRadius: '14px', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)' }}>
              <div style={{ fontSize: '0.78rem', color: 'var(--muted)' }}>Current Draw</div>
              <div style={{ fontSize: '1.4rem', fontFamily: 'var(--font-mono)' }}>{safeCurr.current_battery_current_a} A</div>
            </div>
            <div style={{ padding: '0.9rem', borderRadius: '14px', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)' }}>
              <div style={{ fontSize: '0.78rem', color: 'var(--muted)' }}>Recommended Max Current</div>
              <div style={{ fontSize: '1.4rem', fontFamily: 'var(--font-mono)', color: '#34D399' }}>{safeCurr.recommended_max_current_a} A</div>
            </div>
            <div style={{ padding: '0.9rem', borderRadius: '14px', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)' }}>
              <div style={{ fontSize: '0.78rem', color: 'var(--muted)' }}>Required Reduction</div>
              <div style={{ fontSize: '1.4rem', fontFamily: 'var(--font-mono)', color: '#FBBF24' }}>{safeCurr.required_reduction_a} A</div>
            </div>
            <div style={{ padding: '0.9rem', borderRadius: '14px', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)' }}>
              <div style={{ fontSize: '0.78rem', color: 'var(--muted)' }}>Pred Temp @ Recommended</div>
              <div style={{ fontSize: '1.4rem', fontFamily: 'var(--font-mono)' }}>{safeCurr.predicted_temp_at_recommended_c}°C</div>
            </div>
          </div>
        ) : null}
        <p style={{ marginTop: '0.85rem', fontSize: '0.9rem', color: 'var(--muted)' }}>{safeCurr?.reason}</p>
      </div>

      {/* Actual vs Predicted Comparison Chart */}
      <div className="card">
        <div className="card-header">
          <span>Predicted vs Actual Battery Temperature Comparison</span>
          <span className="badge badge-green">
            Live 5m MAE: {metrics?.live_comparison?.live_5m_mae != null ? `${metrics.live_comparison.live_5m_mae}°C` : 'Collecting samples'}
          </span>
        </div>
        {comparisonData.length === 0 ? (
          <p style={{ color: 'var(--muted)' }}>No stored prediction history yet.</p>
        ) : (
          <div style={{ width: '100%', height: '280px' }}>
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={comparisonData}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(56, 189, 248, 0.16)" />
                <XAxis dataKey="time" stroke="#94A3B8" />
                <YAxis stroke="#38BDF8" unit="°C" />
                <Tooltip contentStyle={{ backgroundColor: '#0B1120', borderColor: '#38BDF8' }} />
                <Legend />
                <Line type="monotone" dataKey="actual" name="Actual Temp (°C)" stroke="#34D399" strokeWidth={2} />
                <Line type="monotone" dataKey="pred10m" name="Predicted +10m (°C)" stroke="#38BDF8" strokeDasharray="4 4" />
                <Line type="monotone" dataKey="pred20m" name="Predicted +20m (°C)" stroke="#A78BFA" strokeDasharray="2 2" />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>
    </div>
  )
}

export const AlertsPage: React.FC = () => {
  const { activeBattery } = useAuth()
  const navigate = useNavigate()
  const [alerts, setAlerts] = useState<any[]>([])
  const [unackOnly, setUnackOnly] = useState(false)
  const [diagnosingId, setDiagnosingId] = useState<string | null>(null)

  const loadAlerts = useCallback(async () => {
    if (!activeBattery) return
    const res = await buggyApi.listAlerts(activeBattery.id, unackOnly)
    setAlerts(res.items || [])
  }, [activeBattery, unackOnly])

  useEffect(() => {
    loadAlerts()
  }, [loadAlerts])

  const handleAck = async (id: string) => {
    await buggyApi.acknowledgeAlert(id)
    await loadAlerts()
  }

  const handleDiagnoseAlert = async (alertId: string) => {
    if (!activeBattery) return
    setDiagnosingId(alertId)
    try {
      await buggyApi.triggerAgentTriage({ battery_profile_id: activeBattery.id, alert_id: alertId })
      navigate('/triage')
    } finally {
      setDiagnosingId(null)
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem' }}>
        <div>
          <h1 style={{ fontSize: '1.5rem', fontWeight: 800, textTransform: 'uppercase' }}>Predictive Alerts &amp; Safety Warnings</h1>
          <p style={{ color: 'var(--muted)', fontSize: '0.9rem' }}>Thermal threshold breaches, rapid rise rates, missing sensors, and stale telemetry flags.</p>
        </div>
        <label style={{ display: 'inline-flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.9rem' }}>
          <input type="checkbox" checked={unackOnly} onChange={(e) => setUnackOnly(e.target.checked)} />
          <span>Unacknowledged only</span>
        </label>
      </div>

      {alerts.length === 0 ? (
        <div className="card empty-state">
          <CheckCircle2 size={36} color="#34D399" />
          <p className="empty-state-title">No Alerts Recorded</p>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
          {alerts.map((a) => (
            <div
              key={a.id}
              className="card"
              style={{
                borderLeft: `4px solid ${a.severity === 'critical' ? '#FB7185' : '#FBBF24'}`,
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                gap: '1rem',
                flexWrap: 'wrap',
              }}
            >
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
                <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', flexWrap: 'wrap' }}>
                  <span className={`badge ${a.severity === 'critical' ? 'badge-rose' : 'badge-yellow'}`}>
                    {a.severity === 'critical' ? <ShieldAlert size={13} /> : <BellRing size={13} />} {a.severity.toUpperCase()}
                  </span>
                  <span className="badge badge-blue">{a.alert_type}</span>
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.85rem', color: 'var(--muted)' }}>
                    {new Date(a.timestamp).toLocaleString()}
                  </span>
                </div>
                <strong style={{ color: 'var(--ink)' }}>{a.trigger_condition}</strong>
                <span style={{ fontSize: '0.875rem', color: 'var(--muted)' }}>Recommendation: {a.recommendation}</span>
                {(a.actual_temperature != null || a.predicted_temperature != null) && (
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.85rem', color: 'var(--accent)' }}>
                    Actual: {a.actual_temperature ?? '--'}°C · Predicted: {a.predicted_temperature ?? '--'}°C {a.forecast_horizon_min ? `(+${a.forecast_horizon_min}m)` : ''}
                  </span>
                )}
              </div>

              {a.acknowledged ? (
                <span className="badge badge-green">Acknowledged</span>
              ) : (
                <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                  <button
                    type="button"
                    className="btn btn-primary"
                    style={{ minHeight: '40px' }}
                    disabled={diagnosingId === a.id}
                    onClick={() => handleDiagnoseAlert(a.id)}
                  >
                    <Bot size={15} />
                    <span>{diagnosingId === a.id ? 'Diagnosing...' : 'Diagnose with Agent'}</span>
                  </button>
                  <button type="button" className="btn btn-secondary" style={{ minHeight: '40px' }} onClick={() => handleAck(a.id)}>
                    Acknowledge
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
