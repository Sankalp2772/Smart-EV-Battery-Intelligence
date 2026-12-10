import React, { useEffect, useState } from 'react'
import { Database, Server, BatteryCharging, RefreshCw, Radio, FileSpreadsheet } from 'lucide-react'
import clsx from 'clsx'
import { HealthStatus, VehicleProfile } from '../types/telemetry'

export type AppPageMode = 'simulation' | 'live'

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
  activePage?: AppPageMode
  onPageChange?: (page: AppPageMode) => void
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
  activePage = 'simulation',
  onPageChange,
}) => {
  const [isScrolled, setIsScrolled] = useState(false)

  useEffect(() => {
    const onScroll = () => setIsScrolled(window.scrollY > 12)
    onScroll()
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  const isApiHealthy = health?.status === 'healthy'
  const isDbConnected = health?.database?.status === 'connected'

  return (
    <header
      className={clsx('dashboard-header', isScrolled && 'is-scrolled')}
      role="banner"
    >
      <div className="brand-section">
        <div className="brand-logo-badge" aria-hidden="true">
          <BatteryCharging size={24} color="#070B14" strokeWidth={2.5} />
        </div>
        <div>
          <div className="brand-title">
            <span>Smart EV Battery Intelligence</span>
            <span className="brand-title-tag">Live 48V / 400V</span>
          </div>
          <p className="brand-subtitle">
            IoT Telemetry Acquisition, Thermal Guard &amp; Predictive Range
          </p>
        </div>
      </div>

      {/* 2-Page Workspace Switcher */}
      {onPageChange && (
        <nav className="nav-tabs" aria-label="Primary Page Navigation">
          <button
            type="button"
            data-testid="nav-page-simulation"
            className={clsx('tab-btn', activePage === 'simulation' && 'active')}
            onClick={() => onPageChange('simulation')}
            style={{ display: 'inline-flex', alignItems: 'center', gap: '0.45rem' }}
          >
            <FileSpreadsheet size={16} />
            <span>Simulation &amp; CSV</span>
          </button>
          <button
            type="button"
            data-testid="nav-page-live"
            className={clsx('tab-btn', activePage === 'live' && 'active')}
            onClick={() => onPageChange('live')}
            style={{ display: 'inline-flex', alignItems: 'center', gap: '0.45rem' }}
          >
            <Radio size={16} />
            <span>Live Integration</span>
          </button>
        </nav>
      )}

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
              <option value="ESP32-EV-001">ESP32 Hardware Node (48V Pack) (ESP32-EV-001)</option>
            </>
          )}
        </select>

        {/* Selected Profile Badge */}
        {selectedProfile && (
          <div
            className="status-pill"
            style={{
              backgroundColor: 'var(--surface)',
              borderColor: 'var(--line)',
              color: 'var(--ink)',
            }}
            title={`Profile: ${selectedProfile.battery_pack_name || 'Standard Pack'} | Nominal: ${selectedProfile.nominal_voltage_v ? selectedProfile.nominal_voltage_v + 'V' : 'Unspecified'}`}
          >
            <BatteryCharging size={15} color="#38BDF8" />
            <span style={{ fontWeight: 600 }}>
              {selectedProfile.battery_pack_name || selectedProfile.display_name}
            </span>
            <span
              style={{
                fontSize: '0.875rem',
                padding: '2px 8px',
                borderRadius: '6px',
                backgroundColor: 'var(--paper)',
                textTransform: 'uppercase',
                letterSpacing: '0.04em',
                color: '#38BDF8',
                border: '1px solid var(--line)',
              }}
            >
              {selectedProfile.data_source_type}
            </span>
          </div>
        )}

        {/* API Liveness Status */}
        <div
          className="status-pill"
          title={`Backend API Status: ${health?.status || 'connecting'}`}
        >
          <Server size={15} color={isApiHealthy ? '#34D399' : '#FB7185'} />
          <span className={`status-dot ${isApiHealthy ? 'dot-green' : 'dot-rose'}`} />
          <span>API: {health?.status || 'unknown'}</span>
        </div>

        {/* Database Status */}
        <div
          className="status-pill"
          title={`Database persistence status: ${health?.database?.status || 'disconnected'}`}
        >
          <Database size={15} color={isDbConnected ? '#34D399' : '#FB7185'} />
          <span className={`status-dot ${isDbConnected ? 'dot-green' : 'dot-rose'}`} />
          <span>DB: {health?.database?.status || 'disconnected'}</span>
        </div>

        {/* MQTT Broker Status (if reported in health payload) */}
        {health?.mqtt && (
          <div
            className="status-pill"
            title={`MQTT broker: ${health.mqtt.connected ? 'Connected' : 'Disconnected'} (${health.mqtt.messages_ingested || 0} msgs ingested)`}
          >
            <Radio size={15} color={health.mqtt.connected ? '#34D399' : '#FBBF24'} />
            <span className={`status-dot ${health.mqtt.connected ? 'dot-green' : 'dot-yellow'}`} />
            <span>MQTT: {health.mqtt.connected ? 'active' : 'idle'}</span>
          </div>
        )}

        {/* Polling Toggle */}
        <button
          type="button"
          className={clsx('btn', isPolling ? 'btn-primary' : 'btn-secondary')}
          onClick={onTogglePolling}
          aria-label={isPolling ? 'Pause Polling' : 'Resume Polling'}
        >
          <span
            className={clsx(
              'status-dot',
              isPolling ? 'pulse-dot' : 'dot-rose'
            )}
            style={isPolling ? { backgroundColor: '#070B14' } : undefined}
          />
          <span>{isPolling ? 'Live Polling' : 'Paused'}</span>
        </button>

        {/* Manual Refresh */}
        <button
          type="button"
          className="btn btn-secondary"
          onClick={onManualRefresh}
          disabled={isLoading}
          aria-label="Refresh Data"
        >
          <RefreshCw size={16} className={isLoading ? 'spin-icon' : ''} />
          <span>Refresh</span>
        </button>
      </div>
    </header>
  )
}
