import React, { useEffect, useState } from 'react'
import { Wifi, Cpu, Settings as SettingsIcon, CheckCircle2, AlertTriangle, Play } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { buggyApi } from '../services/buggyApi'

export const MqttConfigPage: React.FC = () => {
  const { activeBattery } = useAuth()
  const [host, setHost] = useState('')
  const [port, setPort] = useState('8883')
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [hasPassword, setHasPassword] = useState(false)
  const [baseTopic, setBaseTopic] = useState('bajacar/motor/')
  const [clientId, setClientId] = useState('buggy-thermal-backend')
  const [useTls, setUseTls] = useState(true)
  const [tempTopic, setTempTopic] = useState('bajacar/motor/battery_temp')
  const [tempTopic1, setTempTopic1] = useState('bajacar/motor/battery_temp_1')
  const [tempTopic2, setTempTopic2] = useState('bajacar/motor/battery_temp_2')
  const [tempTopic3, setTempTopic3] = useState('bajacar/motor/battery_temp_3')

  const [status, setStatus] = useState<any>(null)
  const [feedback, setFeedback] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const refreshStatus = async () => {
    try {
      const st = await buggyApi.getMqttStatus()
      setStatus(st)
    } catch {
      // ignore
    }
  }

  useEffect(() => {
    buggyApi.getMqttConfig().then((cfg) => {
      setHost(cfg.broker_host || '')
      setPort(String(cfg.broker_port || 8883))
      setUsername(cfg.username || '')
      setHasPassword(Boolean(cfg.has_password))
      setBaseTopic(cfg.base_topic || 'bajacar/motor/')
      setClientId(cfg.client_id || 'buggy-thermal-backend')
      setUseTls(Boolean(cfg.use_tls))
      if (cfg.topic_mappings) {
        setTempTopic(cfg.topic_mappings.battery_temp || 'bajacar/motor/battery_temp')
        setTempTopic1(cfg.topic_mappings.battery_temp_1 || 'bajacar/motor/battery_temp_1')
        setTempTopic2(cfg.topic_mappings.battery_temp_2 || 'bajacar/motor/battery_temp_2')
        setTempTopic3(cfg.topic_mappings.battery_temp_3 || 'bajacar/motor/battery_temp_3')
      }
    }).catch(() => {})
    refreshStatus()
  }, [])

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setFeedback(null)
    try {
      const res = await buggyApi.saveMqttConfig({
        broker_host: host,
        broker_port: Number(port),
        username,
        password: password || undefined,
        base_topic: baseTopic,
        client_id: clientId,
        use_tls: useTls,
        battery_profile_id: activeBattery?.id,
        topic_mappings: {
          battery_temp: tempTopic,
          battery_temp_1: tempTopic1,
          battery_temp_2: tempTopic2,
          battery_temp_3: tempTopic3,
        },
      })
      setHasPassword(Boolean(res.has_password))
      setPassword('')
      setFeedback('HiveMQ configuration encrypted and saved on backend.')
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to save MQTT configuration.')
    }
  }

  const handleTestProbe = async () => {
    setError(null)
    setFeedback(null)
    const res = await buggyApi.testMqtt({ simulate_messages: false })
    if (res.ok) setFeedback(res.detail)
    else setError(res.detail)
  }

  const handleSimulateStream = async () => {
    setError(null)
    setFeedback(null)
    const res = await buggyApi.testMqtt({
      simulate_messages: true,
      battery_profile_id: activeBattery?.id,
      include_battery_temp: true,
      voltage: 51.4,
      current: 68.0,
      battery_temp: 39.2,
      motor_temp: 52.0,
      ctrl_temp: 44.0,
      soc: 74.0,
      speed: 36.0,
      rpm: 2450.0,
    })
    setStatus(res.mqtt_status)
    setFeedback(res.detail)
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem' }}>
        <div>
          <h1 style={{ fontSize: '1.5rem', fontWeight: 800, textTransform: 'uppercase' }}>MQTT &amp; HiveMQ Cloud Configuration</h1>
          <p style={{ color: 'var(--muted)', fontSize: '0.9rem' }}>
            Credentials are encrypted server-side and never exposed to frontend storage. Subscribes to <code style={{ color: 'var(--accent)' }}>{baseTopic}#</code>.
          </p>
        </div>
        <span className={`badge ${status?.connected ? 'badge-green' : 'badge-yellow'}`}>
          <Wifi size={14} /> {status?.status || 'disconnected'}
        </span>
      </div>

      <form onSubmit={handleSave} className="card" style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '0.85rem' }}>
          <div><label style={{ fontSize: '0.8rem', color: 'var(--muted)' }}>HiveMQ Host</label><input className="select-input" style={{ width: '100%' }} value={host} onChange={(e) => setHost(e.target.value)} placeholder="xxxxx.s1.eu.hivemq.cloud" required /></div>
          <div><label style={{ fontSize: '0.8rem', color: 'var(--muted)' }}>Port (TLS 8883)</label><input type="number" className="select-input" style={{ width: '100%' }} value={port} onChange={(e) => setPort(e.target.value)} required /></div>
          <div><label style={{ fontSize: '0.8rem', color: 'var(--muted)' }}>Username</label><input className="select-input" style={{ width: '100%' }} value={username} onChange={(e) => setUsername(e.target.value)} /></div>
          <div><label style={{ fontSize: '0.8rem', color: 'var(--muted)' }}>Password {hasPassword ? '(Stored securely)' : ''}</label><input type="password" className="select-input" style={{ width: '100%' }} value={password} onChange={(e) => setPassword(e.target.value)} placeholder={hasPassword ? 'Leave blank to keep saved' : 'Enter HiveMQ password'} /></div>
          <div><label style={{ fontSize: '0.8rem', color: 'var(--muted)' }}>Base Topic</label><input className="select-input" style={{ width: '100%', fontFamily: 'var(--font-mono)' }} value={baseTopic} onChange={(e) => setBaseTopic(e.target.value)} required /></div>
          <div><label style={{ fontSize: '0.8rem', color: 'var(--muted)' }}>Client ID</label><input className="select-input" style={{ width: '100%', fontFamily: 'var(--font-mono)' }} value={clientId} onChange={(e) => setClientId(e.target.value)} required /></div>
        </div>

        <label style={{ display: 'inline-flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.9rem' }}>
          <input type="checkbox" checked={useTls} onChange={(e) => setUseTls(e.target.checked)} />
          <span>Require TLS 1.2+ Connection</span>
        </label>

        <h3 style={{ fontSize: '0.9rem', fontWeight: 800, color: 'var(--accent)', marginTop: '0.5rem' }}>
          Configurable Battery Temperature Topic Mappings
        </h3>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '0.85rem' }}>
          <input className="select-input" style={{ fontFamily: 'var(--font-mono)' }} value={tempTopic} onChange={(e) => setTempTopic(e.target.value)} />
          <input className="select-input" style={{ fontFamily: 'var(--font-mono)' }} value={tempTopic1} onChange={(e) => setTempTopic1(e.target.value)} />
          <input className="select-input" style={{ fontFamily: 'var(--font-mono)' }} value={tempTopic2} onChange={(e) => setTempTopic2(e.target.value)} />
          <input className="select-input" style={{ fontFamily: 'var(--font-mono)' }} value={tempTopic3} onChange={(e) => setTempTopic3(e.target.value)} />
        </div>

        {feedback && <div className="alert-banner alert-success"><CheckCircle2 size={18} color="#34D399" /><span>{feedback}</span></div>}
        {error && <div className="alert-banner alert-danger"><AlertTriangle size={18} color="#FB7185" /><span>{error}</span></div>}

        <div style={{ display: 'flex', gap: '0.65rem', flexWrap: 'wrap' }}>
          <button type="submit" className="btn btn-primary">Save Configuration</button>
          <button type="button" className="btn btn-secondary" onClick={handleTestProbe}>Test Connection</button>
          <button type="button" className="btn btn-secondary" onClick={() => buggyApi.connectMqtt(activeBattery?.id).then(setStatus)}>Connect</button>
          <button type="button" className="btn btn-outline" onClick={() => buggyApi.disconnectMqtt().then(setStatus)}>Disconnect</button>
          <button type="button" className="btn btn-secondary" onClick={handleSimulateStream}>
            <Play size={15} /> Inject Simulated bajacar/motor/# Frame
          </button>
        </div>
      </form>
    </div>
  )
}

export const ModelPerformancePage: React.FC = () => {
  const { activeBattery } = useAuth()
  const [evalInfo, setEvalInfo] = useState<any>(null)
  const [training, setTraining] = useState(false)
  const [err, setErr] = useState<string | null>(null)

  const load = () => buggyApi.getModelEvaluation().then(setEvalInfo).catch(() => {})
  useEffect(() => {
    load()
  }, [])

  const handleTrain = async () => {
    setTraining(true)
    setErr(null)
    try {
      await buggyApi.trainModel(activeBattery?.id)
      await load()
    } catch (e: any) {
      setErr(e?.response?.data?.detail || 'Training requires at least 40 valid telemetry samples with battery temperature.')
    } finally {
      setTraining(false)
    }
  }

  const horizons = evalInfo?.metrics?.horizons ? Object.values(evalInfo.metrics.horizons) : []

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem' }}>
        <div>
          <h1 style={{ fontSize: '1.5rem', fontWeight: 800, textTransform: 'uppercase' }}>XGBoost Model Performance &amp; Retraining</h1>
          <p style={{ color: 'var(--muted)', fontSize: '0.9rem' }}>Chronological train/validation/test evaluation across 5, 10, 15, and 20-minute horizons.</p>
        </div>
        <button type="button" className="btn btn-primary" onClick={handleTrain} disabled={training}>
          <Cpu size={16} /> <span>{training ? 'Training XGBoost...' : 'Train / Retrain XGBoost Model'}</span>
        </button>
      </div>

      {err && <div className="alert-banner alert-danger"><AlertTriangle size={18} color="#FB7185" /><span>{err}</span></div>}

      {!evalInfo?.is_trained ? (
        <div className="card empty-state">
          <p className="empty-state-title">XGBoost Model Not Trained Yet</p>
          <p>{evalInfo?.message || 'Upload historical battery logs (40+ rows with battery temperature) and click Train.'}</p>
        </div>
      ) : (
        <div className="table-container">
          <table className="data-table">
            <thead>
              <tr>
                <th>Horizon</th>
                <th>MAE (°C)</th>
                <th>RMSE (°C)</th>
                <th>R² Score</th>
                <th>Persistence MAE</th>
                <th>Improvement</th>
              </tr>
            </thead>
            <tbody>
              {horizons.map((h: any) => (
                <tr key={h.horizon_minutes}>
                  <td>+{h.horizon_minutes} min</td>
                  <td>{h.mae}</td>
                  <td>{h.rmse}</td>
                  <td>{h.r2}</td>
                  <td>{h.persistence_mae}</td>
                  <td style={{ color: h.improvement_over_persistence_pct >= 0 ? '#34D399' : '#FBBF24' }}>
                    {h.improvement_over_persistence_pct}%
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

export const SettingsPage: React.FC = () => {
  const { user, activeBattery, refreshBatteries } = useAuth()
  const [rInt, setRInt] = useState('0.045')
  const [cTh, setCTh] = useState('18000')
  const [hCool, setHCool] = useState('18')
  const [source, setSource] = useState('Bench pulse test')
  const [savedMsg, setSavedMsg] = useState<string | null>(null)

  useEffect(() => {
    if (!activeBattery?.thermal_model_params) return
    const p = activeBattery.thermal_model_params
    if (p.internal_resistance_ohm) setRInt(String(p.internal_resistance_ohm))
    if (p.thermal_mass_j_per_k) setCTh(String(p.thermal_mass_j_per_k))
    if (p.cooling_coeff_w_per_k != null) setHCool(String(p.cooling_coeff_w_per_k))
    if (p.calibration_source) setSource(p.calibration_source)
  }, [activeBattery])

  const saveCalibration = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!activeBattery) return
    await buggyApi.updateBattery(activeBattery.id, {
      thermal_model_params: {
        internal_resistance_ohm: Number(rInt),
        thermal_mass_j_per_k: Number(cTh),
        cooling_coeff_w_per_k: Number(hCool),
        calibrated: true,
        calibration_source: source,
      },
    })
    await refreshBatteries()
    setSavedMsg('Calibrated thermal parameters saved for active battery pack.')
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      <h1 style={{ fontSize: '1.5rem', fontWeight: 800, textTransform: 'uppercase' }}>
        <SettingsIcon size={20} style={{ marginRight: '8px', verticalAlign: 'text-bottom' }} />Settings &amp; Thermal Calibration
      </h1>

      <div className="card">
        <div className="card-header"><span>Account Profile</span></div>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.9375rem' }}>
          {user?.full_name} · {user?.email}
        </p>
      </div>

      {activeBattery && (
        <form onSubmit={saveCalibration} className="card" style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          <div className="card-header"><span>Physics Thermal Model Calibration ({activeBattery.name})</span></div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '0.85rem' }}>
            <div><label style={{ fontSize: '0.8rem', color: 'var(--muted)' }}>Internal Resistance (Ω)</label><input type="number" step="any" className="select-input" style={{ width: '100%' }} value={rInt} onChange={(e) => setRInt(e.target.value)} required /></div>
            <div><label style={{ fontSize: '0.8rem', color: 'var(--muted)' }}>Thermal Mass (J/K)</label><input type="number" step="any" className="select-input" style={{ width: '100%' }} value={cTh} onChange={(e) => setCTh(e.target.value)} required /></div>
            <div><label style={{ fontSize: '0.8rem', color: 'var(--muted)' }}>Cooling Coeff (W/K)</label><input type="number" step="any" className="select-input" style={{ width: '100%' }} value={hCool} onChange={(e) => setHCool(e.target.value)} required /></div>
            <div><label style={{ fontSize: '0.8rem', color: 'var(--muted)' }}>Calibration Source</label><input className="select-input" style={{ width: '100%' }} value={source} onChange={(e) => setSource(e.target.value)} required /></div>
          </div>
          {savedMsg && <div className="alert-banner alert-success"><CheckCircle2 size={18} color="#34D399" /><span>{savedMsg}</span></div>}
          <div><button type="submit" className="btn btn-primary">Save Calibrated Thermal Params</button></div>
        </form>
      )}
    </div>
  )
}
