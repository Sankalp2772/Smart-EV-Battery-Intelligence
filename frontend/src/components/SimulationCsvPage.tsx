import React, { useState } from 'react'
import { ChevronDown, ChevronUp, FileSpreadsheet } from 'lucide-react'
import {
  VehicleProfile,
  TelemetryRecord,
  PaginatedTelemetry,
  TemperatureForecast,
  EnergySummary,
  RangeEstimation,
  AnomalyScanResult,
  BatterySoHResponse,
  BmsPowerLimitResponse,
  CsvUploadResponse,
  SimulatorBurstResponse,
} from '../types/telemetry'
import { BatteryDetailsForm } from './BatteryDetailsForm'
import { CsvUploadCard } from './CsvUploadCard'
import { SimulatorControlCard } from './SimulatorControlCard'
import { AnalyticsResultsView } from './AnalyticsResultsView'

interface SimulationCsvPageProps {
  vehicleId: string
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
  onCsvSuccess: (res: CsvUploadResponse) => Promise<void>
  onBurstSuccess: (res: SimulatorBurstResponse) => Promise<void>
}

export const SimulationCsvPage: React.FC<SimulationCsvPageProps> = ({
  vehicleId,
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
  onCsvSuccess,
  onBurstSuccess,
}) => {
  const [showIntake, setShowIntake] = useState<boolean>(true)
  const [dataInputMode, setDataInputMode] = useState<'csv' | 'simulator'>('csv')

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }} aria-label="Simulation and CSV Analysis Page">
      {/* Page Hero Banner */}
      <section className="volt-poster-hero" style={{ paddingBottom: '1.5rem' }}>
        <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'flex-end', gap: '1rem' }}>
          <div>
            <span className="badge badge-blue" style={{ marginBottom: '0.65rem' }}>
              PAGE 1 · OFFLINE &amp; CSV SIMULATION
            </span>
            <h1 className="volt-poster-heading" style={{ fontSize: 'clamp(2rem, 4.4vw, 3.6rem)' }}>
              SIMULATION &amp; <span className="volt-poster-heading-accent">CSV LAB.</span>
            </h1>
            <p className="volt-poster-copy" style={{ marginTop: '0.65rem' }}>
              Enter your vehicle and battery specifications, upload a CSV drive log (or run a drive burst), and inspect future temperature, BMS power limit, and range predictions.
            </p>
          </div>

          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => setShowIntake((prev) => !prev)}
          >
            {showIntake ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
            <span>{showIntake ? 'Collapse Specs Form' : 'Edit Battery Details'}</span>
          </button>
        </div>
      </section>

      {/* Step 1: Battery & Vehicle Details Intake */}
      {showIntake && (
        <BatteryDetailsForm
          mode="simulation"
          currentVehicleId={vehicleId}
          selectedProfile={selectedProfile}
          profiles={profiles}
          onSelectExisting={onSelectVehicle}
          onSaved={async (saved) => {
            await onProfileSaved(saved)
          }}
        />
      )}

      {/* Step 2: CSV File Upload or Drive Cycle Simulation */}
      <div className="card" style={{ padding: '1.35rem 1.5rem' }}>
        <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: '0.85rem', marginBottom: '1rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem' }}>
            <FileSpreadsheet size={20} color="#38BDF8" />
            <span style={{ fontWeight: 800, fontSize: '1.05rem', textTransform: 'uppercase', color: 'var(--ink)' }}>
              Step 2: Load Telemetry Data (CSV File or Drive Simulator)
            </span>
          </div>

          <div className="nav-tabs" style={{ padding: '0.3rem' }}>
            <button
              type="button"
              className={`tab-btn ${dataInputMode === 'csv' ? 'active' : ''}`}
              style={{ padding: '0.5rem 1rem', fontSize: '0.875rem' }}
              onClick={() => setDataInputMode('csv')}
            >
              Upload CSV Log
            </button>
            <button
              type="button"
              className={`tab-btn ${dataInputMode === 'simulator' ? 'active' : ''}`}
              style={{ padding: '0.5rem 1rem', fontSize: '0.875rem' }}
              onClick={() => setDataInputMode('simulator')}
            >
              Run Drive Simulation
            </button>
          </div>
        </div>

        {dataInputMode === 'csv' ? (
          <CsvUploadCard
            currentVehicleId={vehicleId}
            profiles={profiles}
            onUploadSuccess={onCsvSuccess}
          />
        ) : (
          <SimulatorControlCard
            currentVehicleId={vehicleId}
            profiles={profiles}
            onBurstSuccess={onBurstSuccess}
          />
        )}
      </div>

      {/* Step 3: Predictions & Analytics Output */}
      <AnalyticsResultsView
        modeLabel="Simulation / CSV"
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
    </div>
  )
}
