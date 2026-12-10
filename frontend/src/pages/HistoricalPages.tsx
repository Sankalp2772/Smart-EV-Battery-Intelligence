import React, { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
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
import { UploadCloud, Download, FileSpreadsheet, AlertTriangle } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { buggyApi } from '../services/buggyApi'

const CANONICAL_FIELDS = [
  'timestamp',
  'voltage',
  'current',
  'power',
  'battery_temp',
  'battery_temp_1',
  'battery_temp_2',
  'battery_temp_3',
  'soc',
  'ambient_temperature',
  'motor_temperature',
  'controller_temperature',
  'speed',
  'rpm',
]

export const UploadDataPage: React.FC = () => {
  const { activeBattery } = useAuth()
  const navigate = useNavigate()
  const [file, setFile] = useState<File | null>(null)
  const [preview, setPreview] = useState<any>(null)
  const [mapping, setMapping] = useState<Record<string, string>>({})
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const handleFileSelect = async (selected: File | null) => {
    setFile(selected)
    setError(null)
    setPreview(null)
    if (!selected) return
    try {
      const prev = await buggyApi.previewColumns(selected)
      setPreview(prev)
      setMapping(prev.detected_mapping || {})
    } catch (err: any) {
      const status = err?.response?.status
      const detail = err?.response?.data?.detail
      setError(
        detail
          ? `Column inspection failed (${status}): ${detail}`
          : `Failed to inspect file columns${status ? ` (HTTP ${status})` : ''}. Ensure backend is running via .venv.`
      )
    }
  }

  const handleUploadAnalyze = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!file) return
    setBusy(true)
    setError(null)
    try {
      const res = await buggyApi.uploadSession(file, activeBattery?.id, mapping)
      navigate(`/sessions/${res.session_id}`)
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Historical upload analysis failed.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      <div>
        <h1 style={{ fontSize: '1.5rem', fontWeight: 800, textTransform: 'uppercase' }}>Upload Historical Battery Log</h1>
        <p style={{ color: 'var(--muted)', fontSize: '0.9rem' }}>
          Supports CSV, XLS, and XLSX files with automatic column detection and manual column mapping.
        </p>
      </div>

      <form onSubmit={handleUploadAnalyze} className="card" style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
        <div>
          <label htmlFor="hist-upload-input" style={{ display: 'block', fontSize: '0.875rem', fontWeight: 700, color: 'var(--muted)', marginBottom: '0.4rem' }}>
            Select Battery Log (.csv, .xls, .xlsx)
          </label>
          <input
            id="hist-upload-input"
            type="file"
            accept=".csv,.xls,.xlsx"
            className="select-input"
            style={{ width: '100%' }}
            onChange={(e) => handleFileSelect(e.target.files?.[0] || null)}
          />
        </div>

        {preview && (
          <div>
            <h3 style={{ fontSize: '0.95rem', fontWeight: 800, color: 'var(--accent)', marginBottom: '0.75rem' }}>
              Detected Column Mapping ({preview.row_count} rows)
            </h3>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '0.75rem' }}>
              {CANONICAL_FIELDS.map((field) => (
                <div key={field} style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
                  <label style={{ fontSize: '0.8rem', fontFamily: 'var(--font-mono)', color: 'var(--muted)' }}>{field}</label>
                  <select
                    className="select-input"
                    value={mapping[field] || ''}
                    onChange={(e) => {
                      const next = { ...mapping }
                      if (e.target.value) next[field] = e.target.value
                      else delete next[field]
                      setMapping(next)
                    }}
                  >
                    <option value="">-- Not Mapped --</option>
                    {preview.columns.map((col: string) => (
                      <option key={col} value={col}>{col}</option>
                    ))}
                  </select>
                </div>
              ))}
            </div>
          </div>
        )}

        {error && (
          <div className="alert-banner alert-danger">
            <AlertTriangle size={18} color="#FB7185" />
            <span>{error}</span>
          </div>
        )}

        <div>
          <button type="submit" className="btn btn-primary" disabled={!file || busy}>
            <UploadCloud size={17} />
            <span>{busy ? 'Analyzing Session...' : 'Upload & Run Thermal Analysis'}</span>
          </button>
        </div>
      </form>
    </div>
  )
}

export const HistoricalAnalysisPage: React.FC = () => {
  const [sessions, setSessions] = useState<any[]>([])

  useEffect(() => {
    buggyApi.listSessions().then(setSessions).catch(() => {})
  }, [])

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem' }}>
        <div>
          <h1 style={{ fontSize: '1.5rem', fontWeight: 800, textTransform: 'uppercase' }}>Historical Data Analysis</h1>
          <p style={{ color: 'var(--muted)', fontSize: '0.9rem' }}>Uploaded test runs, driving aggressiveness scores, and thermal performance reports.</p>
        </div>
        <Link to="/upload" className="btn btn-primary" style={{ textDecoration: 'none' }}>
          <FileSpreadsheet size={16} /> Upload New Session
        </Link>
      </div>

      <div className="table-container">
        <table className="data-table">
          <thead>
            <tr>
              <th>Filename</th>
              <th>Type</th>
              <th>Rows</th>
              <th>Max Temp (°C)</th>
              <th>Aggressiveness</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {sessions.length === 0 ? (
              <tr>
                <td colSpan={6} style={{ textAlign: 'center', padding: '2.5rem', color: 'var(--muted)' }}>
                  No historical sessions uploaded yet.
                </td>
              </tr>
            ) : (
              sessions.map((s) => (
                <tr key={s.id}>
                  <td>{s.filename}</td>
                  <td><span className="badge badge-blue">{s.file_type.toUpperCase()}</span></td>
                  <td>{s.row_count}</td>
                  <td>{s.max_temp_c != null ? `${s.max_temp_c}°C` : 'Missing'}</td>
                  <td>{s.aggressiveness_score != null ? `${s.aggressiveness_score} / 100` : '--'}</td>
                  <td>
                    <Link to={`/sessions/${s.id}`} className="btn btn-secondary" style={{ minHeight: '36px', padding: '0.3rem 0.8rem', fontSize: '0.8rem', textDecoration: 'none' }}>
                      View Details
                    </Link>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}

export const SessionDetailsPage: React.FC = () => {
  const { id } = useParams<{ id: string }>()
  const [detail, setDetail] = useState<any>(null)

  useEffect(() => {
    if (!id) return
    buggyApi.getSessionDetail(id).then(setDetail).catch(() => {})
  }, [id])

  const handleDownload = async () => {
    if (!id) return
    const md = await buggyApi.downloadSessionReport(id)
    const blob = new Blob([md], { type: 'text/markdown' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `buggy_report_${id.slice(0, 8)}.md`
    a.click()
    URL.revokeObjectURL(url)
  }

  if (!detail) {
    return <div className="card empty-state"><p className="empty-state-title">Loading Session Analysis...</p></div>
  }

  const { session, analysis, telemetry } = detail
  const elec = analysis.metrics?.electrical || {}
  const therm = analysis.thermal_analysis || {}
  const agg = analysis.aggressiveness_details || {}

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem' }}>
        <div>
          <h1 style={{ fontSize: '1.5rem', fontWeight: 800, textTransform: 'uppercase' }}>{session.filename}</h1>
          <p style={{ color: 'var(--muted)', fontFamily: 'var(--font-mono)', fontSize: '0.875rem' }}>
            {session.row_count} rows · Duration: {analysis.metrics?.session_duration_seconds}s
          </p>
        </div>
        <button type="button" className="btn btn-primary" onClick={handleDownload}>
          <Download size={16} /> Download Report (.md)
        </button>
      </div>

      <div className="kpi-grid">
        <div className="card"><div className="card-header">Recorded Max Temp</div><div className="card-value">{therm.measured_max_temp_c ?? '--'} <span className="card-unit">°C</span></div><div className="card-footer">Status: {therm.temperature_data_status}</div></div>
        <div className="card"><div className="card-header">Total Energy (Calc)</div><div className="card-value">{elec.calculated_total_energy_kwh ?? 0} <span className="card-unit">kWh</span></div><div className="card-footer">Discharge: {elec.calculated_discharge_ah} Ah</div></div>
        <div className="card"><div className="card-header">Peak Current</div><div className="card-value">{elec.measured_peak_current_a ?? '--'} <span className="card-unit">A</span></div><div className="card-footer">Avg: {elec.measured_avg_current_a ?? '--'} A</div></div>
        <div className="card"><div className="card-header">Driving Aggressiveness</div><div className="card-value">{analysis.aggressiveness_score} <span className="card-unit">/100</span></div><div className="card-footer">{agg.classification}</div></div>
      </div>

      <div className="card">
        <div className="card-header"><span>Session Temperature &amp; Current Profile</span></div>
        <div style={{ width: '100%', height: '300px' }}>
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={telemetry}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(56, 189, 248, 0.16)" />
              <XAxis dataKey="timestamp" tickFormatter={(t) => new Date(t).toLocaleTimeString([], { hour12: false })} stroke="#94A3B8" />
              <YAxis yAxisId="left" stroke="#34D399" unit="°C" />
              <YAxis yAxisId="right" orientation="right" stroke="#FBBF24" unit="A" />
              <Tooltip contentStyle={{ backgroundColor: '#0B1120', borderColor: '#38BDF8' }} />
              <Legend />
              <Line yAxisId="left" type="monotone" dataKey="max_battery_temp" name="Battery Temp (°C)" stroke="#34D399" dot={false} />
              <Line yAxisId="right" type="monotone" dataKey="current" name="Current (A)" stroke="#FBBF24" dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  )
}
