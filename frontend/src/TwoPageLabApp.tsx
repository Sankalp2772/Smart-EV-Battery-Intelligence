import React, { useState, useEffect, useCallback, useRef } from 'react'
import { Header, AppPageMode } from './components/Header'
import { SimulationCsvPage } from './components/SimulationCsvPage'
import { LiveIntegrationPage } from './components/LiveIntegrationPage'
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
  BatterySoHResponse,
  BmsPowerLimitResponse,
} from './types/telemetry'

export const TwoPageLabApp: React.FC = () => {
  const [activePage, setActivePage] = useState<AppPageMode>('simulation')
  const [simVehicleId, setSimVehicleId] = useState<string>('EV-FIELD-001')
  const [liveVehicleId, setLiveVehicleId] = useState<string>('ESP32-EV-001')

  const vehicleId = activePage === 'simulation' ? simVehicleId : liveVehicleId

  const setVehicleIdForActivePage = useCallback(
    (newId: string) => {
      if (activePage === 'simulation') {
        setSimVehicleId(newId)
      } else {
        setLiveVehicleId(newId)
      }
      setCurrentPage(1)
    },
    [activePage]
  )

  const [profiles, setProfiles] = useState<VehicleProfile[]>([])
  const [selectedProfile, setSelectedProfile] = useState<VehicleProfile | null>(null)
  const [health, setHealth] = useState<HealthStatus | null>(null)
  const [latestTelemetry, setLatestTelemetry] = useState<TelemetryRecord | null>(null)
  const [historyData, setHistoryData] = useState<PaginatedTelemetry | null>(null)
  const [forecast, setForecast] = useState<TemperatureForecast | null>(null)
  const [forecastError, setForecastError] = useState<string | null>(null)
  const [bmsPowerLimit, setBmsPowerLimit] = useState<BmsPowerLimitResponse | null>(null)
  const [bmsPowerLimitError, setBmsPowerLimitError] = useState<string | null>(null)
  const [energy, setEnergy] = useState<EnergySummary | null>(null)
  const [range, setRange] = useState<RangeEstimation | null>(null)
  const [anomalies, setAnomalies] = useState<AnomalyScanResult | null>(null)
  const [soh, setSoh] = useState<BatterySoHResponse | null>(null)

  const [currentPage, setCurrentPage] = useState<number>(1)
  const [isLoading, setIsLoading] = useState<boolean>(false)
  const [isPolling, setIsPolling] = useState<boolean>(true)
  const [errorBanner, setErrorBanner] = useState<string | null>(null)

  const isFetchingRef = useRef<boolean>(false)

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
      // Continue gracefully
    }
  }, [])

  const fetchVehicleData = useCallback(async () => {
    if (isFetchingRef.current) return
    isFetchingRef.current = true
    setIsLoading(true)

    try {
      try {
        const prof = await api.getProfile(vehicleId)
        setSelectedProfile(prof)
      } catch {
        setSelectedProfile(null)
      }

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

      try {
        const hist = await api.getHistoricalTelemetry(vehicleId, currentPage, 50)
        setHistoryData(hist)
      } catch {
        setHistoryData(null)
      }

      try {
        const fc = await api.getTemperatureForecast(vehicleId, 5)
        setForecast(fc)
        setForecastError(null)
      } catch (err: unknown) {
        setForecast(null)
        setForecastError(err instanceof ApiError ? err.detail : 'Temperature forecast unavailable.')
      }

      try {
        const pLimit = await api.getBmsPowerLimit(vehicleId)
        setBmsPowerLimit(pLimit)
        setBmsPowerLimitError(null)
      } catch (err: unknown) {
        setBmsPowerLimit(null)
        setBmsPowerLimitError(
          err instanceof ApiError ? err.detail : 'BMS power limit prediction unavailable.'
        )
      }

      try {
        const en = await api.getEnergySummary(vehicleId)
        setEnergy(en)
      } catch {
        setEnergy(null)
      }

      try {
        const rng = await api.getRemainingRange(vehicleId)
        setRange(rng)
      } catch {
        setRange(null)
      }

      try {
        const anom = await api.getAnomalyScan(vehicleId)
        setAnomalies(anom)
      } catch {
        setAnomalies(null)
      }

      try {
        const sohData = await api.getBatterySoH(vehicleId)
        setSoh(sohData)
      } catch {
        setSoh(null)
      }
    } catch (err: unknown) {
      const msg = err instanceof ApiError ? err.detail : 'Failed to connect to backend service.'
      setErrorBanner(msg)
    } finally {
      setIsLoading(false)
      isFetchingRef.current = false
    }
  }, [vehicleId, currentPage])

  useEffect(() => {
    fetchHealthAndProfiles()
    fetchVehicleData()
  }, [fetchHealthAndProfiles, fetchVehicleData])

  useEffect(() => {
    if (!isPolling) return

    const pollInterval =
      activePage === 'live'
        ? 2500
        : Number(import.meta.env.VITE_POLL_INTERVAL_MS) || 4000
    const timer = setInterval(() => {
      fetchHealthAndProfiles()
      fetchVehicleData()
    }, pollInterval)

    return () => clearInterval(timer)
  }, [isPolling, activePage, fetchHealthAndProfiles, fetchVehicleData])

  const handleProfileSaved = async (savedProfile: VehicleProfile) => {
    await fetchHealthAndProfiles()
    setSelectedProfile(savedProfile)
    if (savedProfile.vehicle_id !== vehicleId) {
      setVehicleIdForActivePage(savedProfile.vehicle_id)
    } else {
      await fetchVehicleData()
    }
  }

  return (
    <div className="app-container">
      <Header
        vehicleId={vehicleId}
        onVehicleChange={setVehicleIdForActivePage}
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
        activePage={activePage}
        onPageChange={(page) => {
          setActivePage(page)
          setCurrentPage(1)
        }}
      />

      {errorBanner && (
        <div className="error-banner" role="alert">
          <div>
            <strong>Backend Communication Notice:</strong> {errorBanner}
          </div>
          <button
            type="button"
            className="btn btn-secondary"
            style={{ minHeight: '42px', padding: '0.4rem 1rem', fontSize: '0.875rem' }}
            onClick={() => {
              fetchHealthAndProfiles()
              fetchVehicleData()
            }}
          >
            Retry Connection
          </button>
        </div>
      )}

      {activePage === 'simulation' && (
        <SimulationCsvPage
          vehicleId={vehicleId}
          profiles={profiles}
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
          onPageChange={(page) => setCurrentPage(page)}
          isLoading={isLoading}
          onSelectVehicle={setVehicleIdForActivePage}
          onProfileSaved={handleProfileSaved}
          onCsvSuccess={async (uploadRes: CsvUploadResponse) => {
            await fetchHealthAndProfiles()
            if (uploadRes.vehicle_id && uploadRes.vehicle_id !== vehicleId) {
              setVehicleIdForActivePage(uploadRes.vehicle_id)
            } else {
              await fetchVehicleData()
            }
          }}
          onBurstSuccess={async (simRes: SimulatorBurstResponse) => {
            await fetchHealthAndProfiles()
            if (simRes.vehicle_id && simRes.vehicle_id !== vehicleId) {
              setVehicleIdForActivePage(simRes.vehicle_id)
            } else {
              await fetchVehicleData()
            }
          }}
        />
      )}

      {activePage === 'live' && (
        <LiveIntegrationPage
          vehicleId={vehicleId}
          health={health}
          profiles={profiles}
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
          onPageChange={(page) => setCurrentPage(page)}
          isLoading={isLoading}
          onSelectVehicle={setVehicleIdForActivePage}
          onProfileSaved={handleProfileSaved}
        />
      )}
    </div>
  )
}
