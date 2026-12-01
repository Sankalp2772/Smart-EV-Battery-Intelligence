import React, { useState } from 'react'
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
} from 'recharts'
import { TelemetryRecord } from '../types/telemetry'

interface BatteryMonitoringChartsProps {
  history: TelemetryRecord[]
  isLoading: boolean
}

type ChartView = 'thermal_soc' | 'electrical' | 'power'

const TOOLTIP_STYLE: React.CSSProperties = {
  backgroundColor: '#0B1120',
  borderColor: 'rgba(56, 189, 248, 0.45)',
  color: '#F8FAFC',
  borderRadius: '14px',
  fontFamily: 'JetBrains Mono, monospace',
  fontSize: '0.875rem',
}

export const BatteryMonitoringCharts: React.FC<BatteryMonitoringChartsProps> = ({
  history,
  isLoading,
}) => {
  const [view, setView] = useState<ChartView>('thermal_soc')

  if (isLoading && history.length === 0) {
    return (
      <div className="card empty-state" style={{ minHeight: '340px' }}>
        <p className="empty-state-title">Loading Telemetry History...</p>
      </div>
    )
  }

  if (history.length === 0) {
    return (
      <div className="card empty-state" style={{ minHeight: '340px' }}>
        <p className="empty-state-title">No Historical Telemetry</p>
        <p style={{ fontSize: '0.9375rem' }}>
          No historical points available for this vehicle. Ensure the vehicle is emitting readings.
        </p>
      </div>
    )
  }

  // Format data for chart (order chronologically from oldest to newest)
  const chartData = [...history].reverse().map((r) => {
    const d = new Date(r.timestamp)
    return {
      time: d.toLocaleTimeString([], {
        hour12: false,
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
      }),
      temperature: r.battery_temperature,
      soc: r.soc,
      voltage: r.voltage,
      current: r.current,
      power: r.instantaneous_power_kw,
    }
  })

  return (
    <div className="card" style={{ minHeight: '380px' }}>
      <div className="card-header" style={{ marginBottom: '1.25rem', flexWrap: 'wrap', gap: '0.75rem' }}>
        <div style={{ display: 'flex', gap: '0.65rem', alignItems: 'center', flexWrap: 'wrap' }}>
          <span style={{ fontWeight: 800, fontSize: '1.05rem', color: 'var(--ink)' }}>
            Battery Pack Time-Series Telemetry
          </span>
          <span className="badge badge-green">
            ({history.length} samples)
          </span>
        </div>

        {/* View toggle tabs */}
        <div
          style={{
            display: 'flex',
            gap: '0.35rem',
            backgroundColor: 'var(--surface-deep)',
            borderRadius: '14px',
            padding: '4px',
            border: '1px solid var(--line)',
            flexWrap: 'wrap',
          }}
        >
          <button
            type="button"
            className={`btn ${view === 'thermal_soc' ? 'btn-active' : 'btn-outline'}`}
            style={{ minHeight: '40px', padding: '0.4rem 0.9rem', fontSize: '0.875rem', border: 'none' }}
            onClick={() => setView('thermal_soc')}
          >
            Thermal &amp; SOC
          </button>
          <button
            type="button"
            className={`btn ${view === 'electrical' ? 'btn-active' : 'btn-outline'}`}
            style={{ minHeight: '40px', padding: '0.4rem 0.9rem', fontSize: '0.875rem', border: 'none' }}
            onClick={() => setView('electrical')}
          >
            Voltage &amp; Current
          </button>
          <button
            type="button"
            className={`btn ${view === 'power' ? 'btn-active' : 'btn-outline'}`}
            style={{ minHeight: '40px', padding: '0.4rem 0.9rem', fontSize: '0.875rem', border: 'none' }}
            onClick={() => setView('power')}
          >
            Instantaneous Power
          </button>
        </div>
      </div>

      <div style={{ width: '100%', height: '300px' }}>
        <ResponsiveContainer width="100%" height="100%">
          {view === 'thermal_soc' ? (
            <LineChart data={chartData} margin={{ top: 10, right: 20, left: -10, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(56, 189, 248, 0.16)" vertical={false} />
              <XAxis dataKey="time" stroke="#94A3B8" tick={{ fontSize: 12, fill: '#94A3B8' }} />
              <YAxis yAxisId="left" stroke="#38BDF8" tick={{ fontSize: 12, fill: '#38BDF8' }} domain={['auto', 'auto']} unit="°C" />
              <YAxis yAxisId="right" orientation="right" stroke="#34D399" tick={{ fontSize: 12, fill: '#34D399' }} domain={[0, 100]} unit="%" />
              <Tooltip contentStyle={TOOLTIP_STYLE} />
              <Legend verticalAlign="top" height={36} wrapperStyle={{ fontSize: '0.875rem', color: '#F8FAFC' }} />
              <Line
                yAxisId="left"
                type="monotone"
                dataKey="temperature"
                name="Battery Temp (°C)"
                stroke="#38BDF8"
                strokeWidth={2.5}
                dot={false}
                activeDot={{ r: 5, strokeWidth: 2, stroke: '#0B1120' }}
              />
              <Line
                yAxisId="right"
                type="monotone"
                dataKey="soc"
                name="SOC (%)"
                stroke="#34D399"
                strokeWidth={2.5}
                dot={false}
                activeDot={{ r: 5, strokeWidth: 2, stroke: '#0B1120' }}
              />
            </LineChart>
          ) : view === 'electrical' ? (
            <LineChart data={chartData} margin={{ top: 10, right: 20, left: -10, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(56, 189, 248, 0.16)" vertical={false} />
              <XAxis dataKey="time" stroke="#94A3B8" tick={{ fontSize: 12, fill: '#94A3B8' }} />
              <YAxis yAxisId="left" stroke="#A78BFA" tick={{ fontSize: 12, fill: '#A78BFA' }} domain={['auto', 'auto']} unit="V" />
              <YAxis yAxisId="right" orientation="right" stroke="#FBBF24" tick={{ fontSize: 12, fill: '#FBBF24' }} domain={['auto', 'auto']} unit="A" />
              <Tooltip contentStyle={TOOLTIP_STYLE} />
              <Legend verticalAlign="top" height={36} wrapperStyle={{ fontSize: '0.875rem', color: '#F8FAFC' }} />
              <Line
                yAxisId="left"
                type="monotone"
                dataKey="voltage"
                name="Terminal Voltage (V)"
                stroke="#A78BFA"
                strokeWidth={2.5}
                dot={false}
                activeDot={{ r: 5, strokeWidth: 2, stroke: '#0B1120' }}
              />
              <Line
                yAxisId="right"
                type="monotone"
                dataKey="current"
                name="Pack Current (A)"
                stroke="#FBBF24"
                strokeWidth={2.5}
                dot={false}
                activeDot={{ r: 5, strokeWidth: 2, stroke: '#0B1120' }}
              />
            </LineChart>
          ) : (
            <LineChart data={chartData} margin={{ top: 10, right: 20, left: -10, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(56, 189, 248, 0.16)" vertical={false} />
              <XAxis dataKey="time" stroke="#94A3B8" tick={{ fontSize: 12, fill: '#94A3B8' }} />
              <YAxis stroke="#38BDF8" tick={{ fontSize: 12, fill: '#38BDF8' }} domain={['auto', 'auto']} unit="kW" />
              <Tooltip contentStyle={TOOLTIP_STYLE} />
              <Legend verticalAlign="top" height={36} wrapperStyle={{ fontSize: '0.875rem', color: '#F8FAFC' }} />
              <Line
                type="monotone"
                dataKey="power"
                name="Instantaneous Power (kW)"
                stroke="#38BDF8"
                strokeWidth={2.5}
                dot={false}
                activeDot={{ r: 5, strokeWidth: 2, stroke: '#0B1120' }}
              />
            </LineChart>
          )}
        </ResponsiveContainer>
      </div>
    </div>
  )
}
