import React, { useState } from 'react'
import {
  TelemetryRecord,
  PaginatedTelemetry,
  TemperatureForecast,
  EnergySummary,
  RangeEstimation,
  AnomalyScanResult,
  BatterySoHResponse,
  BmsPowerLimitResponse,
  VehicleProfile,
} from '../types/telemetry'
import { OverviewCards } from './OverviewCards'
import { BatterySoHCard } from './BatterySoHCard'
import { BatteryMonitoringCharts } from './BatteryMonitoringCharts'
import { TemperatureForecastCard } from './TemperatureForecastCard'
import { EnergyRangeCard } from './EnergyRangeCard'
import { AnomalyAlertsCard } from './AnomalyAlertsCard'
import { HistoricalTable } from './HistoricalTable'
import { BmsPowerLimitCard } from './BmsPowerLimitCard'

interface AnalyticsResultsViewProps {
  modeLabel: string
  vehicleId: string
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
}

export const AnalyticsResultsView: React.FC<AnalyticsResultsViewProps> = ({
  modeLabel,
  vehicleId,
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
}) => {
  const [subTab, setSubTab] = useState<'predictions' | 'charts' | 'history'>('predictions')

  return (
    <section aria-label={`${modeLabel} Analytics Output`} style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      {/* Context Summary Bar */}
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          justifyContent: 'space-between',
          alignItems: 'center',
          gap: '0.75rem',
          padding: '1rem 1.35rem',
          backgroundColor: 'var(--surface)',
          border: '1px solid var(--line)',
          borderRadius: '16px',
        }}
      >
        <div>
          <span style={{ fontSize: '0.875rem', fontWeight: 800, textTransform: 'uppercase', color: 'var(--accent)' }}>
            {modeLabel} · Active Analysis Output
          </span>
          <div style={{ fontSize: '1rem', fontWeight: 700, color: 'var(--ink)', marginTop: '0.15rem' }}>
            {selectedProfile ? selectedProfile.display_name : vehicleId}{' '}
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.875rem', color: 'var(--muted)' }}>
              ({vehicleId})
            </span>
          </div>
        </div>

        {selectedProfile && (
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem' }}>
            {selectedProfile.battery_pack_name && (
              <span className="badge badge-blue">{selectedProfile.battery_pack_name}</span>
            )}
            {selectedProfile.nominal_voltage_v && (
              <span className="badge badge-green">{selectedProfile.nominal_voltage_v}V</span>
            )}
            {selectedProfile.battery_capacity_kwh && (
              <span className="badge badge-purple">{selectedProfile.battery_capacity_kwh} kWh</span>
            )}
            {selectedProfile.temperature_warning_c && (
              <span className="badge badge-yellow">Temp Limit: {selectedProfile.temperature_warning_c}°C</span>
            )}
          </div>
        )}
      </div>

      {/* Main Expected Outputs Trio: Future Temp Prediction + BMS Power Limit + Real-Time Range */}
      <div className="analytics-grid" aria-label="Core Predictions">
        <TemperatureForecastCard
          forecast={forecast}
          isLoading={isLoading}
          error={forecastError}
        />
        <BmsPowerLimitCard
          powerLimit={bmsPowerLimit}
          isLoading={isLoading}
          error={bmsPowerLimitError}
        />
        <EnergyRangeCard energy={energy} range={range} isLoading={isLoading} />
      </div>

      {/* Section Sub-Tabs for Basic Analytics, Charts, and Historical Table */}
      <nav className="nav-tabs" aria-label="Analytics Details Tabs">
        <button
          type="button"
          className={`tab-btn ${subTab === 'predictions' ? 'active' : ''}`}
          onClick={() => setSubTab('predictions')}
        >
          Basic Analytics &amp; Safety
        </button>
        <button
          type="button"
          className={`tab-btn ${subTab === 'charts' ? 'active' : ''}`}
          onClick={() => setSubTab('charts')}
        >
          Telemetry Charts &amp; SoH
        </button>
        <button
          type="button"
          className={`tab-btn ${subTab === 'history' ? 'active' : ''}`}
          onClick={() => setSubTab('history')}
        >
          Historical Records Table
        </button>
      </nav>

      {subTab === 'predictions' && (
        <>
          <OverviewCards telemetry={latestTelemetry} />
          <div className="dashboard-grid-2">
            <BatterySoHCard soh={soh} isLoading={isLoading} />
            <AnomalyAlertsCard scanResult={anomalies} isLoading={isLoading} />
          </div>
        </>
      )}

      {subTab === 'charts' && (
        <>
          <BatteryMonitoringCharts
            history={historyData?.items || []}
            isLoading={isLoading}
          />
          <BatterySoHCard soh={soh} isLoading={isLoading} />
        </>
      )}

      {subTab === 'history' && (
        <HistoricalTable
          paginatedData={historyData}
          currentPage={currentPage}
          onPageChange={onPageChange}
          isLoading={isLoading}
        />
      )}
    </section>
  )
}
