import React from 'react'
import {
  BatteryCharging,
  Gauge,
  Thermometer,
  Activity,
  Clock,
  Compass,
  PlugZap,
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
        <p style={{ fontSize: '0.9375rem', color: 'var(--muted)' }}>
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

  // Midnight EV Cockpit semantic colors on #121B2F
  const socColor =
    soc > 50 ? '#34D399' : soc > 20 ? '#FBBF24' : '#FB7185'
  const socTrackBg = 'var(--surface-deep)'

  const tempColor =
    battery_temperature >= 45.0
      ? '#FB7185'
      : battery_temperature >= 35.0
      ? '#FBBF24'
      : '#38BDF8'

  return (
    <div className="kpi-grid" aria-label="Real-time KPI Overview">
      {/* State of Charge (SOC) */}
      <div className="card" style={{ borderTop: `4px solid ${socColor}` }}>
        <div className="card-header">
          <span>State of Charge (SOC)</span>
          <div style={{ padding: '6px', borderRadius: '10px', backgroundColor: socTrackBg, border: '1px solid var(--line)' }}>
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
          <span className="badge badge-green">
            {soc > 80 ? 'Optimal' : soc > 20 ? 'Normal' : 'Low'}
          </span>
        </div>
      </div>

      {/* Instantaneous Electrical Power */}
      <div
        className="card"
        style={{
          borderTop: `4px solid ${isDischarging ? '#38BDF8' : isCharging ? '#34D399' : 'var(--muted)'}`,
        }}
      >
        <div className="card-header">
          <span>Instantaneous Power</span>
          <div style={{ padding: '6px', borderRadius: '10px', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)' }}>
            <Activity size={18} color={isDischarging ? '#38BDF8' : isCharging ? '#34D399' : '#94A3B8'} />
          </div>
        </div>
        <div className="card-value" style={{ color: isDischarging ? '#38BDF8' : isCharging ? '#34D399' : 'var(--ink)' }}>
          <span>{Math.abs(instantaneous_power_kw).toFixed(2)}</span>
          <span className="card-unit">kW</span>
        </div>
        <div className="card-footer">
          {isDischarging && (
            <span className="badge badge-blue">Discharging (Motor)</span>
          )}
          {isCharging && (
            <span className="badge badge-green">Regenerating / Charge</span>
          )}
          {!isDischarging && !isCharging && (
            <span className="badge" style={{ backgroundColor: 'var(--surface-deep)', color: 'var(--muted)', border: '1px solid var(--line)' }}>
              Pack Idle (0 kW)
            </span>
          )}
        </div>
      </div>

      {/* Battery Pack Temperature */}
      <div className="card" style={{ borderTop: `4px solid ${tempColor}` }}>
        <div className="card-header">
          <span>Battery Temperature</span>
          <div style={{ padding: '6px', borderRadius: '10px', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)' }}>
            <Thermometer size={18} color={tempColor} />
          </div>
        </div>
        <div className="card-value">
          <span style={{ color: tempColor }}>{battery_temperature.toFixed(1)}</span>
          <span className="card-unit">°C</span>
        </div>
        <div className="card-footer">
          <span>
            Ambient:{' '}
            {ambient_temperature !== null && ambient_temperature !== undefined
              ? `${ambient_temperature.toFixed(1)}°C`
              : 'N/A'}
          </span>
        </div>
      </div>

      {/* Pack Terminal Voltage & Current */}
      <div className="card" style={{ borderTop: '4px solid #A78BFA' }}>
        <div className="card-header">
          <span>Terminal Voltage</span>
          <div style={{ padding: '6px', borderRadius: '10px', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)' }}>
            <PlugZap size={18} color="#A78BFA" />
          </div>
        </div>
        <div className="card-value" style={{ color: 'var(--ink)' }}>
          <span>{voltage.toFixed(1)}</span>
          <span className="card-unit">V</span>
        </div>
        <div
          className="card-footer"
          style={{
            fontFamily: 'var(--font-mono)',
            fontWeight: 500,
            color: current >= 0 ? '#38BDF8' : '#34D399',
          }}
        >
          <span>Current: {current >= 0 ? `+${current.toFixed(1)}` : current.toFixed(1)} A</span>
        </div>
      </div>

      {/* Ground Speed & Odometer */}
      <div className="card" style={{ borderTop: '4px solid #22D3EE' }}>
        <div className="card-header">
          <span>Vehicle Speed</span>
          <div style={{ padding: '6px', borderRadius: '10px', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)' }}>
            <Gauge size={18} color="#22D3EE" />
          </div>
        </div>
        <div className="card-value" style={{ color: 'var(--ink)' }}>
          <span>{speed.toFixed(1)}</span>
          <span className="card-unit">km/h</span>
        </div>
        <div className="card-footer">
          <Compass size={15} color="var(--muted)" />
          <span>
            Odometer:{' '}
            {odometer !== null && odometer !== undefined ? `${odometer.toFixed(1)} km` : 'N/A'}
          </span>
        </div>
      </div>

      {/* Telemetry Timestamp & Provenance */}
      <div className="card" style={{ borderTop: '4px solid var(--accent)' }}>
        <div className="card-header">
          <span>Last Observation</span>
          <div style={{ padding: '6px', borderRadius: '10px', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)' }}>
            <Clock size={18} color="#38BDF8" />
          </div>
        </div>
        <div
          style={{
            fontSize: '1.35rem',
            fontWeight: 500,
            color: 'var(--ink)',
            marginBottom: '0.5rem',
            fontFamily: 'var(--font-mono)',
            fontVariantNumeric: 'tabular-nums',
          }}
        >
          {new Date(timestamp).toLocaleTimeString([], {
            hour12: false,
            hour: '2-digit',
            minute: '2-digit',
            second: '2-digit',
          })}
        </div>
        <div className="card-footer" style={{ justifyContent: 'space-between' }}>
          <span>Source:</span>
          <span
            className={`badge ${
              data_source === 'hardware' || data_source === 'physical_hardware'
                ? 'badge-green'
                : data_source === 'mqtt'
                ? 'badge-blue'
                : 'badge-purple'
            }`}
            style={{ textTransform: 'uppercase' }}
          >
            {data_source || 'simulator'}
          </span>
        </div>
      </div>
    </div>
  )
}
