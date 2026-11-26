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
      <div className="card-header" style={{ marginBottom: '1.25rem', flexWrap: 'wrap', gap: '0.75rem' }}>
        <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
          <span style={{ fontWeight: 700, fontSize: '1rem', color: 'var(--text-primary)' }}>
            Battery Pack Time-Series Telemetry
          </span>
          <span className="badge" style={{ background: '#f1f5f9', color: 'var(--text-muted)', fontSize: '0.75rem' }}>
            ({history.length} samples)
          </span>
        </div>

        {/* View toggle tabs */}
        <div style={{ display: 'flex', gap: '0.35rem', backgroundColor: '#f1f5f9', borderRadius: '8px', padding: '3px', border: '1px solid var(--border-color)' }}>
          <button
            type="button"
            className={`btn ${view === 'thermal_soc' ? 'btn-active' : 'btn-outline'}`}
            style={{ padding: '0.35rem 0.75rem', fontSize: '0.775rem' }}
            onClick={() => setView('thermal_soc')}
          >
            Thermal & SOC
          </button>
          <button
            type="button"
            className={`btn ${view === 'electrical' ? 'btn-active' : 'btn-outline'}`}
            style={{ padding: '0.35rem 0.75rem', fontSize: '0.775rem' }}
            onClick={() => setView('electrical')}
          >
            Voltage & Current
          </button>
          <button
            type="button"
            className={`btn ${view === 'power' ? 'btn-active' : 'btn-outline'}`}
            style={{ padding: '0.35rem 0.75rem', fontSize: '0.775rem' }}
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
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
              <XAxis dataKey="time" stroke="#64748b" tick={{ fontSize: 11 }} />
              <YAxis yAxisId="left" stroke="#0284c7" tick={{ fontSize: 11 }} domain={['auto', 'auto']} unit="°C" />
              <YAxis yAxisId="right" orientation="right" stroke="#059669" tick={{ fontSize: 11 }} domain={[0, 100]} unit="%" />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#ffffff',
                  borderColor: '#e2e8f0',
                  color: '#0f172a',
                  borderRadius: '10px',
                  boxShadow: '0 4px 12px rgba(15, 23, 42, 0.08)',
                  fontSize: '0.8rem',
                }}
              />
              <Legend verticalAlign="top" height={36} wrapperStyle={{ fontSize: '0.8rem', color: '#475569' }} />
              <Line
                yAxisId="left"
                type="monotone"
                dataKey="temperature"
                name="Battery Temp (°C)"
                stroke="#0284c7"
                strokeWidth={2.5}
                dot={false}
                activeDot={{ r: 5, strokeWidth: 2, stroke: '#ffffff' }}
              />
              <Line
                yAxisId="right"
                type="monotone"
                dataKey="soc"
                name="SOC (%)"
                stroke="#059669"
                strokeWidth={2.5}
                dot={false}
                activeDot={{ r: 5, strokeWidth: 2, stroke: '#ffffff' }}
              />
            </LineChart>
          ) : view === 'electrical' ? (
            <LineChart data={chartData} margin={{ top: 10, right: 20, left: -10, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
              <XAxis dataKey="time" stroke="#64748b" tick={{ fontSize: 11 }} />
              <YAxis yAxisId="left" stroke="#7c3aed" tick={{ fontSize: 11 }} domain={['auto', 'auto']} unit="V" />
              <YAxis yAxisId="right" orientation="right" stroke="#d97706" tick={{ fontSize: 11 }} domain={['auto', 'auto']} unit="A" />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#ffffff',
                  borderColor: '#e2e8f0',
                  color: '#0f172a',
                  borderRadius: '10px',
                  boxShadow: '0 4px 12px rgba(15, 23, 42, 0.08)',
                  fontSize: '0.8rem',
                }}
              />
              <Legend verticalAlign="top" height={36} wrapperStyle={{ fontSize: '0.8rem', color: '#475569' }} />
              <Line
                yAxisId="left"
                type="monotone"
                dataKey="voltage"
                name="Terminal Voltage (V)"
                stroke="#7c3aed"
                strokeWidth={2.5}
                dot={false}
                activeDot={{ r: 5, strokeWidth: 2, stroke: '#ffffff' }}
              />
              <Line
                yAxisId="right"
                type="monotone"
                dataKey="current"
                name="Pack Current (A)"
                stroke="#d97706"
                strokeWidth={2.5}
                dot={false}
                activeDot={{ r: 5, strokeWidth: 2, stroke: '#ffffff' }}
              />
            </LineChart>
          ) : (
            <LineChart data={chartData} margin={{ top: 10, right: 20, left: -10, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
              <XAxis dataKey="time" stroke="#64748b" tick={{ fontSize: 11 }} />
              <YAxis stroke="#0284c7" tick={{ fontSize: 11 }} domain={['auto', 'auto']} unit="kW" />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#ffffff',
                  borderColor: '#e2e8f0',
                  color: '#0f172a',
                  borderRadius: '10px',
                  boxShadow: '0 4px 12px rgba(15, 23, 42, 0.08)',
                  fontSize: '0.8rem',
                }}
              />
              <Legend verticalAlign="top" height={36} wrapperStyle={{ fontSize: '0.8rem', color: '#475569' }} />
              <Line
                type="monotone"
                dataKey="power"
                name="Instantaneous Power (kW)"
                stroke="#0284c7"
                strokeWidth={2.5}
                dot={false}
                activeDot={{ r: 5, strokeWidth: 2, stroke: '#ffffff' }}
              />
            </LineChart>
          )}
        </ResponsiveContainer>
      </div>
    </div>
  )
}
