import React from 'react'
import { MQTTHealth, VehicleProfile, TelemetryRecord } from '../types/telemetry'

interface IoTStreamCardProps {
  mqttHealth?: MQTTHealth | null
  currentVehicleId: string
  profiles: VehicleProfile[]
  onSelectVehicle: (vehicleId: string) => void
  latestTelemetry?: TelemetryRecord | null
  isLoading?: boolean
}

export const IoTStreamCard: React.FC<IoTStreamCardProps> = ({
  mqttHealth,
  currentVehicleId,
  profiles,
  onSelectVehicle,
  latestTelemetry,
  isLoading = false,
}) => {
  const isMqttEnabled = mqttHealth?.enabled ?? false
  const isBrokerConnected = mqttHealth?.connected ?? false

  // Provenance check based directly on backend TelemetryRecord.data_source
  const dataSource = latestTelemetry?.data_source ?? 'NO_DATA'
  const isHardwareProvenance =
    dataSource === 'physical_hardware' ||
    dataSource === 'bench_test' ||
    dataSource === 'esp32_mqtt'

  // Freshness calculation (Difference between now and latestTelemetry.timestamp)
  let freshnessSeconds: number | null = null
  let freshnessLabel = 'No telemetry'
  let isStale = false

  if (latestTelemetry?.timestamp) {
    const recordTime = new Date(latestTelemetry.timestamp).getTime()
    const nowTime = Date.now()
    if (!isNaN(recordTime)) {
      freshnessSeconds = Math.max(0, Math.floor((nowTime - recordTime) / 1000))
      if (freshnessSeconds < 5) {
        freshnessLabel = 'Live (< 5s ago)'
      } else if (freshnessSeconds < 60) {
        freshnessLabel = `${freshnessSeconds}s ago`
      } else if (freshnessSeconds < 3600) {
        const mins = Math.floor(freshnessSeconds / 60)
        freshnessLabel = `${mins}m ago`
        isStale = true
      } else {
        const hours = Math.floor(freshnessSeconds / 3600)
        freshnessLabel = `${hours}h ago`
        isStale = true
      }
    }
  }

  const isDeviceActive = freshnessSeconds !== null && freshnessSeconds <= 15

  const formatTimestamp = (iso?: string | null) => {
    if (!iso) return '—'
    try {
      const d = new Date(iso)
      return isNaN(d.getTime()) ? iso : d.toLocaleTimeString()
    } catch {
      return iso
    }
  }

  return (
    <div className="card" style={{ padding: '1.5rem' }}>
      {/* 1. Header Bar: Broker Status & Hardware Provenance */}
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '0.75rem',
          paddingBottom: '0.85rem',
          borderBottom: '1px solid var(--line)',
          marginBottom: '0.95rem',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <div
            style={{
              width: '40px',
              height: '40px',
              borderRadius: '12px',
              backgroundColor: 'var(--surface-deep)',
              border: '1px solid var(--line)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: isBrokerConnected ? '#34D399' : '#FBBF24',
            }}
          >
            <svg style={{ width: '20px', height: '20px' }} fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M8.111 16.404a5.5 5.5 0 017.778 0M12 20h.01m-7.08-7.071c3.904-3.905 10.236-3.905 14.141 0M1.394 9.393c5.857-5.857 15.355-5.857 21.213 0"
              />
            </svg>
          </div>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.55rem', flexWrap: 'wrap' }}>
              <h3 style={{ fontSize: '1.05rem', fontWeight: 800, textTransform: 'uppercase', color: 'var(--ink)', margin: 0 }}>
                REAL-TIME IoT HARDWARE &amp; BMS STREAM
              </h3>

              {/* Broker Connectivity Badge */}
              <span
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '0.4rem',
                  padding: '0.2rem 0.6rem',
                  borderRadius: '8px',
                  fontFamily: 'var(--font-mono)',
                  fontSize: '0.875rem',
                  fontWeight: 500,
                  backgroundColor: !isMqttEnabled ? 'var(--surface-deep)' : isBrokerConnected ? 'var(--tint-green)' : 'var(--tint-rose)',
                  color: !isMqttEnabled ? 'var(--muted)' : isBrokerConnected ? '#34D399' : '#FB7185',
                  border: `1px solid ${!isMqttEnabled ? 'var(--line)' : isBrokerConnected ? 'rgba(52, 211, 153, 0.45)' : 'rgba(251, 113, 133, 0.45)'}`,
                }}
              >
                <span
                  style={{
                    width: '7px',
                    height: '7px',
                    borderRadius: '2px',
                    backgroundColor: !isMqttEnabled ? 'var(--muted)' : isBrokerConnected ? '#34D399' : '#FB7185',
                  }}
                />
                {!isMqttEnabled
                  ? 'MQTT Ingestion Disabled'
                  : isBrokerConnected
                  ? 'MQTT Broker Connected'
                  : 'MQTT Broker Disconnected'}
              </span>

              {/* Edge Device Activity Badge */}
              <span
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '0.4rem',
                  padding: '0.2rem 0.6rem',
                  borderRadius: '8px',
                  fontFamily: 'var(--font-mono)',
                  fontSize: '0.875rem',
                  fontWeight: 500,
                  backgroundColor: isDeviceActive ? 'var(--tint-blue)' : isStale ? 'var(--tint-yellow)' : 'var(--surface-deep)',
                  color: isDeviceActive ? '#38BDF8' : isStale ? '#FBBF24' : 'var(--muted)',
                  border: `1px solid ${isDeviceActive ? 'rgba(56, 189, 248, 0.45)' : isStale ? 'rgba(251, 191, 36, 0.45)' : 'var(--line)'}`,
                }}
              >
                <span
                  style={{
                    width: '7px',
                    height: '7px',
                    borderRadius: '2px',
                    backgroundColor: isDeviceActive ? '#38BDF8' : isStale ? '#FBBF24' : 'var(--muted)',
                  }}
                />
                {isDeviceActive ? 'Device Active' : isStale ? 'Data Stale' : 'Device Idle / Standby'}
              </span>
            </div>
            <p style={{ fontSize: '0.875rem', color: 'var(--muted)', margin: '0.2rem 0 0 0' }}>
              High-frequency telemetry stream from physical ESP32 edge microcontroller or BMS gateway
            </p>
          </div>
        </div>

        {/* Source Provenance Tag */}
        <span
          style={{
            fontSize: '0.875rem',
            fontFamily: 'var(--font-mono)',
            padding: '0.25rem 0.65rem',
            borderRadius: '8px',
            backgroundColor: isHardwareProvenance ? 'var(--tint-green)' : 'var(--surface-deep)',
            color: isHardwareProvenance ? '#34D399' : 'var(--ink)',
            border: '1px solid var(--line)',
            fontWeight: 500,
          }}
        >
          Provenance: {dataSource}
        </span>
      </div>

      {/* 2. Target Vehicle Selector & MQTT Topic Display */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
          gap: '0.85rem',
          alignItems: 'center',
          backgroundColor: 'var(--surface-deep)',
          padding: '0.95rem 1.1rem',
          borderRadius: '14px',
          border: '1px solid var(--line)',
          marginBottom: '0.95rem',
        }}
      >
        <div>
          <label style={{ display: 'block', fontSize: '0.875rem', fontWeight: 600, color: 'var(--muted)', marginBottom: '0.3rem' }}>
            Listen to Target Hardware Device / Vehicle:
          </label>
          <select
            className="input-select"
            value={currentVehicleId}
            onChange={(e) => onSelectVehicle(e.target.value)}
            style={{ width: '100%' }}
          >
            <option value="ESP32-EV-001">
              ESP32 Hardware Node (48V Pack) (ESP32-EV-001)
            </option>
            {profiles
              .filter((p) => p.vehicle_id !== 'ESP32-EV-001')
              .map((p) => (
                <option key={p.vehicle_id} value={p.vehicle_id}>
                  {p.display_name} ({p.vehicle_id})
                </option>
              ))}
            {currentVehicleId !== 'ESP32-EV-001' &&
              !profiles.some((p) => p.vehicle_id === currentVehicleId) && (
                <option value={currentVehicleId}>{currentVehicleId} (Custom / Active)</option>
              )}
          </select>
        </div>

        <div>
          <label style={{ display: 'block', fontSize: '0.875rem', fontWeight: 600, color: 'var(--muted)', marginBottom: '0.3rem' }}>
            Broker Subscription Topic:
          </label>
          <div
            style={{
              padding: '0.6rem 0.85rem',
              borderRadius: '14px',
              backgroundColor: 'var(--paper)',
              border: '1px solid var(--line)',
              fontFamily: 'var(--font-mono)',
              fontSize: '0.9375rem',
              color: '#38BDF8',
            }}
          >
            smart-ev/telemetry/{currentVehicleId}
          </div>
        </div>

        <div>
          <label style={{ display: 'block', fontSize: '0.875rem', fontWeight: 600, color: 'var(--muted)', marginBottom: '0.3rem' }}>
            Edge Protocol &amp; Port:
          </label>
          <div style={{ fontSize: '0.875rem', fontFamily: 'var(--font-mono)', color: 'var(--muted)' }}>
            Broker: <strong style={{ color: 'var(--ink)' }}>{mqttHealth?.broker_host ?? 'localhost'}:{mqttHealth?.broker_port ?? 1883}</strong> | Port: 1883 (TCP)
          </div>
        </div>
      </div>

      {/* 3. Live Telemetry Metrics & Data Freshness Bar */}
      {latestTelemetry ? (
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))',
            gap: '0.65rem',
            marginBottom: '0.85rem',
          }}
        >
          <div style={{ padding: '0.75rem 0.9rem', borderRadius: '14px', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)' }}>
            <span style={{ fontSize: '0.875rem', fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase' }}>
              Terminal Voltage
            </span>
            <div style={{ marginTop: '0.25rem' }}>
              <span style={{ fontSize: '1.25rem', fontWeight: 500, fontFamily: 'var(--font-mono)', color: 'var(--ink)' }}>
                {latestTelemetry.voltage.toFixed(1)}
              </span>
              <span style={{ fontSize: '0.875rem', fontFamily: 'var(--font-mono)', color: 'var(--muted)', marginLeft: '0.25rem' }}>V</span>
            </div>
          </div>

          <div style={{ padding: '0.75rem 0.9rem', borderRadius: '14px', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)' }}>
            <span style={{ fontSize: '0.875rem', fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase' }}>
              Pack Current
            </span>
            <div style={{ marginTop: '0.25rem' }}>
              <span
                style={{
                  fontSize: '1.25rem',
                  fontWeight: 500,
                  fontFamily: 'var(--font-mono)',
                  color: latestTelemetry.current > 0 ? '#FBBF24' : latestTelemetry.current < 0 ? '#34D399' : 'var(--ink)',
                }}
              >
                {latestTelemetry.current > 0 ? `+${latestTelemetry.current.toFixed(1)}` : latestTelemetry.current.toFixed(1)}
              </span>
              <span style={{ fontSize: '0.875rem', fontFamily: 'var(--font-mono)', color: 'var(--muted)', marginLeft: '0.25rem' }}>A</span>
            </div>
          </div>

          <div style={{ padding: '0.75rem 0.9rem', borderRadius: '14px', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)' }}>
            <span style={{ fontSize: '0.875rem', fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase' }}>
              Pack Temperature
            </span>
            <div style={{ marginTop: '0.25rem' }}>
              <span
                style={{
                  fontSize: '1.25rem',
                  fontWeight: 500,
                  fontFamily: 'var(--font-mono)',
                  color: latestTelemetry.battery_temperature > 50 ? '#FB7185' : 'var(--ink)',
                }}
              >
                {latestTelemetry.battery_temperature.toFixed(1)}
              </span>
              <span style={{ fontSize: '0.875rem', fontFamily: 'var(--font-mono)', color: 'var(--muted)', marginLeft: '0.25rem' }}>°C</span>
            </div>
          </div>

          <div style={{ padding: '0.75rem 0.9rem', borderRadius: '14px', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)' }}>
            <span style={{ fontSize: '0.875rem', fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase' }}>
              State of Charge
            </span>
            <div style={{ marginTop: '0.25rem' }}>
              <span style={{ fontSize: '1.25rem', fontWeight: 500, fontFamily: 'var(--font-mono)', color: '#34D399' }}>
                {latestTelemetry.soc.toFixed(1)}
              </span>
              <span style={{ fontSize: '0.875rem', fontFamily: 'var(--font-mono)', color: 'var(--muted)', marginLeft: '0.25rem' }}>%</span>
            </div>
          </div>

          <div style={{ padding: '0.75rem 0.9rem', borderRadius: '14px', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)' }}>
            <span style={{ fontSize: '0.875rem', fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase' }}>
              Data Freshness
            </span>
            <div style={{ marginTop: '0.25rem' }}>
              <span style={{ fontSize: '0.9375rem', fontWeight: 500, fontFamily: 'var(--font-mono)', color: isStale ? '#FBBF24' : 'var(--ink)' }}>
                {freshnessLabel}
              </span>
              <span style={{ fontSize: '0.875rem', fontFamily: 'var(--font-mono)', color: 'var(--muted)', display: 'block' }}>
                Time: {formatTimestamp(latestTelemetry.timestamp)}
              </span>
            </div>
          </div>
        </div>
      ) : (
        <div
          style={{
            padding: '1.1rem',
            textAlign: 'center',
            backgroundColor: 'var(--surface-deep)',
            borderRadius: '14px',
            border: '1px dashed var(--line)',
            marginBottom: '0.85rem',
            color: 'var(--muted)',
            fontSize: '0.9375rem',
          }}
        >
          {isLoading ? (
            <span>Fetching live telemetry stream...</span>
          ) : (
            <span>
              No telemetry recorded yet for vehicle <strong style={{ color: 'var(--ink)' }}>{currentVehicleId}</strong>. Power on ESP32 or transmit MQTT telemetry to start streaming.
            </span>
          )}
        </div>
      )}

      {/* 4. MQTT Ingestion Queue & Diagnostic Counters Footer */}
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '0.65rem',
          fontSize: '0.875rem',
          fontFamily: 'var(--font-mono)',
          color: 'var(--muted)',
          paddingTop: '0.65rem',
          borderTop: '1px solid var(--border-subtle)',
        }}
      >
        <div style={{ display: 'flex', gap: '1.15rem', flexWrap: 'wrap' }}>
          <span>
            Messages Received: <strong style={{ color: 'var(--ink)' }}>{mqttHealth?.messages_received ?? 0}</strong>
          </span>
          <span>
            Persisted: <strong style={{ color: '#34D399' }}>{mqttHealth?.messages_ingested ?? 0}</strong>
          </span>
          <span>
            Rejected/Failed: <strong style={{ color: (mqttHealth?.messages_failed ?? 0) > 0 ? '#FB7185' : 'var(--ink)' }}>{mqttHealth?.messages_failed ?? 0}</strong>
          </span>
          <span>
            Dropped (Queue): <strong style={{ color: (mqttHealth?.queue_dropped ?? 0) > 0 ? '#FB7185' : 'var(--ink)' }}>{mqttHealth?.queue_dropped ?? 0}</strong>
          </span>
          <span>
            Reconnects: <strong style={{ color: 'var(--ink)' }}>{mqttHealth?.reconnect_count ?? 0}</strong>
          </span>
        </div>

        <span>
          Polling: <strong style={{ color: '#38BDF8' }}>2s auto-refresh</strong>
        </span>
      </div>
    </div>
  )
}
