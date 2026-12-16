import React, { useEffect, useState, useCallback } from 'react'
import { Link } from 'react-router-dom'
import {
  ResponsiveContainer,
  ComposedChart,
  LineChart,
  Line,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ReferenceLine,
  Legend,
} from 'recharts'
import { Radio, AlertTriangle, Thermometer, ShieldCheck, Activity, Bot } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { AgentTriageRunData, buggyApi } from '../services/buggyApi'

const CHART_TOOLTIP = {
  backgroundColor: '#0B1120',
  borderColor: 'rgba(56, 189, 248, 0.45)',
  color: '#F8FAFC',
  borderRadius: '12px',
  fontFamily: 'JetBrains Mono, monospace',
  fontSize: '0.85rem',
}

export const MainDashboardPage: React.FC = () => {
  const { activeBattery } = useAuth()
  const [latest, setLatest] = useState<any>(null)
  const [prediction, setPrediction] = useState<any>(null)
  const [safeCurrent, setSafeCurrent] = useState<any>(null)
  const [alerts, setAlerts] = useState<any>(null)
  const [latestTriage, setLatestTriage] = useState<AgentTriageRunData | null>(null)
  const [triageBusy, setTriageBusy] = useState(false)

  const load = useCallback(async () => {
    if (!activeBattery) return
    const [l, p, sc, al, tr] = await Promise.allSettled([
      buggyApi.getLatestTelemetry(activeBattery.id),
      buggyApi.getLatestPrediction(activeBattery.id),
      buggyApi.getRecommendedCurrent(activeBattery.id),
      buggyApi.listAlerts(activeBattery.id, true),
      buggyApi.listAgentRuns(activeBattery.id),
    ])
    if (l.status === 'fulfilled') setLatest(l.value)
    if (p.status === 'fulfilled') setPrediction(p.value)
    if (sc.status === 'fulfilled') setSafeCurrent(sc.value)
    if (al.status === 'fulfilled') setAlerts(al.value)
    if (tr.status === 'fulfilled') setLatestTriage((tr.value.items || [])[0] || null)
  }, [activeBattery])

  const handleQuickTriage = async () => {
    if (!activeBattery) return
    setTriageBusy(true)
    try {
      const created = await buggyApi.triggerAgentTriage({ battery_profile_id: activeBattery.id, window_minutes: 15 })
      setLatestTriage(created)
    } finally {
      setTriageBusy(false)
    }
  }

  useEffect(() => {
    load()
  }, [load])

  useEffect(() => {
    if (!activeBattery || typeof WebSocket === 'undefined') return
    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const ws = new WebSocket(`${proto}//${window.location.host}/ws/telemetry`)
    ws.onmessage = (evt) => {
      try {
        const msg = JSON.parse(evt.data)
        if (msg.type === 'agent_triage' || msg.type === 'telemetry_update') {
          load()
        }
      } catch {
        // Ignore malformed WS frame
      }
    }
    return () => ws.close()
  }, [activeBattery, load])

  if (!activeBattery) {
    return (
      <div className="card empty-state" style={{ padding: '3rem' }}>
        <p className="empty-state-title">Configure Your Electric Buggy Battery</p>
        <p>Set up your cell specs, electrical limits, and thermal limits to start monitoring and forecasting.</p>
        <Link to="/battery-setup" className="btn btn-primary" style={{ textDecoration: 'none' }}>
          Configure Battery Profile
        </Link>
      </div>
    )
  }

  const tel = latest?.telemetry
  const mqtt = latest?.mqtt_status

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h1 style={{ fontSize: '1.65rem', fontWeight: 800, textTransform: 'uppercase' }}>
            {activeBattery.name} — Engineering Overview
          </h1>
          <p style={{ color: 'var(--muted)', fontSize: '0.9rem' }}>
            {activeBattery.series_count}S{activeBattery.parallel_count}P {activeBattery.chemistry} · {activeBattery.nominal_voltage}V · {activeBattery.total_energy_kwh} kWh
          </p>
        </div>
        <div style={{ display: 'flex', gap: '0.6rem', flexWrap: 'wrap' }}>
          <span className={`badge ${mqtt?.connected ? 'badge-green' : 'badge-yellow'}`}>
            <Radio size={13} /> MQTT: {mqtt?.status || 'disconnected'}
          </span>
          <span className={`badge ${(alerts?.unacknowledged || 0) > 0 ? 'badge-rose' : 'badge-green'}`}>
            {alerts?.unacknowledged || 0} Active Alerts
          </span>
        </div>
      </div>

      {/* Key Metrics */}
      <div className="kpi-grid">
        <MetricCard label="Pack Voltage" value={tel?.voltage != null ? `${tel.voltage.toFixed(1)} V` : '--'} />
        <MetricCard label="Battery Current" value={tel?.current != null ? `${tel.current.toFixed(1)} A` : '--'} />
        <MetricCard label="Max Battery Temp" value={tel?.max_battery_temp != null ? `${tel.max_battery_temp.toFixed(1)} °C` : 'No Sensor'} color={tel?.max_battery_temp >= (activeBattery.thermal_limits?.warning_temp_c ?? 45) ? '#FBBF24' : '#34D399'} />
        <MetricCard label="Predicted (+10m)" value={prediction?.prediction_available ? `${prediction.predicted_10m} °C` : 'Unavailable'} color="#38BDF8" />
        <MetricCard label="Predicted (+20m)" value={prediction?.prediction_available ? `${prediction.predicted_20m} °C` : 'Unavailable'} color="#38BDF8" />
        <MetricCard label="Safe Current Cap" value={safeCurrent?.available ? `${safeCurrent.recommended_max_current_a} A` : 'Unavailable'} color={safeCurrent?.required_reduction_a > 0 ? '#FBBF24' : '#34D399'} />
      </div>

      {/* Advisory Current & Prediction Summary */}
      <div className="dashboard-grid-2">
        <div className="card">
          <div className="card-header">
            <span><Thermometer size={17} style={{ marginRight: '6px', verticalAlign: 'text-bottom' }} />5 / 10 / 15 / 20-Min Thermal Forecast</span>
            <span className="badge badge-blue">{prediction?.confidence || 'unavailable'}</span>
          </div>
          {prediction?.prediction_available ? (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.65rem' }}>
              {[
                ['+5 min', prediction.predicted_5m],
                ['+10 min', prediction.predicted_10m],
                ['+15 min', prediction.predicted_15m],
                ['+20 min', prediction.predicted_20m],
              ].map(([lbl, val]) => (
                <div key={String(lbl)} style={{ padding: '0.8rem', borderRadius: '12px', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)' }}>
                  <div style={{ fontSize: '0.8rem', color: 'var(--muted)' }}>{lbl}</div>
                  <div style={{ fontSize: '1.35rem', fontFamily: 'var(--font-mono)', color: Number(val) >= (activeBattery.thermal_limits?.warning_temp_c ?? 45) ? '#FB7185' : '#34D399' }}>
                    {val}°C
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p style={{ color: 'var(--muted)' }}>{prediction?.reason || 'Connect battery temperature sensors or upload logs to generate predictions.'}</p>
          )}
        </div>

        <div className="card">
          <div className="card-header">
            <span><ShieldCheck size={17} style={{ marginRight: '6px', verticalAlign: 'text-bottom' }} />Dynamic Safe Current Engine</span>
            <span className={`badge ${safeCurrent?.required_reduction_a > 0 ? 'badge-yellow' : 'badge-green'}`}>
              {safeCurrent?.available ? (safeCurrent.required_reduction_a > 0 ? 'DERATE ADVISED' : 'SAFE') : 'UNAVAILABLE'}
            </span>
          </div>
          <p style={{ fontSize: '0.9375rem', color: 'var(--ink)', lineHeight: 1.5 }}>
            {safeCurrent?.reason || 'Awaiting live battery telemetry.'}
          </p>
        </div>
      </div>

      {/* Pit-Crew AI Triage Brief */}
      <div className="card">
        <div className="card-header">
          <span>
            <Bot size={17} style={{ marginRight: '6px', verticalAlign: 'text-bottom', color: 'var(--accent)' }} />
            Autonomous Pit-Crew Thermal Triage Agent
          </span>
          <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
            {latestTriage && (
              <span className={`badge ${latestTriage.status === 'awaiting_approval' ? 'badge-yellow' : latestTriage.status === 'approved' ? 'badge-green' : 'badge-rose'}`}>
                {latestTriage.status.replace('_', ' ').toUpperCase()}
              </span>
            )}
            <button type="button" className="btn btn-secondary" style={{ minHeight: '34px', padding: '0 0.75rem', fontSize: '0.82rem' }} disabled={triageBusy} onClick={handleQuickTriage}>
              {triageBusy ? 'Diagnosing...' : 'Run AI Diagnosis'}
            </button>
          </div>
        </div>
        {latestTriage ? (
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '1rem', flexWrap: 'wrap' }}>
            <p style={{ fontSize: '0.92rem', color: 'var(--ink)', lineHeight: 1.5, margin: 0, flex: 1 }}>
              {latestTriage.diagnosis_summary}
            </p>
            <Link to="/triage" className="btn btn-primary" style={{ textDecoration: 'none', minHeight: '38px' }}>
              Review in Pit-Crew Console
            </Link>
          </div>
        ) : (
          <p style={{ color: 'var(--muted)', margin: 0 }}>
            No triage runs yet. Click <strong>Run AI Diagnosis</strong> to analyze telemetry, alerts, and what-if current caps.
          </p>
        )}
      </div>

      {/* Quick Actions */}
      <div style={{ display: 'flex', gap: '0.85rem', flexWrap: 'wrap' }}>
        <Link to="/live" className="btn btn-primary" style={{ textDecoration: 'none' }}>Open Live Monitoring</Link>
        <Link to="/triage" className="btn btn-secondary" style={{ textDecoration: 'none' }}>Pit-Crew AI Triage</Link>
        <Link to="/upload" className="btn btn-secondary" style={{ textDecoration: 'none' }}>Upload CSV / Excel Log</Link>
        <Link to="/mqtt" className="btn btn-secondary" style={{ textDecoration: 'none' }}>Configure HiveMQ MQTT</Link>
      </div>
    </div>
  )
}

export const LiveMonitoringPage: React.FC = () => {
  const { activeBattery } = useAuth()
  const [windowMin, setWindowMin] = useState<number | undefined>(15)
  const [latestInfo, setLatestInfo] = useState<any>(null)
  const [history, setHistory] = useState<any[]>([])
  const [prediction, setPrediction] = useState<any>(null)
  const [wsConnected, setWsConnected] = useState(false)

  const fetchAll = useCallback(async () => {
    if (!activeBattery) return
    const [lat, hist, pred] = await Promise.allSettled([
      buggyApi.getLatestTelemetry(activeBattery.id),
      buggyApi.getTelemetryHistory(activeBattery.id, windowMin),
      buggyApi.getLatestPrediction(activeBattery.id),
    ])
    if (lat.status === 'fulfilled') setLatestInfo(lat.value)
    if (hist.status === 'fulfilled') setHistory(hist.value.items || [])
    if (pred.status === 'fulfilled') setPrediction(pred.value)
  }, [activeBattery, windowMin])

  useEffect(() => {
    fetchAll()
  }, [fetchAll])

  // WebSocket live push client
  useEffect(() => {
    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const ws = new WebSocket(`${proto}//${window.location.host}/ws/telemetry`)
    ws.onopen = () => setWsConnected(true)
    ws.onclose = () => setWsConnected(false)
    ws.onmessage = (evt) => {
      try {
        const msg = JSON.parse(evt.data)
        if (msg.type === 'telemetry_update') {
          fetchAll()
        }
      } catch {
        // ignore malformed frames
      }
    }
    return () => ws.close()
  }, [fetchAll])

  const tel = latestInfo?.telemetry
  const mqtt = latestInfo?.mqtt_status
  const warnC = activeBattery?.thermal_limits?.warning_temp_c ?? 45
  const critC = activeBattery?.thermal_limits?.critical_temp_c ?? 55

  const chartData = history.map((h) => ({
    time: new Date(h.timestamp).toLocaleTimeString([], { hour12: false, hour: '2-digit', minute: '2-digit', second: '2-digit' }),
    batteryTemp: h.max_battery_temp,
    motorTemp: h.motor_temperature,
    ctrlTemp: h.controller_temperature,
    current: h.current,
    voltage: h.voltage,
    power: h.power,
    soc: h.soc,
  }))

  // Append future predicted trajectory onto temperature chart when available
  const tempChartData: any[] = [...chartData]
  if (prediction?.prediction_available && chartData.length > 0) {
    const unc = prediction.uncertainty || 1.5
    tempChartData.push(
      { time: '+5m', predictedTemp: prediction.predicted_5m, bandRange: [prediction.predicted_5m - unc, prediction.predicted_5m + unc] },
      { time: '+10m', predictedTemp: prediction.predicted_10m, bandRange: [prediction.predicted_10m - unc, prediction.predicted_10m + unc] },
      { time: '+15m', predictedTemp: prediction.predicted_15m, bandRange: [prediction.predicted_15m - unc, prediction.predicted_15m + unc] },
      { time: '+20m', predictedTemp: prediction.predicted_20m, bandRange: [prediction.predicted_20m - unc, prediction.predicted_20m + unc] }
    )
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.35rem' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem' }}>
        <div>
          <h1 style={{ fontSize: '1.5rem', fontWeight: 800, textTransform: 'uppercase' }}>Live Buggy Monitoring</h1>
          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', marginTop: '0.35rem' }}>
            <span className={`badge ${wsConnected ? 'badge-green' : 'badge-yellow'}`}>
              WS: {wsConnected ? 'Live Connected' : 'Reconnecting'}
            </span>
            <span className={`badge ${mqtt?.battery_temp_available ? 'badge-green' : 'badge-rose'}`}>
              Battery Temp Sensors: {mqtt?.connected_temp_sensors?.length ? mqtt.connected_temp_sensors.join(', ') : 'None Connected'}
            </span>
            <span className={`badge ${latestInfo?.is_stale ? 'badge-rose' : 'badge-blue'}`}>
              Freshness: {latestInfo?.freshness_seconds != null ? `${latestInfo.freshness_seconds}s ago` : 'No data'}
            </span>
          </div>
        </div>

        {/* Time Range Selector */}
        <div className="nav-tabs" style={{ padding: '0.3rem' }}>
          {[
            { label: '1m', val: 1 },
            { label: '5m', val: 5 },
            { label: '15m', val: 15 },
            { label: '30m', val: 30 },
            { label: 'Session', val: undefined },
          ].map((w) => (
            <button
              key={w.label}
              type="button"
              className={`tab-btn ${windowMin === w.val ? 'active' : ''}`}
              style={{ padding: '0.45rem 0.9rem', fontSize: '0.85rem' }}
              onClick={() => setWindowMin(w.val)}
            >
              {w.label}
            </button>
          ))}
        </div>
      </div>

      {!mqtt?.battery_temp_available && (
        <div className="alert-banner alert-warning">
          <AlertTriangle size={18} color="#FBBF24" />
          <span>Battery temperature sensors are not currently publishing. Motor/controller temperatures are displayed separately and never substituted for battery predictions.</span>
        </div>
      )}

      {/* 12 Live Status Cards */}
      <div className="kpi-grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))' }}>
        <MetricCard label="Battery Voltage" value={tel?.voltage != null ? `${tel.voltage.toFixed(1)} V` : '--'} />
        <MetricCard label="Battery Current" value={tel?.current != null ? `${tel.current.toFixed(1)} A` : '--'} />
        <MetricCard label="Battery Power" value={tel?.power != null ? `${tel.power.toFixed(2)} kW` : '--'} />
        <MetricCard label="Battery SOC" value={tel?.soc != null ? `${tel.soc.toFixed(1)} %` : '--'} color="#34D399" />
        <MetricCard label="Battery Temp" value={tel?.avg_battery_temp != null ? `${tel.avg_battery_temp.toFixed(1)} °C` : '--'} />
        <MetricCard label="Max Batt Temp" value={tel?.max_battery_temp != null ? `${tel.max_battery_temp.toFixed(1)} °C` : '--'} color="#38BDF8" />
        <MetricCard label="Pred (+10 min)" value={prediction?.prediction_available ? `${prediction.predicted_10m} °C` : '--'} color="#38BDF8" />
        <MetricCard label="Pred (+20 min)" value={prediction?.prediction_available ? `${prediction.predicted_20m} °C` : '--'} color="#38BDF8" />
        <MetricCard label="Motor Temp" value={tel?.motor_temperature != null ? `${tel.motor_temperature.toFixed(1)} °C` : '--'} />
        <MetricCard label="Controller Temp" value={tel?.controller_temperature != null ? `${tel.controller_temperature.toFixed(1)} °C` : '--'} />
        <MetricCard label="Vehicle Speed" value={tel?.speed != null ? `${tel.speed.toFixed(1)} km/h` : '--'} />
        <MetricCard label="Motor RPM" value={tel?.rpm != null ? `${Math.round(tel.rpm)} rpm` : '--'} />
      </div>

      {/* Battery Temperature + Forecast + Thresholds + Uncertainty Band */}
      <div className="card">
        <div className="card-header">
          <span><Activity size={17} style={{ marginRight: '6px', verticalAlign: 'text-bottom' }} />Battery Temperature History &amp; Forecast Trajectory</span>
        </div>
        <div style={{ width: '100%', height: '300px' }}>
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={tempChartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(56, 189, 248, 0.16)" />
              <XAxis dataKey="time" stroke="#94A3B8" tick={{ fontSize: 11, fill: '#94A3B8' }} />
              <YAxis stroke="#38BDF8" tick={{ fontSize: 11, fill: '#38BDF8' }} unit="°C" />
              <Tooltip contentStyle={CHART_TOOLTIP} />
              <Legend />
              <ReferenceLine y={warnC} stroke="#FBBF24" strokeDasharray="4 4" label={{ value: `Warn ${warnC}°C`, fill: '#FBBF24', fontSize: 11 }} />
              <ReferenceLine y={critC} stroke="#FB7185" strokeDasharray="4 4" label={{ value: `Crit ${critC}°C`, fill: '#FB7185', fontSize: 11 }} />
              <Area type="monotone" dataKey="bandRange" name="Uncertainty Band" stroke="none" fill="rgba(56, 189, 248, 0.2)" />
              <Line type="monotone" dataKey="batteryTemp" name="Actual Battery Temp (°C)" stroke="#34D399" strokeWidth={2.5} dot={false} />
              <Line type="monotone" dataKey="predictedTemp" name="Predicted Battery Temp (°C)" stroke="#38BDF8" strokeDasharray="5 5" strokeWidth={2.5} dot />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Electrical & Drivetrain Charts */}
      <div className="dashboard-grid-2">
        <div className="card">
          <div className="card-header"><span>Voltage, Current &amp; Power</span></div>
          <div style={{ width: '100%', height: '260px' }}>
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(56, 189, 248, 0.16)" />
                <XAxis dataKey="time" stroke="#94A3B8" tick={{ fontSize: 11 }} />
                <YAxis yAxisId="left" stroke="#38BDF8" />
                <YAxis yAxisId="right" orientation="right" stroke="#FBBF24" />
                <Tooltip contentStyle={CHART_TOOLTIP} />
                <Legend />
                <Line yAxisId="left" type="monotone" dataKey="voltage" name="Voltage (V)" stroke="#38BDF8" dot={false} />
                <Line yAxisId="right" type="monotone" dataKey="current" name="Current (A)" stroke="#FBBF24" dot={false} />
                <Line yAxisId="right" type="monotone" dataKey="power" name="Power (kW)" stroke="#A78BFA" dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card">
          <div className="card-header"><span>SOC, Motor &amp; Controller Temperatures</span></div>
          <div style={{ width: '100%', height: '260px' }}>
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(56, 189, 248, 0.16)" />
                <XAxis dataKey="time" stroke="#94A3B8" tick={{ fontSize: 11 }} />
                <YAxis stroke="#94A3B8" />
                <Tooltip contentStyle={CHART_TOOLTIP} />
                <Legend />
                <Line type="monotone" dataKey="soc" name="SOC (%)" stroke="#34D399" dot={false} />
                <Line type="monotone" dataKey="motorTemp" name="Motor Temp (°C)" stroke="#FB7185" dot={false} />
                <Line type="monotone" dataKey="ctrlTemp" name="Controller Temp (°C)" stroke="#FBBF24" dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  )
}

const MetricCard: React.FC<{ label: string; value: string; color?: string }> = ({
  label,
  value,
  color = 'var(--ink)',
}) => (
  <div className="card" style={{ padding: '1rem 1.15rem' }}>
    <div style={{ fontSize: '0.75rem', fontWeight: 700, textTransform: 'uppercase', color: 'var(--muted)' }}>{label}</div>
    <div style={{ fontSize: '1.5rem', fontWeight: 500, fontFamily: 'var(--font-mono)', color, marginTop: '0.35rem' }}>
      {value}
    </div>
  </div>
)
