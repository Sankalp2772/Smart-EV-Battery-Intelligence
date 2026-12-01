import React, { useState } from 'react'
import { Play, Activity, CheckCircle2, AlertTriangle, Loader2 } from 'lucide-react'
import { api, ApiError } from '../services/api'
import { SimulatorBurstResponse, VehicleProfile } from '../types/telemetry'

interface SimulatorControlCardProps {
  currentVehicleId: string
  profiles: VehicleProfile[]
  onBurstSuccess: (response: SimulatorBurstResponse) => void
}

export const SimulatorControlCard: React.FC<SimulatorControlCardProps> = ({
  currentVehicleId,
  profiles,
  onBurstSuccess,
}) => {
  const [targetVehicleId, setTargetVehicleId] = useState<string>(currentVehicleId || 'SIM-EV-001')
  const [recordCount, setRecordCount] = useState<number>(60)
  const [mode, setMode] = useState<'mixed' | 'driving' | 'charging'>('driving')
  const [isGenerating, setIsGenerating] = useState<boolean>(false)
  const [burstError, setBurstError] = useState<string | null>(null)
  const [burstResult, setBurstResult] = useState<SimulatorBurstResponse | null>(null)

  React.useEffect(() => {
    if (currentVehicleId) {
      setTargetVehicleId(currentVehicleId)
    }
  }, [currentVehicleId])

  const handleGenerate = async (e?: React.FormEvent) => {
    if (e) e.preventDefault()
    setIsGenerating(true)
    setBurstError(null)
    setBurstResult(null)

    try {
      const response = await api.triggerSimulatorBurst({
        vehicle_id: targetVehicleId,
        record_count: recordCount,
        mode: mode,
        interval_seconds: 1.0,
      })
      setBurstResult(response)
      onBurstSuccess(response)
    } catch (err: unknown) {
      const msg = err instanceof ApiError ? err.detail : 'Failed to generate simulator burst.'
      setBurstError(msg)
    } finally {
      setIsGenerating(false)
    }
  }

  return (
    <div
      className="card"
      style={{
        padding: '1.5rem',
        borderLeft: '4px solid #38BDF8',
      }}
      aria-label="Simulator Control Panel"
    >
      <div className="card-header" style={{ marginBottom: '1rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <div style={{ padding: '7px', borderRadius: '10px', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)' }}>
            <Activity size={18} color="#38BDF8" />
          </div>
          <div>
            <span style={{ fontWeight: 800, fontSize: '1rem', color: 'var(--ink)' }}>
              Data Source: Live Battery Telemetry Simulator
            </span>
            <p style={{ fontSize: '0.875rem', color: 'var(--muted)', fontWeight: 400, textTransform: 'none', letterSpacing: 0, marginTop: '3px' }}>
              Emit realistic physics-based EV telemetry frames directly into the ingestion pipeline
            </p>
          </div>
        </div>
      </div>

      <form onSubmit={handleGenerate}>
        <div
          style={{
            display: 'flex',
            flexWrap: 'wrap',
            gap: '1rem',
            alignItems: 'flex-end',
          }}
        >
          {/* Target Vehicle Select */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem', minWidth: '220px', flex: '1 1 200px' }}>
            <label htmlFor="sim-vehicle-select" style={{ fontSize: '0.875rem', fontWeight: 600, color: 'var(--muted)' }}>
              Target Vehicle
            </label>
            <select
              id="sim-vehicle-select"
              data-testid="sim-vehicle-select"
              className="select-input"
              value={targetVehicleId}
              onChange={(e) => setTargetVehicleId(e.target.value)}
              disabled={isGenerating}
              style={{ width: '100%' }}
            >
              {profiles.length > 0 ? (
                profiles.map((p) => (
                  <option key={p.vehicle_id} value={p.vehicle_id}>
                    {p.display_name} ({p.vehicle_id})
                  </option>
                ))
              ) : (
                <>
                  <option value="SIM-EV-001">Simulated Fleet EV (SIM-EV-001)</option>
                  <option value="EV-FIELD-001">Light EV Fleet Log (EV-FIELD-001)</option>
                  <option value="EV-BAT-001">Fleet Vehicle 1 (EV-BAT-001)</option>
                </>
              )}
            </select>
          </div>

          {/* Record Count Input */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem', minWidth: '140px', flex: '0 1 160px' }}>
            <label htmlFor="sim-count-select" style={{ fontSize: '0.875rem', fontWeight: 600, color: 'var(--muted)' }}>
              Record Count
            </label>
            <select
              id="sim-count-select"
              data-testid="sim-count-select"
              className="select-input"
              value={recordCount}
              onChange={(e) => setRecordCount(Number(e.target.value))}
              disabled={isGenerating}
              style={{ width: '100%', fontFamily: 'var(--font-mono)' }}
            >
              <option value={10}>10 records (10s)</option>
              <option value={30}>30 records (30s)</option>
              <option value={60}>60 records (1m)</option>
              <option value={120}>120 records (2m)</option>
              <option value={300}>300 records (5m)</option>
            </select>
          </div>

          {/* Simulation Mode Select */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem', minWidth: '150px', flex: '0 1 170px' }}>
            <label htmlFor="sim-mode-select" style={{ fontSize: '0.875rem', fontWeight: 600, color: 'var(--muted)' }}>
              Driving Scenario
            </label>
            <select
              id="sim-mode-select"
              data-testid="sim-mode-select"
              className="select-input"
              value={mode}
              onChange={(e) => setMode(e.target.value as 'mixed' | 'driving' | 'charging')}
              disabled={isGenerating}
              style={{ width: '100%' }}
            >
              <option value="driving">Driving Cycle</option>
              <option value="charging">Fast Charging</option>
              <option value="mixed">Mixed Dynamic</option>
            </select>
          </div>

          {/* Trigger Button */}
          <div style={{ flex: '0 0 auto' }}>
            <button
              type="submit"
              data-testid="sim-generate-btn"
              className="btn btn-primary"
              disabled={isGenerating}
              style={{ minWidth: '180px' }}
            >
              {isGenerating ? (
                <>
                  <Loader2 size={16} className="spin-icon" />
                  <span>Emitting...</span>
                </>
              ) : (
                <>
                  <Play size={16} fill="currentColor" />
                  <span>Generate Burst</span>
                </>
              )}
            </button>
          </div>
        </div>
      </form>

      {/* Success summary */}
      {burstResult && (
        <div
          data-testid="sim-result-summary"
          className="alert-banner alert-success"
          style={{ marginTop: '1rem' }}
          role="status"
        >
          <CheckCircle2 size={18} color="#34D399" />
          <div style={{ fontSize: '0.9375rem' }}>
            <strong>{burstResult.generated_count} telemetry records generated successfully</strong> for{' '}
            <strong>{burstResult.vehicle_id}</strong>. Ingested: {burstResult.inserted_count}.
          </div>
        </div>
      )}

      {/* Error banner */}
      {burstError && (
        <div
          className="alert-banner alert-danger"
          style={{ marginTop: '1rem' }}
          role="alert"
        >
          <AlertTriangle size={18} color="#FB7185" />
          <div style={{ fontSize: '0.9375rem' }}>{burstError}</div>
        </div>
      )}
    </div>
  )
}
