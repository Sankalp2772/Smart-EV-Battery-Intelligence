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
      <div className="card empty-state" style={{ padding: '2rem' }}>
        <p className="empty-state-title">No Active Telemetry</p>
        <p style={{ fontSize: '0.85rem' }}>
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

  // SOC styling
  const socColor =
    soc > 50 ? 'var(--accent-green)' : soc > 20 ? 'var(--accent-yellow)' : 'var(--accent-rose)'

  // Temperature styling
  const tempColor =
    battery_temperature >= 45.0
      ? 'var(--accent-rose)'
      : battery_temperature >= 35.0
      ? 'var(--accent-yellow)'
      : 'var(--accent-blue)'

  return (
    <div className="kpi-grid" aria-label="Real-time KPI Overview">
      {/* State of Charge (SOC) */}
      <div className="card">
        <div className="card-header">
          <span>State of Charge (SOC)</span>
          <BatteryCharging size={16} color={socColor} />
        </div>
        <div className="card-value">
          <span>{soc.toFixed(1)}</span>
          <span className="card-unit">%</span>
        </div>
        <div className="soc-progress-track">
          <div
            className="soc-progress-fill"
            style={{ width: `${Math.min(100, Math.max(0, soc))}%`, backgroundColor: socColor }}
          />
        </div>
        <div className="card-footer">
          <span>Usable capacity indicator</span>
        </div>
      </div>

      {/* Instantaneous Electrical Power */}
      <div className="card">
        <div className="card-header">
          <span>Instantaneous Power</span>
          <Zap size={16} color={isDischarging ? '#38bdf8' : isCharging ? '#10b981' : '#94a3b8'} />
        </div>
        <div className="card-value">
          <span>{Math.abs(instantaneous_power_kw).toFixed(2)}</span>
          <span className="card-unit">kW</span>
        </div>
        <div className="card-footer">
          {isDischarging && <span style={{ color: 'var(--accent-blue)' }}>⚡ Discharging (Motor)</span>}
          {isCharging && <span style={{ color: 'var(--accent-green)' }}>🔌 Regenerating / Charge</span>}
          {!isDischarging && !isCharging && <span>Pack Idle (0 kW)</span>}
        </div>
      </div>

      {/* Battery Pack Temperature */}
      <div className="card">
        <div className="card-header">
          <span>Battery Temperature</span>
          <Thermometer size={16} color={tempColor} />
        </div>
        <div className="card-value" style={{ color: tempColor }}>
          <span>{battery_temperature.toFixed(1)}</span>
          <span className="card-unit">°C</span>
        </div>
        <div className="card-footer">
          <span>Ambient: {ambient_temperature != null ? `${ambient_temperature.toFixed(1)}°C` : 'N/A'}</span>
        </div>
      </div>

      {/* Pack Voltage & Current */}
      <div className="card">
        <div className="card-header">
          <span>Pack Voltage / Current</span>
          <Gauge size={16} />
        </div>
        <div className="card-value">
          <span>{voltage.toFixed(1)}</span>
          <span className="card-unit">V</span>
        </div>
        <div className="card-footer">
          <span>Current: {current > 0 ? `+${current.toFixed(1)}` : current.toFixed(1)} A</span>
        </div>
      </div>

      {/* Vehicle Speed & Odometer */}
      <div className="card">
        <div className="card-header">
          <span>Vehicle Speed & Distance</span>
          <Compass size={16} />
        </div>
        <div className="card-value">
          <span>{speed.toFixed(1)}</span>
          <span className="card-unit">km/h</span>
        </div>
        <div className="card-footer">
          <span>Odometer: {odometer != null ? `${odometer.toFixed(1)} km` : 'N/A'}</span>
        </div>
      </div>

      {/* Data Source & Timestamp */}
      <div className="card">
        <div className="card-header">
          <span>Telemetry Provenance</span>
          <Clock size={16} />
        </div>
        <div className="card-value" style={{ fontSize: '1.1rem', textTransform: 'capitalize' }}>
          <span>{data_source}</span>
        </div>
        <div className="card-footer">
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem' }}>
            {new Date(timestamp).toLocaleTimeString()} UTC
          </span>
        </div>
      </div>
    </div>
  )
}
