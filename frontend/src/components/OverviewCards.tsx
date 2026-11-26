import React from 'react'
import {
  BatteryCharging,
  Gauge,
  Thermometer,
  Zap,
  Clock,
  Compass,
} from 'lucide-react'
import { TelemetryRecord } from '../types/telemetry'

interface OverviewCardsProps {
  telemetry: TelemetryRecord | null
}

export const OverviewCards: React.FC<OverviewCardsProps> = ({ telemetry }) => {
  if (!telemetry) {
    return (
      <div className="card empty-state" style={{ padding: '2.5rem 1.5rem' }}>
        <p className="empty-state-title">No Active Telemetry</p>
        <p style={{ fontSize: '0.875rem', color: 'var(--text-muted)' }}>
          Select a vehicle or submit telemetry records to monitor live pack dynamics.
        </p>
      </div>
    )
  }

  const {
    voltage,
    current,
    instantaneous_power_kw,
    battery_temperature,
    soc,
    speed,
    odometer,
    ambient_temperature,
    data_source,
    timestamp,
  } = telemetry

  // Sign convention: current > 0 is discharge, < 0 is charging/regen
  const isDischarging = current > 0.05
  const isCharging = current < -0.05

  // SOC styling with modern gentle colors
  const socColor =
    soc > 50 ? '#059669' : soc > 20 ? '#d97706' : '#e11d48'
  const socTrackBg =
    soc > 50 ? 'rgba(5, 150, 105, 0.12)' : soc > 20 ? 'rgba(217, 119, 6, 0.12)' : 'rgba(225, 29, 72, 0.12)'

  // Temperature styling
  const tempColor =
    battery_temperature >= 45.0
      ? '#e11d48'
      : battery_temperature >= 35.0
      ? '#d97706'
      : '#0284c7'

  return (
    <div className="kpi-grid" aria-label="Real-time KPI Overview">
      {/* State of Charge (SOC) */}
      <div className="card" style={{ borderTop: `3px solid ${socColor}` }}>
        <div className="card-header">
          <span>State of Charge (SOC)</span>
          <div style={{ padding: '4px', borderRadius: '8px', background: socTrackBg }}>
            <BatteryCharging size={18} color={socColor} />
          </div>
        </div>
        <div className="card-value">
          <span style={{ color: socColor }}>{soc.toFixed(1)}</span>
          <span className="card-unit">%</span>
        </div>
        <div className="soc-progress-track">
          <div
            className="soc-progress-fill"
            style={{ width: `${Math.min(100, Math.max(0, soc))}%`, backgroundColor: socColor }}
          />
        </div>
        <div className="card-footer" style={{ justifyContent: 'space-between' }}>
          <span>Usable capacity indicator</span>
          <span className="badge badge-green" style={{ fontSize: '0.7rem' }}>
            {soc > 80 ? 'Optimal' : soc > 20 ? 'Normal' : 'Low'}
          </span>
        </div>
      </div>

      {/* Instantaneous Electrical Power */}
      <div className="card" style={{ borderTop: `3px solid ${isDischarging ? '#0284c7' : isCharging ? '#059669' : '#94a3b8'}` }}>
        <div className="card-header">
          <span>Instantaneous Power</span>
          <div style={{ padding: '4px', borderRadius: '8px', background: isDischarging ? 'rgba(2, 132, 199, 0.1)' : isCharging ? 'rgba(5, 150, 105, 0.1)' : '#f1f5f9' }}>
            <Zap size={18} color={isDischarging ? '#0284c7' : isCharging ? '#059669' : '#64748b'} />
          </div>
        </div>
        <div className="card-value">
          <span>{Math.abs(instantaneous_power_kw).toFixed(2)}</span>
          <span className="card-unit">kW</span>
        </div>
        <div className="card-footer">
          {isDischarging && (
            <span className="badge badge-blue">⚡ Discharging (Motor)</span>
          )}
          {isCharging && (
            <span className="badge badge-green">🔌 Regenerating / Charge</span>
          )}
          {!isDischarging && !isCharging && (
            <span className="badge" style={{ background: '#f1f5f9', color: '#64748b' }}>Pack Idle (0 kW)</span>
          )}
        </div>
      </div>

      {/* Battery Pack Temperature */}
      <div className="card" style={{ borderTop: `3px solid ${tempColor}` }}>
        <div className="card-header">
          <span>Battery Temperature</span>
          <div style={{ padding: '4px', borderRadius: '8px', background: 'rgba(2, 132, 199, 0.1)' }}>
            <Thermometer size={18} color={tempColor} />
          </div>
        </div>
        <div className="card-value">
          <span style={{ color: tempColor }}>{battery_temperature.toFixed(1)}</span>
          <span className="card-unit">°C</span>
        </div>
        <div className="card-footer">
          <span>Ambient: {ambient_temperature !== null && ambient_temperature !== undefined ? `${ambient_temperature.toFixed(1)}°C` : 'N/A'}</span>
        </div>
      </div>

      {/* Pack Terminal Voltage & Current */}
      <div className="card" style={{ borderTop: '3px solid #7c3aed' }}>
        <div className="card-header">
          <span>Terminal Voltage</span>
          <div style={{ padding: '4px', borderRadius: '8px', background: 'rgba(124, 58, 237, 0.1)' }}>
            <Zap size={18} color="#7c3aed" />
          </div>
        </div>
        <div className="card-value">
          <span>{voltage.toFixed(1)}</span>
          <span className="card-unit">V</span>
        </div>
        <div className="card-footer" style={{ fontWeight: 550, color: current >= 0 ? '#0284c7' : '#059669' }}>
          <span>Current: {current >= 0 ? `+${current.toFixed(1)}` : current.toFixed(1)} A</span>
        </div>
      </div>

      {/* Ground Speed & Odometer */}
      <div className="card" style={{ borderTop: '3px solid #0ea5e9' }}>
        <div className="card-header">
          <span>Vehicle Speed</span>
          <div style={{ padding: '4px', borderRadius: '8px', background: 'rgba(14, 165, 233, 0.1)' }}>
            <Gauge size={18} color="#0ea5e9" />
          </div>
        </div>
        <div className="card-value">
          <span>{speed.toFixed(1)}</span>
          <span className="card-unit">km/h</span>
        </div>
        <div className="card-footer">
          <Compass size={13} color="var(--text-muted)" />
          <span>Odometer: {odometer !== null && odometer !== undefined ? `${odometer.toFixed(1)} km` : 'N/A'}</span>
        </div>
      </div>

      {/* Telemetry Timestamp & Provenance */}
      <div className="card" style={{ borderTop: '3px solid #475569' }}>
        <div className="card-header">
          <span>Last Observation</span>
          <div style={{ padding: '4px', borderRadius: '8px', background: '#f1f5f9' }}>
            <Clock size={18} color="#475569" />
          </div>
        </div>
        <div style={{ fontSize: '1.05rem', fontWeight: 650, color: 'var(--text-primary)', marginBottom: '0.4rem', fontFamily: 'var(--font-mono)' }}>
          {new Date(timestamp).toLocaleTimeString([], { hour12: false, hour: '2-digit', minute: '2-digit', second: '2-digit' })}
        </div>
        <div className="card-footer" style={{ justifyContent: 'space-between' }}>
          <span>Source:</span>
          <span
            className={`badge ${data_source === 'hardware' ? 'badge-green' : data_source === 'mqtt' ? 'badge-blue' : 'badge-purple'}`}
            style={{ textTransform: 'uppercase' }}
          >
            {data_source || 'simulator'}
          </span>
        </div>
      </div>
    </div>
  )
}
