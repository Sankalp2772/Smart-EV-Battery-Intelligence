import React, { useState } from 'react'
import { Radio, Edit3, CheckCircle2 } from 'lucide-react'
import {
  VehicleProfile,
  HealthStatus,
  TelemetryRecord,
  PaginatedTelemetry,
  TemperatureForecast,
  EnergySummary,
  RangeEstimation,
  AnomalyScanResult,
  BatterySoHResponse,
  BmsPowerLimitResponse,
} from '../types/telemetry'
import { BatteryDetailsForm } from './BatteryDetailsForm'
import { IoTStreamCard } from './IoTStreamCard'
import { AnalyticsResultsView } from './AnalyticsResultsView'

interface LiveIntegrationPageProps {
  vehicleId: string
  health: HealthStatus | null
  profiles: VehicleProfile[]
  selectedProfile: VehicleProfile | null
  latestTelemetry: TelemetryRecord | null
  historyData: PaginatedTelemetry | null
  forecast: TemperatureForecast | null
  forecastError: string | null
  bmsPowerLimit: BmsPowerLimitResponse | null
  bmsPowerLimitError: string | null
  energy: EnergySummary | null
  range: RangeEstimation | null
  anomalies: AnomalyScanResult | null
  soh: BatterySoHResponse | null
  currentPage: number
  onPageChange: (page: number) => void
  isLoading: boolean
  onSelectVehicle: (vehicleId: string) => void
  onProfileSaved: (savedProfile: VehicleProfile) => Promise<void>
}

export const LiveIntegrationPage: React.FC<LiveIntegrationPageProps> = ({
  vehicleId,
  health,
  profiles,
  selectedProfile,
  latestTelemetry,
  historyData,
  forecast,
  forecastError,
  bmsPowerLimit,
  bmsPowerLimitError,
  energy,
  range,
  anomalies,
  soh,
  currentPage,
  onPageChange,
  isLoading,
  onSelectVehicle,
  onProfileSaved,
}) => {
  const [intakeConfirmed, setIntakeConfirmed] = useState<boolean>(false)
  const [showEditForm, setShowEditForm] = useState<boolean>(true)

  const handleSaved = async (saved: VehicleProfile) => {
    await onProfileSaved(saved)
    setIntakeConfirmed(true)
    setShowEditForm(false)
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }} aria-label="Live Hardware Integration Page">
      {/* Live Integration Hero */}
      <section className="volt-poster-hero" style={{ paddingBottom: '1.5rem' }}>
        <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'flex-end', gap: '1rem' }}>
          <div>
            <span className="badge badge-green" style={{ marginBottom: '0.65rem' }}>
              <Radio size={14} /> PAGE 2 · LIVE HARDWARE &amp; MQTT STREAM
            </span>
            <h1 className="volt-poster-heading" style={{ fontSize: 'clamp(2rem, 4.4vw, 3.6rem)' }}>
              LIVE VEHICLE <span className="volt-poster-heading-accent">INTEGRATION.</span>
            </h1>
            <p className="volt-poster-copy" style={{ marginTop: '0.65rem' }}>
              First enter your live EV battery specifications (vehicle name, W, V, config, capacity, and thermal limits), then monitor real-time MQTT telemetry, temperature prediction, BMS power limit, and driving range.
            </p>
          </div>

          {!showEditForm && (
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setShowEditForm(true)}
            >
              <Edit3 size={16} />
              <span>Edit Battery Specs</span>
            </button>
          )}
        </div>
      </section>

      {/* Step 1: First Details Intake */}
      {showEditForm ? (
        <BatteryDetailsForm
          mode="live"
          currentVehicleId={vehicleId}
          selectedProfile={selectedProfile}
          profiles={profiles}
          onSelectExisting={onSelectVehicle}
          onSaved={handleSaved}
        />
      ) : (
        <div
          className="alert-banner alert-success"
          style={{ justifyContent: 'space-between', flexWrap: 'wrap' }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
            <CheckCircle2 size={18} color="#34D399" />
            <span>
              <strong>Live Specs Active:</strong> {selectedProfile?.display_name || vehicleId} ·{' '}
              {selectedProfile?.battery_pack_name || 'Custom Pack'} ·{' '}
              {selectedProfile?.nominal_voltage_v ?? '--'}V ·{' '}
              {selectedProfile?.battery_capacity_kwh ?? '--'} kWh · Temp Limit:{' '}
              {selectedProfile?.temperature_warning_c ?? 50}°C
            </span>
          </div>
          <button
            type="button"
            className="btn btn-outline"
            style={{ minHeight: '38px', padding: '0.35rem 0.85rem', fontSize: '0.875rem' }}
            onClick={() => setShowEditForm(true)}
          >
            Update Specs
          </button>
        </div>
      )}

      {/* Step 2: Live MQTT Stream & Connection Monitor */}
      <IoTStreamCard
        mqttHealth={health?.mqtt}
        currentVehicleId={vehicleId}
        profiles={profiles}
        onSelectVehicle={onSelectVehicle}
        latestTelemetry={latestTelemetry}
        isLoading={isLoading}
      />

      {/* Step 3: Real-Time Predictions & Live Analytics */}
      {!intakeConfirmed && !latestTelemetry ? (
        <div className="card empty-state" style={{ padding: '2.5rem 1.5rem' }}>
          <p className="empty-state-title">Save Battery Details &amp; Connect Hardware</p>
          <p style={{ fontSize: '0.9375rem', color: 'var(--muted)', maxWidth: '58ch' }}>
            Confirm your vehicle name, wattage (W), voltage (V), battery configuration, and capacity above. Once live telemetry arrives on{' '}
            <code style={{ color: 'var(--accent)', fontFamily: 'var(--font-mono)' }}>
              smart-ev/telemetry/{vehicleId}
            </code>
            , real-time temperature prediction, BMS safe power limit, and range analytics will update automatically.
          </p>
        </div>
      ) : (
        <AnalyticsResultsView
          modeLabel="Live Integration"
          vehicleId={vehicleId}
          selectedProfile={selectedProfile}
          latestTelemetry={latestTelemetry}
          historyData={historyData}
          forecast={forecast}
          forecastError={forecastError}
          bmsPowerLimit={bmsPowerLimit}
          bmsPowerLimitError={bmsPowerLimitError}
          energy={energy}
          range={range}
          anomalies={anomalies}
          soh={soh}
          currentPage={currentPage}
          onPageChange={onPageChange}
          isLoading={isLoading}
        />
      )}
    </div>
  )
}
