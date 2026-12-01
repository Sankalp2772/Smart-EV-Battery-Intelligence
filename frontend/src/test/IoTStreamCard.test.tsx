import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { IoTStreamCard } from '../components/IoTStreamCard'
import { MQTTHealth, TelemetryRecord, VehicleProfile } from '../types/telemetry'

describe('IoTStreamCard Component', () => {
  const mockProfiles: VehicleProfile[] = [
    {
      id: '1',
      vehicle_id: 'ESP32-EV-001',
      display_name: 'ESP32 Hardware Pack',
      data_source_type: 'hardware',
      nominal_voltage_v: 51.8,
      battery_capacity_kwh: 2.5,
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
    },
    {
      id: '2',
      vehicle_id: 'EV-FIELD-001',
      display_name: 'Field Test Van',
      data_source_type: 'dataset',
      nominal_voltage_v: 60.0,
      battery_capacity_kwh: 5.4,
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
    },
  ]

  it('renders broker disconnected state and zero counts cleanly', () => {
    const mockMqtt: MQTTHealth = {
      enabled: true,
      connected: false,
      broker_host: 'localhost',
      broker_port: 1883,
      messages_received: 0,
      messages_ingested: 0,
      messages_failed: 0,
      queue_dropped: 0,
      reconnect_count: 0,
    }

    render(
      <IoTStreamCard
        mqttHealth={mockMqtt}
        currentVehicleId="ESP32-EV-001"
        profiles={mockProfiles}
        onSelectVehicle={vi.fn()}
        latestTelemetry={null}
      />
    )

    expect(screen.getByText(/REAL-TIME IoT HARDWARE & BMS STREAM/i)).toBeInTheDocument()
    expect(screen.getByText(/MQTT Broker Disconnected/i)).toBeInTheDocument()
    expect(screen.getByText('smart-ev/telemetry/ESP32-EV-001')).toBeInTheDocument()
    expect(screen.getByText(/No telemetry recorded yet for vehicle/i)).toBeInTheDocument()
  })

  it('renders live hardware telemetry with provenance, freshness, and message counts', () => {
    const mockMqtt: MQTTHealth = {
      enabled: true,
      connected: true,
      broker_host: '192.168.1.100',
      broker_port: 1883,
      messages_received: 142,
      messages_ingested: 140,
      messages_failed: 2,
      queue_dropped: 0,
      reconnect_count: 1,
    }

    const mockTelemetry: TelemetryRecord = {
      id: 'telem-1',
      vehicle_id: 'ESP32-EV-001',
      timestamp: new Date().toISOString(), // live fresh timestamp
      voltage: 51.6,
      current: -15.2, // charging
      instantaneous_power_kw: -0.78,
      battery_temperature: 28.5,
      soc: 76.5,
      speed: 0.0,
      data_source: 'physical_hardware',
      created_at: new Date().toISOString(),
    }

    render(
      <IoTStreamCard
        mqttHealth={mockMqtt}
        currentVehicleId="ESP32-EV-001"
        profiles={mockProfiles}
        onSelectVehicle={vi.fn()}
        latestTelemetry={mockTelemetry}
      />
    )

    expect(screen.getByText(/MQTT Broker Connected/i)).toBeInTheDocument()
    expect(screen.getByText(/Device Active/i)).toBeInTheDocument()
    expect(screen.getByText(/Provenance: physical_hardware/i)).toBeInTheDocument()
    expect(screen.getByText('51.6')).toBeInTheDocument() // Voltage
    expect(screen.getByText('-15.2')).toBeInTheDocument() // Current
    expect(screen.getByText('28.5')).toBeInTheDocument() // Temperature
    expect(screen.getByText('76.5')).toBeInTheDocument() // SOC
    expect(screen.getByText('142')).toBeInTheDocument()  // Messages received
    expect(screen.getByText('140')).toBeInTheDocument()  // Persisted
  })

  it('handles target vehicle selection callback', () => {
    const handleSelect = vi.fn()
    render(
      <IoTStreamCard
        mqttHealth={null}
        currentVehicleId="ESP32-EV-001"
        profiles={mockProfiles}
        onSelectVehicle={handleSelect}
        latestTelemetry={null}
      />
    )

    const select = screen.getByRole('combobox')
    fireEvent.change(select, { target: { value: 'EV-FIELD-001' } })
    expect(handleSelect).toHaveBeenCalledWith('EV-FIELD-001')
  })
})
