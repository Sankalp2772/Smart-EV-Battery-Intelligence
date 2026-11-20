import React from 'react'
import { Activity, Database, Server, Zap, BatteryCharging, RefreshCw } from 'lucide-react'
import { HealthStatus, VehicleProfile } from '../types/telemetry'

interface HeaderProps {
  vehicleId: string
  onVehicleChange: (id: string) => void
  health: HealthStatus | null
  isPolling: boolean
  onTogglePolling: () => void
  onManualRefresh: () => void
  isLoading: boolean
  profiles?: VehicleProfile[]
  selectedProfile?: VehicleProfile | null
}

export const Header: React.FC<HeaderProps> = ({
  vehicleId,
  onVehicleChange,
  health,
  isPolling,
  onTogglePolling,
  onManualRefresh,
  isLoading,
  profiles = [],
  selectedProfile = null,
}) => {
  const isApiHealthy = health?.status === 'healthy'
  const isDbConnected = health?.database?.status === 'connected'

  return (
    <header className="dashboard-header" role="banner">
      <div className="brand-section">
        <Zap className="text-accent-blue" size={28} color="#38bdf8" />
        <div>
          <h1 className="brand-title">Smart EV Battery Intelligence</h1>
          <p className="brand-subtitle">IoT Battery Telemetry & Predictive Analytics Platform</p>
        </div>
      </div>

      <div className="controls-section">
        {/* Vehicle Selector */}
        <label htmlFor="vehicle-select" className="visually-hidden" style={{ display: 'none' }}>
          Select Vehicle
        </label>
        <select
          id="vehicle-select"
          className="select-input"
          value={vehicleId}
          onChange={(e) => onVehicleChange(e.target.value)}
          aria-label="Vehicle Selector"
        >
          {profiles.length > 0 ? (
            profiles.map((p) => (
              <option key={p.vehicle_id} value={p.vehicle_id}>
                {p.display_name} ({p.vehicle_id})
              </option>
            ))
          ) : (
            <>
              <option value="EV-FIELD-001">Light EV Fleet Log (60V Pack) (EV-FIELD-001)</option>
              <option value="SIM-EV-001">Simulated Fleet EV (400V Pack) (SIM-EV-001)</option>
              <option value="EV-BAT-001">Fleet Vehicle 1 (Standard 400V) (EV-BAT-001)</option>
            </>
          )}
        </select>

        {/* Selected Profile Badge */}
        {selectedProfile && (
          <div
            className="status-pill"
            style={{
              backgroundColor: 'rgba(56, 189, 248, 0.1)',
              borderColor: 'rgba(56, 189, 248, 0.3)',
              color: 'var(--text-primary)',
            }}
            title={`Profile: ${selectedProfile.battery_pack_name || 'Standard Pack'} | Nominal: ${selectedProfile.nominal_voltage_v ? selectedProfile.nominal_voltage_v + 'V' : 'Unspecified'}`}
          >
            <BatteryCharging size={12} color="#38bdf8" />
            <span style={{ fontSize: '0.75rem', fontWeight: 500 }}>
              {selectedProfile.battery_pack_name || selectedProfile.display_name}
            </span>
            <span
              style={{
                fontSize: '0.65rem',
                padding: '1px 5px',
                borderRadius: '4px',
                backgroundColor: 'rgba(255, 255, 255, 0.1)',
                textTransform: 'uppercase',
                letterSpacing: '0.04em',
                color: 'var(--text-secondary)',
              }}
            >
              {selectedProfile.data_source_type}
            </span>
          </div>
        )}

        {/* API Liveness Status */}
        <div
          className={`status-pill ${
            health ? (isApiHealthy ? 'status-healthy' : 'status-degraded') : 'status-offline'
          }`}
          title={health ? `API ${health.status} (${health.version})` : 'API Server Offline'}
        >
          <Server size={12} />
          <span className="status-dot"></span>
          <span>API: {health?.status || 'Offline'}</span>
        </div>

        {/* Database Status */}
        <div
          className={`status-pill ${
            isDbConnected ? 'status-healthy' : 'status-degraded'
          }`}
          title={
            health?.database
              ? `DB: ${health.database.status} (${health.database.database_type || 'unknown'})`
              : 'DB Disconnected'
          }
        >
          <Database size={12} />
          <span className="status-dot"></span>
          <span>DB: {health?.database?.status || 'Disconnected'}</span>
        </div>

        {/* Live Polling Toggle */}
        <button
          type="button"
          className={`btn ${isPolling ? 'btn-active' : 'btn-outline'}`}
          onClick={onTogglePolling}
          title={isPolling ? 'Disable auto-refresh' : 'Enable live polling every 3s'}
        >
          <Activity size={14} />
          <span>{isPolling ? 'Live Polling' : 'Paused'}</span>
        </button>

        {/* Manual Refresh Button */}
        <button
          type="button"
          className="btn btn-outline"
          onClick={onManualRefresh}
          disabled={isLoading}
          title="Refresh current vehicle telemetry"
        >
          <RefreshCw size={14} className={isLoading ? 'animate-spin' : ''} />
          <span>Refresh</span>
        </button>
      </div>
    </header>
  )
}
