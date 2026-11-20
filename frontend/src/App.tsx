import React, { useState, useEffect, useCallback, useRef } from 'react'
import { Header } from './components/Header'
import { OverviewCards } from './components/OverviewCards'
import { BatteryMonitoringCharts } from './components/BatteryMonitoringCharts'
import { TemperatureForecastCard } from './components/TemperatureForecastCard'
import { EnergyRangeCard } from './components/EnergyRangeCard'
import { AnomalyAlertsCard } from './components/AnomalyAlertsCard'
import { HistoricalTable } from './components/HistoricalTable'
import { CsvUploadCard } from './components/CsvUploadCard'
import { SimulatorControlCard } from './components/SimulatorControlCard'
import { api, ApiError } from './services/api'
import {
  HealthStatus,
  TelemetryRecord,
  PaginatedTelemetry,
  TemperatureForecast,
  EnergySummary,
  RangeEstimation,
  AnomalyScanResult,
  VehicleProfile,
  CsvUploadResponse,
  SimulatorBurstResponse,
} from './types/telemetry'

export const App: React.FC = () => {
  const [vehicleId, setVehicleId] = useState<string>('EV-FIELD-001')
  const [profiles, setProfiles] = useState<VehicleProfile[]>([])
  const [selectedProfile, setSelectedProfile] = useState<VehicleProfile | null>(null)
  const [health, setHealth] = useState<HealthStatus | null>(null)
  const [latestTelemetry, setLatestTelemetry] = useState<TelemetryRecord | null>(null)
  const [historyData, setHistoryData] = useState<PaginatedTelemetry | null>(null)
  const [forecast, setForecast] = useState<TemperatureForecast | null>(null)
  const [forecastError, setForecastError] = useState<string | null>(null)
  const [energy, setEnergy] = useState<EnergySummary | null>(null)
  const [range, setRange] = useState<RangeEstimation | null>(null)
  const [anomalies, setAnomalies] = useState<AnomalyScanResult | null>(null)

  const [currentPage, setCurrentPage] = useState<number>(1)
  const [isLoading, setIsLoading] = useState<boolean>(false)
  const [isPolling, setIsPolling] = useState<boolean>(true)
  const [errorBanner, setErrorBanner] = useState<string | null>(null)
  const [activeTab, setActiveTab] = useState<'overview' | 'analytics' | 'history'>('overview')

  const isFetchingRef = useRef<boolean>(false)

  // Fetch health and profiles
  const fetchHealthAndProfiles = useCallback(async () => {
    try {
      const h = await api.getHealth()
      setHealth(h)
    } catch {
      setHealth(null)
    }

    try {
      const pList = await api.getProfiles()
      if (pList && Array.isArray(pList.items)) {
        setProfiles(pList.items)
      }
    } catch {
      // Continue working gracefully if profiles endpoint is unreachable
    }
  }, [])

  // Core data fetch for selected vehicle
  const fetchVehicleData = useCallback(async () => {
    if (isFetchingRef.current) return
    isFetchingRef.current = true
    setIsLoading(true)

    try {
      // 0. Fetch/match active profile for selected vehicle
      try {
        const prof = await api.getProfile(vehicleId)
        setSelectedProfile(prof)
      } catch {
        setSelectedProfile(null)
      }

      // 1. Fetch Latest Telemetry
      try {
        const latest = await api.getLatestTelemetry(vehicleId)
        setLatestTelemetry(latest)
        setErrorBanner(null)
      } catch (err: unknown) {
        if (err instanceof ApiError && err.status === 404) {
          setLatestTelemetry(null)
        } else {
          throw err
        }
      }

      // 2. Fetch Historical telemetry
      try {
        const hist = await api.getHistoricalTelemetry(vehicleId, currentPage, 50)
        setHistoryData(hist)
      } catch {
        setHistoryData(null)
      }

      // 3. Fetch Forecast
      try {
        const fc = await api.getTemperatureForecast(vehicleId, 5)
        setForecast(fc)
        setForecastError(null)
      } catch (err: unknown) {
        setForecast(null)
        setForecastError(err instanceof ApiError ? err.detail : 'Temperature forecast unavailable.')
      }

      // 4. Fetch Energy Summary
      try {
        const en = await api.getEnergySummary(vehicleId)
        setEnergy(en)
      } catch {
        setEnergy(null)
      }

      // 5. Fetch Range Estimation (let backend use vehicle profile capacity if available)
      try {
        const rng = await api.getRemainingRange(vehicleId)
        setRange(rng)
      } catch {
        setRange(null)
      }

      // 6. Fetch Anomaly Scan
      try {
        const anom = await api.getAnomalyScan(vehicleId)
        setAnomalies(anom)
      } catch {
        setAnomalies(null)
      }
    } catch (err: unknown) {
      const msg = err instanceof ApiError ? err.detail : 'Failed to connect to backend service.'
      setErrorBanner(msg)
    } finally {
      setIsLoading(false)
      isFetchingRef.current = false
    }
  }, [vehicleId, currentPage])

  // Initial load
  useEffect(() => {
    fetchHealthAndProfiles()
    fetchVehicleData()
  }, [fetchHealthAndProfiles, fetchVehicleData])

  // Polling loop
  useEffect(() => {
    if (!isPolling) return

    const pollInterval = Number(import.meta.env.VITE_POLL_INTERVAL_MS) || 4000
    const timer = setInterval(() => {
      fetchHealthAndProfiles()
      fetchVehicleData()
    }, pollInterval)

    return () => clearInterval(timer)
  }, [isPolling, fetchHealthAndProfiles, fetchVehicleData])

  return (
    <div className="app-container">
      {/* Top Header */}
      <Header
        vehicleId={vehicleId}
        onVehicleChange={(newId) => {
          setVehicleId(newId)
          setCurrentPage(1)
        }}
        health={health}
        isPolling={isPolling}
        onTogglePolling={() => setIsPolling((prev) => !prev)}
        onManualRefresh={() => {
          fetchHealthAndProfiles()
          fetchVehicleData()
        }}
        isLoading={isLoading}
        profiles={profiles}
        selectedProfile={selectedProfile}
      />

      {/* Error Banner */}
      {errorBanner && (
        <div className="error-banner" role="alert">
          <div>
            <strong>Backend Communication Notice:</strong> {errorBanner}
          </div>
          <button
            type="button"
            className="btn btn-outline"
            style={{ padding: '0.2rem 0.6rem', fontSize: '0.75rem', color: '#fff' }}
            onClick={() => {
              fetchHealthAndProfiles()
              fetchVehicleData()
            }}
          >
            Retry Connection
          </button>
        </div>
      )}

      {/* Data Source Layer: Simulator & CSV Upload */}
      <SimulatorControlCard
        currentVehicleId={vehicleId}
        profiles={profiles}
        onBurstSuccess={async (simRes: SimulatorBurstResponse) => {
          await fetchHealthAndProfiles()
          if (simRes.vehicle_id && simRes.vehicle_id !== vehicleId) {
            setVehicleId(simRes.vehicle_id)
            setCurrentPage(1)
          } else {
            fetchVehicleData()
          }
        }}
      />

      <CsvUploadCard
        currentVehicleId={vehicleId}
        profiles={profiles}
        onUploadSuccess={async (uploadRes: CsvUploadResponse) => {
          // Refresh available vehicle profiles list
          await fetchHealthAndProfiles()
          // Switch active vehicle to the imported target vehicle
          if (uploadRes.vehicle_id) {
            setVehicleId(uploadRes.vehicle_id)
            setCurrentPage(1)
          }
        }}
      />

      {/* Navigation Tabs */}
      <nav className="nav-tabs" aria-label="Dashboard Section Tabs">
        <button
          type="button"
          className={`tab-btn ${activeTab === 'overview' ? 'active' : ''}`}
          onClick={() => setActiveTab('overview')}
        >
          Telemetry Overview
        </button>
        <button
          type="button"
          className={`tab-btn ${activeTab === 'analytics' ? 'active' : ''}`}
          onClick={() => setActiveTab('analytics')}
        >
          ML Analytics & Diagnostics
        </button>
        <button
          type="button"
          className={`tab-btn ${activeTab === 'history' ? 'active' : ''}`}
          onClick={() => setActiveTab('history')}
        >
          Historical Records Table
        </button>
      </nav>

      {/* TAB 1: Overview */}
      {activeTab === 'overview' && (
        <>
          <OverviewCards telemetry={latestTelemetry} />
          <BatteryMonitoringCharts
            history={historyData?.items || []}
            isLoading={isLoading}
          />
          <div className="dashboard-grid-2">
            <EnergyRangeCard energy={energy} range={range} isLoading={isLoading} />
            <AnomalyAlertsCard scanResult={anomalies} isLoading={isLoading} />
          </div>
        </>
      )}

      {/* TAB 2: ML Analytics & Diagnostics */}
      {activeTab === 'analytics' && (
        <div className="dashboard-grid-2">
          <TemperatureForecastCard
            forecast={forecast}
            isLoading={isLoading}
            error={forecastError}
          />
          <EnergyRangeCard energy={energy} range={range} isLoading={isLoading} />
          <div style={{ gridColumn: '1 / -1' }}>
            <AnomalyAlertsCard scanResult={anomalies} isLoading={isLoading} />
          </div>
        </div>
      )}

      {/* TAB 3: Historical Records */}
      {activeTab === 'history' && (
        <HistoricalTable
          paginatedData={historyData}
          currentPage={currentPage}
          onPageChange={(page) => setCurrentPage(page)}
          isLoading={isLoading}
        />
      )}
    </div>
  )
}
