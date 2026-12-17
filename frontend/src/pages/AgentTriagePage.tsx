import React, { useCallback, useEffect, useState } from 'react'
import {
  Bot,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Cpu,
  Play,
  RefreshCw,
  ShieldAlert,
  XCircle,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { AgentTriageRunData, buggyApi } from '../services/buggyApi'

const ROOT_CAUSE_LABELS: Record<string, string> = {
  electrical_heating: 'I²R Electrical Heating',
  cooling_bottleneck: 'Cooling / Airflow Bottleneck',
  sensor_fault: 'Thermistor / Sensor Fault',
  telemetry_gap: 'Telemetry / Uplink Gap',
  nominal: 'Nominal Operation',
}

const statusBadgeClass = (status: string) => {
  if (status === 'approved') return 'badge-green'
  if (status === 'rejected') return 'badge-rose'
  return 'badge-yellow'
}

const severityBadgeClass = (severity: string) => {
  if (severity === 'critical') return 'badge-rose'
  if (severity === 'warning') return 'badge-yellow'
  return 'badge-blue'
}

export const AgentTriagePage: React.FC = () => {
  const { activeBattery } = useAuth()
  const [runs, setRuns] = useState<AgentTriageRunData[]>([])
  const [pendingCount, setPendingCount] = useState(0)
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [reviewNote, setReviewNote] = useState('')
  const [showTrace, setShowTrace] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const loadRuns = useCallback(async () => {
    if (!activeBattery) return
    try {
      const res = await buggyApi.listAgentRuns(activeBattery.id)
      setRuns(res.items || [])
      setPendingCount(res.pending_approvals || 0)
      if (!selectedId && res.items && res.items.length > 0) {
        setSelectedId(res.items[0].id)
      }
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to load agent triage history.')
    }
  }, [activeBattery, selectedId])

  useEffect(() => {
    loadRuns()
  }, [loadRuns])

  useEffect(() => {
    if (typeof WebSocket === 'undefined') return
    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const ws = new WebSocket(`${proto}//${window.location.host}/ws/telemetry`)
    ws.onmessage = (evt) => {
      try {
        const msg = JSON.parse(evt.data)
        if (msg.type === 'agent_triage') {
          loadRuns()
        }
      } catch {
        // Ignore malformed WS message
      }
    }
    return () => ws.close()
  }, [loadRuns])

  const handleRunDiagnosis = async () => {
    if (!activeBattery) return
    setBusy(true)
    setError(null)
    try {
      const created = await buggyApi.triggerAgentTriage({ battery_profile_id: activeBattery.id, window_minutes: 15 })
      setSelectedId(created.id)
      setReviewNote('')
      await loadRuns()
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to run Pit-Crew Thermal Triage Agent.')
    } finally {
      setBusy(false)
    }
  }

  const handleApprove = async (runId: string) => {
    setBusy(true)
    setError(null)
    try {
      await buggyApi.approveAgentRun(runId, reviewNote.trim() || undefined, true)
      setReviewNote('')
      await loadRuns()
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to approve triage run.')
    } finally {
      setBusy(false)
    }
  }

  const handleReject = async (runId: string) => {
    setBusy(true)
    setError(null)
    try {
      await buggyApi.rejectAgentRun(runId, reviewNote.trim() || undefined)
      setReviewNote('')
      await loadRuns()
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to reject triage run.')
    } finally {
      setBusy(false)
    }
  }

  const handleFeedbackRerun = async (runId: string) => {
    const feedbackText = reviewNote.trim() || 'Use stricter 20m thermal safety margin'
    setBusy(true)
    setError(null)
    try {
      const nextRun = await buggyApi.rerunAgentWithFeedback(runId, feedbackText, 15)
      setSelectedId(nextRun.id)
      setReviewNote('')
      await loadRuns()
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to rerun triage with feedback.')
    } finally {
      setBusy(false)
    }
  }

  const activeRun = runs.find((r) => r.id === selectedId) || runs[0] || null

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      {/* Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h1 style={{ fontSize: '1.5rem', fontWeight: 800, textTransform: 'uppercase' }}>
            <Bot size={22} style={{ marginRight: '8px', verticalAlign: 'text-bottom', color: 'var(--accent)' }} />
            Autonomous Pit-Crew Thermal Triage Agent
          </h1>
          <p style={{ color: 'var(--muted)', fontSize: '0.9rem' }}>
            LangGraph tool-calling agent correlating alerts, diagnosing root thermal causes, simulating current caps, and enforcing Human-in-the-Loop approval.
          </p>
        </div>

        <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center', flexWrap: 'wrap' }}>
          <span className={`badge ${pendingCount > 0 ? 'badge-yellow' : 'badge-green'}`}>
            {pendingCount} Pending HITL Approval{pendingCount === 1 ? '' : 's'}
          </span>
          <button
            type="button"
            className="btn btn-primary"
            disabled={!activeBattery || busy}
            onClick={handleRunDiagnosis}
          >
            <Play size={16} />
            <span>{busy ? 'Running Agent...' : 'Diagnose Active Run'}</span>
          </button>
        </div>
      </div>

      {error && (
        <div className="alert-banner alert-danger" role="alert">
          <ShieldAlert size={18} color="#FB7185" />
          <span>{error}</span>
        </div>
      )}

      {!activeRun ? (
        <div className="card empty-state" style={{ padding: '2.5rem' }}>
          <Bot size={40} color="#38BDF8" />
          <p className="empty-state-title">No Pit-Crew Triage Runs Yet</p>
          <p style={{ color: 'var(--muted)' }}>
            Click <strong>Diagnose Active Run</strong> above or trigger a live MQTT warning to inspect the agent&apos;s root-cause analysis and what-if current simulation.
          </p>
        </div>
      ) : (
        <>
          {/* Active Pit Decision Card */}
          <div className="card" style={{ borderLeft: `4px solid ${activeRun.severity === 'critical' ? '#FB7185' : activeRun.severity === 'warning' ? '#FBBF24' : '#38BDF8'}` }}>
            <div className="card-header" style={{ flexWrap: 'wrap', gap: '0.6rem' }}>
              <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', flexWrap: 'wrap' }}>
                <span className={`badge ${severityBadgeClass(activeRun.severity)}`}>{activeRun.severity.toUpperCase()}</span>
                <span className="badge badge-blue">{ROOT_CAUSE_LABELS[activeRun.root_cause] || activeRun.root_cause}</span>
                <span className={`badge ${statusBadgeClass(activeRun.status)}`}>{activeRun.status.replace('_', ' ').toUpperCase()}</span>
                <span className="badge badge-blue">
                  <Cpu size={12} /> {activeRun.llm_mode}
                </span>
              </div>
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.82rem', color: 'var(--muted)' }}>
                Trigger: {activeRun.trigger_source} · {new Date(activeRun.created_at).toLocaleString()}
              </span>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
              <p style={{ fontSize: '1rem', lineHeight: 1.55, color: 'var(--ink)' }}>
                {activeRun.diagnosis_summary}
              </p>

              {activeRun.proposed_action_json?.headline && (
                <div style={{ padding: '0.9rem 1rem', borderRadius: '12px', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '0.35rem' }}>
                    <span style={{ fontSize: '0.78rem', textTransform: 'uppercase', color: 'var(--accent)', fontWeight: 700 }}>
                      Proposed Advisory Action (Zero Auto-Control)
                    </span>
                    <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
                      {(activeRun.proposed_action_json.refinement_iterations || 1) > 1 && (
                        <span className="badge badge-yellow">
                          Self-Critique Loop: {activeRun.proposed_action_json.refinement_iterations} Passes
                        </span>
                      )}
                      {activeRun.proposed_action_json.model_drift_audit?.status && (
                        <span className={`badge ${activeRun.proposed_action_json.model_drift_audit.drift_detected ? 'badge-rose' : 'badge-green'}`}>
                          Forecast Drift: {activeRun.proposed_action_json.model_drift_audit.drift_detected
                            ? `MAE ${activeRun.proposed_action_json.model_drift_audit.mae_10m_c}°C`
                            : activeRun.proposed_action_json.model_drift_audit.status.replace(/_/g, ' ')}
                        </span>
                      )}
                      {(activeRun.proposed_action_json.feedback_memory_count || 0) > 0 && (
                        <span className="badge badge-blue">
                          Memory: {activeRun.proposed_action_json.feedback_memory_count} Prior Review(s)
                        </span>
                      )}
                    </div>
                  </div>
                  <div style={{ fontSize: '0.95rem', fontWeight: 600, color: 'var(--ink)' }}>
                    {activeRun.proposed_action_json.headline}
                  </div>
                  {activeRun.proposed_action_json.self_critique?.issues && activeRun.proposed_action_json.self_critique.issues.length > 0 && (
                    <ul style={{ margin: '0.45rem 0 0 1.1rem', fontSize: '0.84rem', color: '#FBBF24' }}>
                      {activeRun.proposed_action_json.self_critique.issues.map((issue, idx) => (
                        <li key={idx}>{issue}</li>
                      ))}
                    </ul>
                  )}
                  {activeRun.proposed_action_json.correlated_alert_count ? (
                    <div style={{ fontSize: '0.84rem', color: 'var(--muted)', marginTop: '0.35rem' }}>
                      Correlated Alerts Linked: {activeRun.proposed_action_json.correlated_alert_count}
                    </div>
                  ) : null}
                </div>
              )}

              {/* What-If Thermal Simulation Matrix */}
              {activeRun.what_if_matrix_json && activeRun.what_if_matrix_json.length > 0 && (
                <div>
                  <div style={{ fontSize: '0.85rem', fontWeight: 700, textTransform: 'uppercase', color: 'var(--muted)', marginBottom: '0.5rem' }}>
                    What-If Discharge Current Sweep (Physics Thermal Simulation)
                  </div>
                  <div style={{ overflowX: 'auto' }}>
                    <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.88rem' }}>
                      <thead>
                        <tr style={{ borderBottom: '1px solid var(--line)', color: 'var(--muted)', textAlign: 'left' }}>
                          <th style={{ padding: '0.5rem' }}>Scenario</th>
                          <th style={{ padding: '0.5rem' }}>Cap (A)</th>
                          <th style={{ padding: '0.5rem' }}>+5m</th>
                          <th style={{ padding: '0.5rem' }}>+10m</th>
                          <th style={{ padding: '0.5rem' }}>+15m</th>
                          <th style={{ padding: '0.5rem' }}>+20m</th>
                          <th style={{ padding: '0.5rem' }}>Status</th>
                        </tr>
                      </thead>
                      <tbody>
                        {activeRun.what_if_matrix_json.map((sc) => (
                          <tr key={sc.label} style={{ borderBottom: '1px solid rgba(148, 163, 184, 0.14)', fontFamily: 'var(--font-mono)' }}>
                            <td style={{ padding: '0.5rem', fontFamily: 'inherit', fontWeight: 600 }}>{sc.label}</td>
                            <td style={{ padding: '0.5rem' }}>{sc.current_a} A</td>
                            <td style={{ padding: '0.5rem' }}>{sc.t_5m}°C</td>
                            <td style={{ padding: '0.5rem' }}>{sc.t_10m}°C</td>
                            <td style={{ padding: '0.5rem' }}>{sc.t_15m}°C</td>
                            <td style={{ padding: '0.5rem' }}>{sc.t_20m}°C</td>
                            <td style={{ padding: '0.5rem' }}>
                              <span className={`badge ${sc.status === 'critical' ? 'badge-rose' : sc.status === 'warning' ? 'badge-yellow' : 'badge-green'}`}>
                                {sc.status.toUpperCase()}
                              </span>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {/* HITL Checkpoint Bar */}
              {activeRun.status === 'awaiting_approval' ? (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', paddingTop: '0.5rem', borderTop: '1px solid var(--line)' }}>
                  <input
                    type="text"
                    className="select-input"
                    placeholder="Optional engineer sign-off note (e.g., throttling buggy to 60A on pit wall)..."
                    value={reviewNote}
                    onChange={(e) => setReviewNote(e.target.value)}
                  />
                  <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap' }}>
                    <button
                      type="button"
                      className="btn btn-primary"
                      disabled={busy}
                      onClick={() => handleApprove(activeRun.id)}
                    >
                      <CheckCircle2 size={16} />
                      <span>Approve &amp; Acknowledge Alerts</span>
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary"
                      disabled={busy}
                      onClick={() => handleFeedbackRerun(activeRun.id)}
                    >
                      <RefreshCw size={16} />
                      <span>Re-run with Feedback</span>
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary"
                      disabled={busy}
                      onClick={() => handleReject(activeRun.id)}
                    >
                      <XCircle size={16} />
                      <span>Reject / Override</span>
                    </button>
                  </div>
                </div>
              ) : (
                <div style={{ fontSize: '0.88rem', color: 'var(--muted)', paddingTop: '0.5rem', borderTop: '1px solid var(--line)' }}>
                  Reviewed by <strong>{activeRun.reviewed_by || 'Engineer'}</strong>: {activeRun.review_note || 'Completed'}
                </div>
              )}
            </div>
          </div>

          {/* Inspectable Tool-Call Trace */}
          <div className="card">
            <div
              className="card-header"
              style={{ cursor: 'pointer' }}
              onClick={() => setShowTrace((v) => !v)}
            >
              <span>Inspectable LangGraph Reasoning &amp; Tool-Call Trace ({activeRun.tool_trace_json.length} steps)</span>
              {showTrace ? <ChevronUp size={18} /> : <ChevronDown size={18} />}
            </div>
            {showTrace && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
                {activeRun.tool_trace_json.map((step, idx) => (
                  <div
                    key={`${step.tool}-${idx}`}
                    style={{
                      padding: '0.75rem',
                      borderRadius: '10px',
                      backgroundColor: 'var(--surface-deep)',
                      border: '1px solid var(--line)',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.5rem' }}>
                      <strong style={{ color: 'var(--accent)', fontSize: '0.9rem' }}>{step.step}</strong>
                      <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.78rem', color: 'var(--muted)' }}>
                        tool: {step.tool}
                      </span>
                    </div>
                    <p style={{ marginTop: '0.25rem', fontSize: '0.88rem', color: 'var(--ink)' }}>{step.summary}</p>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Past Triage Run Audit List */}
          {runs.length > 1 && (
            <div className="card">
              <div className="card-header">
                <span>Triage Audit History ({runs.length})</span>
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.55rem' }}>
                {runs.map((r) => (
                  <button
                    key={r.id}
                    type="button"
                    onClick={() => setSelectedId(r.id)}
                    style={{
                      textAlign: 'left',
                      padding: '0.75rem',
                      borderRadius: '10px',
                      backgroundColor: r.id === activeRun.id ? 'rgba(56, 189, 248, 0.12)' : 'var(--surface-deep)',
                      border: r.id === activeRun.id ? '1px solid var(--accent)' : '1px solid var(--line)',
                      color: 'var(--ink)',
                      cursor: 'pointer',
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      flexWrap: 'wrap',
                      gap: '0.5rem',
                    }}
                  >
                    <span>
                      <strong>{ROOT_CAUSE_LABELS[r.root_cause] || r.root_cause}</strong> ·{' '}
                      <span style={{ color: 'var(--muted)', fontSize: '0.85rem' }}>
                        {new Date(r.created_at).toLocaleString()}
                      </span>
                    </span>
                    <span className={`badge ${statusBadgeClass(r.status)}`}>{r.status.replace('_', ' ').toUpperCase()}</span>
                  </button>
                ))}
              </div>
            </div>
          )}
        </>
      )}
    </div>
  )
}
