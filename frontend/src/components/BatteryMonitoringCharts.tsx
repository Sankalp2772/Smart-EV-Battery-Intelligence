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
        <p style={{ fontSize: '0.85rem' }}>
          No historical points available for this vehicle. Ensure the vehicle is emitting readings.
        </p>
      </div>
    )
  }

  // Format data for chart (order chronologically from oldest to newest)
  const chartData = [...history].reverse().map((r) => {
    const d = new Date(r.timestamp)
    return {
      time: d.toLocaleTimeString([], { hour12: false, hour: '2-digit', minute: '2-digit', second: '2-digit' }),
      temperature: r.battery_temperature,
      soc: r.soc,
      voltage: r.voltage,
      current: r.current,
      power: r.instantaneous_power_kw,
    }
  })

  return (
    <div className="card" style={{ minHeight: '380px' }}>
      <div className="card-header" style={{ marginBottom: '1rem', flexWrap: 'wrap', gap: '0.75rem' }}>
        <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
          <span style={{ fontWeight: 600, fontSize: '0.95rem', color: 'var(--text-primary)' }}>
            Battery Pack Time-Series Telemetry
          </span>
          <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
            ({history.length} samples)
          </span>
        </div>

        {/* View toggle tabs */}
        <div style={{ display: 'flex', gap: '0.25rem', backgroundColor: 'var(--bg-subtle)', borderRadius: '6px', padding: '2px' }}>
          <button
            type="button"
            className={`btn ${view === 'thermal_soc' ? 'btn-active' : 'btn-outline'}`}
            style={{ padding: '0.3rem 0.65rem', fontSize: '0.75rem' }}
            onClick={() => setView('thermal_soc')}
          >
            Thermal & SOC
          </button>
          <button
            type="button"
            className={`btn ${view === 'electrical' ? 'btn-active' : 'btn-outline'}`}
            style={{ padding: '0.3rem 0.65rem', fontSize: '0.75rem' }}
            onClick={() => setView('electrical')}
          >
            Voltage & Current
          </button>
          <button
            type="button"
            className={`btn ${view === 'power' ? 'btn-active' : 'btn-outline'}`}
            style={{ padding: '0.3rem 0.65rem', fontSize: '0.75rem' }}
            onClick={() => setView('power')}
          >
            Instantaneous Power
          </button>
        </div>
      </div>

      <div style={{ width: '100%', height: '300px' }}>
        <ResponsiveContainer width="100%" height="100%">
          {view === 'thermal_soc' ? (
            <LineChart data={chartData} margin={{ top: 10, right: 30, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#243250" />
              <XAxis dataKey="time" stroke="#64748b" tick={{ fontSize: 11 }} />
              <YAxis
                yAxisId="left"
                stroke="#38bdf8"
                tick={{ fontSize: 11 }}
                domain={['auto', 'auto']}
                unit="°C"
              />
              <YAxis
                yAxisId="right"
                orientation="right"
                stroke="#10b981"
                tick={{ fontSize: 11 }}
                domain={[0, 100]}
                unit="%"
              />
              <Tooltip
                contentStyle={{ backgroundColor: '#1e293b', borderColor: '#334155', color: '#f8fafc', fontSize: '12px' }}
              />
              <Legend wrapperStyle={{ fontSize: '12px' }} />
              <Line
                yAxisId="left"
                type="monotone"
                dataKey="temperature"
                name="Temperature (°C)"
                stroke="#38bdf8"
                dot={false}
                strokeWidth={2}
              />
              <Line
                yAxisId="right"
                type="monotone"
                dataKey="soc"
                name="State of Charge (%)"
                stroke="#10b981"
                dot={false}
                strokeWidth={2}
              />
            </LineChart>
          ) : view === 'electrical' ? (
            <LineChart data={chartData} margin={{ top: 10, right: 30, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#243250" />
              <XAxis dataKey="time" stroke="#64748b" tick={{ fontSize: 11 }} />
              <YAxis
                yAxisId="left"
                stroke="#f59e0b"
                tick={{ fontSize: 11 }}
                domain={['auto', 'auto']}
                unit="V"
              />
              <YAxis
                yAxisId="right"
                orientation="right"
                stroke="#a855f7"
                tick={{ fontSize: 11 }}
                domain={['auto', 'auto']}
                unit="A"
              />
              <Tooltip
                contentStyle={{ backgroundColor: '#1e293b', borderColor: '#334155', color: '#f8fafc', fontSize: '12px' }}
              />
              <Legend wrapperStyle={{ fontSize: '12px' }} />
              <Line
                yAxisId="left"
                type="monotone"
                dataKey="voltage"
                name="Voltage (V)"
                stroke="#f59e0b"
                dot={false}
                strokeWidth={2}
              />
              <Line
                yAxisId="right"
                type="monotone"
                dataKey="current"
                name="Current (A)"
                stroke="#a855f7"
                dot={false}
                strokeWidth={2}
              />
            </LineChart>
          ) : (
            <LineChart data={chartData} margin={{ top: 10, right: 30, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#243250" />
              <XAxis dataKey="time" stroke="#64748b" tick={{ fontSize: 11 }} />
              <YAxis
                stroke="#06b6d4"
                tick={{ fontSize: 11 }}
                domain={['auto', 'auto']}
                unit="kW"
              />
              <Tooltip
                contentStyle={{ backgroundColor: '#1e293b', borderColor: '#334155', color: '#f8fafc', fontSize: '12px' }}
              />
              <Legend wrapperStyle={{ fontSize: '12px' }} />
              <Line
                type="monotone"
                dataKey="power"
                name="Instantaneous Power (kW)"
                stroke="#06b6d4"
                dot={false}
                strokeWidth={2}
              />
            </LineChart>
          )}
        </ResponsiveContainer>
      </div>
    </div>
  )
}
