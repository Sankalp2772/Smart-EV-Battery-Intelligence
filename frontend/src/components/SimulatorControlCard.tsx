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

  // Sync with currentVehicleId when it changes and target is unset or matches previous
  React.useEffect(() => {
    if (currentVehicleId) {
      setTargetVehicleId(currentVehicleId)
    }
  }, [currentVehicleId])

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault()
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
        marginBottom: '1.25rem',
        padding: '1rem 1.25rem',
        borderLeft: '4px solid #38bdf8',
      }}
    >
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          marginBottom: '0.75rem',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <Activity size={18} color="#38bdf8" />
          <span style={{ fontWeight: 600, fontSize: '0.95rem' }}>
            Data Source: Live Battery Telemetry Simulator
          </span>
        </div>
        <span
          style={{
            fontSize: '0.75rem',
            color: 'var(--text-secondary)',
            backgroundColor: 'rgba(255, 255, 255, 0.05)',
            padding: '2px 8px',
            borderRadius: '4px',
          }}
        >
          Dynamic Physics Engine
        </span>
      </div>

      <form onSubmit={handleGenerate}>
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr)) auto',
            gap: '0.75rem',
            alignItems: 'flex-end',
          }}
        >
          {/* Vehicle Target */}
          <div>
            <label
              htmlFor="sim-vehicle-select"
              style={{
                display: 'block',
                fontSize: '0.75rem',
                color: 'var(--text-secondary)',
                marginBottom: '0.25rem',
              }}
            >
              Simulate For Vehicle
            </label>
            <select
              id="sim-vehicle-select"
              className="select-input"
              value={targetVehicleId}
              onChange={(e) => setTargetVehicleId(e.target.value)}
              disabled={isGenerating}
              data-testid="sim-vehicle-select"
              style={{ width: '100%', height: '34px', fontSize: '0.8rem' }}
            >
              {profiles.map((p) => (
                <option key={p.vehicle_id} value={p.vehicle_id}>
                  {p.display_name} ({p.vehicle_id})
                </option>
              ))}
              {!profiles.some((p) => p.vehicle_id === targetVehicleId) && targetVehicleId && (
                <option value={targetVehicleId}>{targetVehicleId}</option>
              )}
            </select>
          </div>

          {/* Scenario Mode */}
          <div>
            <label
              htmlFor="sim-mode-select"
              style={{
                display: 'block',
                fontSize: '0.75rem',
                color: 'var(--text-secondary)',
                marginBottom: '0.25rem',
              }}
            >
              Driving Scenario
            </label>
            <select
              id="sim-mode-select"
              className="select-input"
              value={mode}
              onChange={(e) => setMode(e.target.value as 'mixed' | 'driving' | 'charging')}
              disabled={isGenerating}
              data-testid="sim-mode-select"
              style={{ width: '100%', height: '34px', fontSize: '0.8rem' }}
            >
              <option value="driving">Driving</option>
              <option value="charging">Charging</option>
              <option value="mixed">Mixed</option>
            </select>
          </div>

          {/* Record Count */}
          <div>
            <label
              htmlFor="sim-count-select"
              style={{
                display: 'block',
                fontSize: '0.75rem',
                color: 'var(--text-secondary)',
                marginBottom: '0.25rem',
              }}
            >
              Record Count
            </label>
            <select
              id="sim-count-select"
              className="select-input"
              value={recordCount}
              onChange={(e) => setRecordCount(Number(e.target.value))}
              disabled={isGenerating}
              data-testid="sim-count-select"
              style={{ width: '100%', height: '34px', fontSize: '0.8rem' }}
            >
              <option value={30}>30</option>
              <option value={60}>60</option>
              <option value={120}>120</option>
            </select>
          </div>

          {/* Trigger Burst Action */}
          <div>
            <button
              type="submit"
              className="btn btn-primary"
              disabled={isGenerating}
              data-testid="sim-generate-btn"
              style={{
                height: '34px',
                padding: '0 1.25rem',
                fontSize: '0.8rem',
                display: 'flex',
                alignItems: 'center',
                gap: '0.4rem',
                width: '100%',
                justifyContent: 'center',
                backgroundColor: 'rgba(56, 189, 248, 0.2)',
                color: '#38bdf8',
                border: '1px solid #38bdf8',
              }}
            >
              {isGenerating ? (
                <>
                  <Loader2 size={14} className="animate-spin" />
                  <span>Generating...</span>
                </>
              ) : (
                <>
                  <Play size={14} />
                  <span>Generate Telemetry</span>
                </>
              )}
            </button>
          </div>
        </div>
      </form>

      {/* Simulator Error Banner */}
      {burstError && (
        <div
          role="alert"
          style={{
            marginTop: '0.75rem',
            padding: '0.5rem 0.75rem',
            borderRadius: '6px',
            backgroundColor: 'rgba(244, 63, 94, 0.1)',
            border: '1px solid var(--accent-rose)',
            color: 'var(--accent-rose)',
            fontSize: '0.8rem',
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem',
          }}
        >
          <AlertTriangle size={15} />
          <span>{burstError}</span>
        </div>
      )}

      {/* Simulator Result Summary */}
      {burstResult && (
        <div
          data-testid="sim-result-summary"
          style={{
            marginTop: '0.75rem',
            padding: '0.75rem',
            borderRadius: '6px',
            backgroundColor: 'rgba(56, 189, 248, 0.08)',
            border: '1px solid rgba(56, 189, 248, 0.3)',
            fontSize: '0.8rem',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.4rem' }}>
            <CheckCircle2 size={15} color="var(--accent-green)" />
            <strong style={{ color: 'var(--text-primary)' }}>
              {burstResult.inserted_count} telemetry records generated successfully.
            </strong>
          </div>
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(130px, 1fr))',
              gap: '0.5rem',
            }}
          >
            <div style={{ background: 'rgba(0,0,0,0.2)', padding: '0.4rem', borderRadius: '4px' }}>
              <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>Target Vehicle</div>
              <div style={{ fontWeight: 600, color: '#38bdf8' }}>{burstResult.vehicle_id}</div>
            </div>
            <div style={{ background: 'rgba(0,0,0,0.2)', padding: '0.4rem', borderRadius: '4px' }}>
              <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>Operating Mode</div>
              <div style={{ fontWeight: 600, textTransform: 'capitalize' }}>{burstResult.mode}</div>
            </div>
            <div style={{ background: 'rgba(0,0,0,0.2)', padding: '0.4rem', borderRadius: '4px' }}>
              <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>Generated & Ingested</div>
              <div style={{ fontWeight: 600, color: 'var(--accent-green)' }}>
                {burstResult.inserted_count} / {burstResult.total_generated}
              </div>
            </div>
            <div style={{ background: 'rgba(0,0,0,0.2)', padding: '0.4rem', borderRadius: '4px' }}>
              <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>Duplicates Skipped</div>
              <div style={{ fontWeight: 600, color: 'var(--accent-yellow)' }}>
                {burstResult.duplicate_count}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
