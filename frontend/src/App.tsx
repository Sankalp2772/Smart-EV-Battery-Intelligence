import React, { useState, useEffect, useCallback, useRef } from 'react'
import { motion, useReducedMotion } from 'motion/react'
import { Header } from './components/Header'
import { OverviewCards } from './components/OverviewCards'
import { BatteryMonitoringCharts } from './components/BatteryMonitoringCharts'
import { TemperatureForecastCard } from './components/TemperatureForecastCard'
import { EnergyRangeCard } from './components/EnergyRangeCard'
import { AnomalyAlertsCard } from './components/AnomalyAlertsCard'
import { HistoricalTable } from './components/HistoricalTable'
import { CsvUploadCard } from './components/CsvUploadCard'
import { SimulatorControlCard } from './components/SimulatorControlCard'
import { IoTStreamCard } from './components/IoTStreamCard'
import { BatterySoHCard } from './components/BatterySoHCard'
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
  const [soh, setSoh] = useState<BatterySoHResponse | null>(null)

  const [currentPage, setCurrentPage] = useState<number>(1)
  const [isLoading, setIsLoading] = useState<boolean>(false)
  const [isPolling, setIsPolling] = useState<boolean>(true)
  const [errorBanner, setErrorBanner] = useState<string | null>(null)
  const [activeTab, setActiveTab] = useState<'overview' | 'analytics' | 'history'>('overview')

  const isFetchingRef = useRef<boolean>(false)
  const prefersReducedMotion = useReducedMotion()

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

      // 7. Fetch Battery State of Health (SoH) & Degradation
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

  const liveSoc = latestTelemetry ? Math.min(100, Math.max(0, latestTelemetry.soc)) : 80
  const barPercent = latestTelemetry ? Math.max(18, liveSoc) : 80
  const socBarRightLabel = latestTelemetry
    ? `${liveSoc.toFixed(0)}% SOC · ${
        range?.estimated_range_km != null
          ? `${range.estimated_range_km.toFixed(0)} KM EST RANGE`
          : `${latestTelemetry.voltage.toFixed(1)} V PACK`
      }`
    : '80% READY TARGET'

  return (
    <div className="app-container">
      {/* Top Civic Header */}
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

      {/* Volt Lane Civic Type Poster Strip & Live Pack Charge Bar */}
      <section className="volt-poster-hero" aria-label="Pack Intelligence Summary">
        <div>
          <motion.h1
            className="volt-poster-heading"
            initial={prefersReducedMotion ? false : { opacity: 0, y: 24 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, ease: [0.22, 1, 0.36, 1] }}
          >
            LIVE PACK <span className="volt-poster-heading-accent">TELEMETRY.</span>
          </motion.h1>
          <motion.p
            className="volt-poster-copy"
            style={{ marginTop: '0.85rem' }}
            initial={prefersReducedMotion ? false : { opacity: 0, y: 24 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.08, ease: [0.22, 1, 0.36, 1] }}
          >
            Real-time voltage, current, thermal forecasting and hybrid anomaly diagnostics for{' '}
            <strong style={{ color: 'var(--ink)' }}>{vehicleId}</strong>.
          </motion.p>
        </div>

        {/* Signature Charging / SoC Bar */}
        <div className="volt-charging-bar-wrap">
          <div className="volt-charging-bar-labels-mobile">
            <span>{latestTelemetry ? `${liveSoc.toFixed(1)}%` : '22%'}</span>
            <span>{socBarRightLabel}</span>
          </div>
          <div className="volt-charging-bar-track" role="progressbar" aria-valuenow={Math.round(liveSoc)} aria-valuemin={0} aria-valuemax={100}>
            <motion.div
              className="volt-charging-bar-fill"
              initial={prefersReducedMotion ? { width: `${barPercent}%` } : { width: '22%' }}
              animate={{ width: `${barPercent}%` }}
              transition={prefersReducedMotion ? { duration: 0 } : { duration: 1.2, ease: [0.22, 1, 0.36, 1] }}
            >
              <span className="volt-charging-bar-fill-label">
                {latestTelemetry ? `${liveSoc.toFixed(1)}%` : '22%'}
              </span>
              <span className="volt-charging-bar-fill-label">{socBarRightLabel}</span>
            </motion.div>
          </div>
        </div>
      </section>

      {/* Error Banner */}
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

      {/* Electric Green Civic Pipeline Strip */}
      <section className="volt-green-block" aria-label="Pipeline Methodologies">
        <div className="volt-green-columns">
          <div className="volt-green-col">
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '1.75rem', fontWeight: 500, marginBottom: '0.35rem' }}>
              01
            </div>
            <h2 style={{ fontSize: '1.15rem', fontWeight: 800, textTransform: 'uppercase', marginBottom: '0.35rem' }}>
              ENERGY INTEGRATION
            </h2>
            <p style={{ fontSize: '0.9375rem', lineHeight: 1.45 }}>
              Trapezoidal numerical integration with exact zero-crossing resolution separating draw and regen.
            </p>
          </div>
          <div className="volt-green-col">
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '1.75rem', fontWeight: 500, marginBottom: '0.35rem' }}>
              02
            </div>
            <h2 style={{ fontSize: '1.15rem', fontWeight: 800, textTransform: 'uppercase', marginBottom: '0.35rem' }}>
              THERMAL FORECAST
            </h2>
            <p style={{ fontSize: '0.9375rem', lineHeight: 1.45 }}>
              Causal Ridge Regression with zero lookahead leakage benchmarked against persistence baselines.
            </p>
          </div>
          <div className="volt-green-col">
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '1.75rem', fontWeight: 500, marginBottom: '0.35rem' }}>
              03
            </div>
            <h2 style={{ fontSize: '1.15rem', fontWeight: 800, textTransform: 'uppercase', marginBottom: '0.35rem' }}>
              HYBRID ANOMALIES
            </h2>
            <p style={{ fontSize: '0.9375rem', lineHeight: 1.45 }}>
              Deterministic physical safety thresholds paired with multivariate Isolation Forest scoring.
            </p>
          </div>
        </div>
      </section>

      {/* Data Source Layer: IoT Hardware, Simulator & CSV Upload */}
      <IoTStreamCard
        mqttHealth={health?.mqtt}
        currentVehicleId={vehicleId}
        profiles={profiles}
        onSelectVehicle={(newVid: string) => {
          setVehicleId(newVid)
          setCurrentPage(1)
        }}
        latestTelemetry={latestTelemetry}
        isLoading={isLoading}
      />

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
          ML Analytics &amp; Diagnostics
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
          <BatterySoHCard soh={soh} isLoading={isLoading} />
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
          <div style={{ gridColumn: '1 / -1' }}>
            <BatterySoHCard soh={soh} isLoading={isLoading} />
          </div>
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

      {/* Cropped Wordmark Footer */}
      <footer className="volt-footer">
        <div className="volt-footer-meta">
          <span>Smart EV Battery Intelligence · FastAPI + PostgreSQL + Scikit-Learn</span>
          <span style={{ fontFamily: 'var(--font-mono)', fontVariantNumeric: 'tabular-nums' }}>
            ACTIVE NODE: {vehicleId}
          </span>
        </div>
        <div className="volt-footer-wordmark" aria-hidden="true">
          SMART EV
        </div>
      </footer>

      {/* Mobile Fixed Action Bar */}
      <div className="volt-mobile-bar">
        <button
          type="button"
          className="btn btn-primary"
          style={{ width: '100%' }}
          onClick={() => {
            fetchHealthAndProfiles()
            fetchVehicleData()
          }}
          disabled={isLoading}
        >
          {isLoading ? 'Syncing Telemetry...' : 'Refresh Telemetry'}
        </button>
      </div>
    </div>
  )
}
