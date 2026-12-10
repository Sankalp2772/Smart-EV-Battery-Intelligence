/**
 * Typed API client for FastAPI backend endpoints.
 */

import {
  HealthStatus,
  TelemetryRecord,
  PaginatedTelemetry,
  TemperatureForecast,
  EnergySummary,
  RangeEstimation,
  AnomalyScanResult,
} from '../types/telemetry'

const RAW_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/$/, '')
// Derive health check URL (root or v1)
const HEALTH_URL = RAW_BASE_URL.replace(/\/api\/v1$/, '') + '/health'

export class ApiError extends Error {
  constructor(
    public status: number,
    public detail: string,
  ) {
    super(`API Error ${status}: ${detail}`)
    this.name = 'ApiError'
  }
}

async function request<T>(url: string, options: RequestInit = {}, timeoutMs = 8000): Promise<T> {
  const controller = new AbortController()
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs)

  try {
    const res = await fetch(url, {
      ...options,
      signal: controller.signal,
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
        ...(options.headers || {}),
      },
    })

    if (!res.ok) {
      let detailMsg = `HTTP ${res.status} ${res.statusText}`
      try {
        const errorBody = await res.json()
        if (errorBody && errorBody.detail) {
          detailMsg = typeof errorBody.detail === 'string' ? errorBody.detail : JSON.stringify(errorBody.detail)
        }
      } catch {
        // Fall back to status text
      }
      throw new ApiError(res.status, detailMsg)
    }

    return (await res.json()) as T
  } catch (err: unknown) {
    if (err instanceof ApiError) throw err
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw new ApiError(408, 'Request timed out waiting for backend server')
    }
    const message = err instanceof Error ? err.message : 'Unknown network failure'
    throw new ApiError(0, `Cannot reach backend API (${message})`)
  } finally {
    clearTimeout(timeoutId)
  }
}

export const api = {
  /** Check API and database connectivity status */
  async getHealth(): Promise<HealthStatus> {
    return request<HealthStatus>(HEALTH_URL)
  },

  /** Fetch latest telemetry record for vehicle */
  async getLatestTelemetry(vehicleId?: string): Promise<TelemetryRecord> {
    const query = vehicleId ? `?vehicle_id=${encodeURIComponent(vehicleId)}` : ''
    return request<TelemetryRecord>(`${RAW_BASE_URL}/telemetry/latest${query}`)
  },

  /** Fetch paginated historical telemetry */
  async getHistoricalTelemetry(
    vehicleId?: string,
    page = 1,
    pageSize = 50,
  ): Promise<PaginatedTelemetry> {
    const params = new URLSearchParams({
      page: String(page),
      page_size: String(pageSize),
    })
    if (vehicleId) params.append('vehicle_id', vehicleId)
    return request<PaginatedTelemetry>(`${RAW_BASE_URL}/telemetry?${params.toString()}`)
  },

  /** Request temperature forecast from vehicle telemetry history */
  async getTemperatureForecast(vehicleId: string, horizonSteps = 5): Promise<TemperatureForecast> {
    return request<TemperatureForecast>(`${RAW_BASE_URL}/analytics/temperature-forecast`, {
      method: 'POST',
      body: JSON.stringify({ vehicle_id: vehicleId, horizon_steps: horizonSteps }),
    })
  },

  /** Request battery State of Health (SoH) and degradation metrics */
  async getBatterySoH(vehicleId: string): Promise<import('../types/telemetry').BatterySoHResponse> {
    return request<import('../types/telemetry').BatterySoHResponse>(
      `${RAW_BASE_URL}/analytics/soh/${encodeURIComponent(vehicleId)}`,
    )
  },


  /** Calculate energy summary metrics */
  async getEnergySummary(vehicleId: string, maxGapSeconds = 120.0): Promise<EnergySummary> {
    const params = new URLSearchParams({
      vehicle_id: vehicleId,
      max_gap_seconds: String(maxGapSeconds),
    })
    return request<EnergySummary>(`${RAW_BASE_URL}/analytics/energy-summary?${params.toString()}`)
  },

  /** Compute remaining range estimate (uses profile capacity when packCapacityKwh is omitted) */
  async getRemainingRange(vehicleId: string, packCapacityKwh?: number): Promise<RangeEstimation> {
    const params = new URLSearchParams({
      vehicle_id: vehicleId,
    })
    if (packCapacityKwh !== undefined && packCapacityKwh !== null) {
      params.append('pack_capacity_kwh', String(packCapacityKwh))
    }
    return request<RangeEstimation>(`${RAW_BASE_URL}/analytics/remaining-range?${params.toString()}`)
  },

  /** Scan telemetry history for anomalies and safety faults */
  async getAnomalyScan(vehicleId: string): Promise<AnomalyScanResult> {
    return request<AnomalyScanResult>(`${RAW_BASE_URL}/analytics/anomalies`, {
      method: 'POST',
      body: JSON.stringify({ vehicle_id: vehicleId }),
    })
  },

  /** Fetch all registered vehicle profiles */
  async getProfiles(): Promise<{ total: number; items: import('../types/telemetry').VehicleProfile[] }> {
    return request<{ total: number; items: import('../types/telemetry').VehicleProfile[] }>(
      `${RAW_BASE_URL}/profiles`
    )
  },

  /** Fetch a specific vehicle profile by vehicle_id */
  async getProfile(vehicleId: string): Promise<import('../types/telemetry').VehicleProfile> {
    return request<import('../types/telemetry').VehicleProfile>(
      `${RAW_BASE_URL}/profiles/${encodeURIComponent(vehicleId)}`
    )
  },

  /** Create a new vehicle/battery profile */
  async createProfile(
    payload: import('../types/telemetry').VehicleProfilePayload
  ): Promise<import('../types/telemetry').VehicleProfile> {
    return request<import('../types/telemetry').VehicleProfile>(`${RAW_BASE_URL}/profiles`, {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },

  /** Update an existing vehicle/battery profile */
  async updateProfile(
    vehicleId: string,
    payload: Partial<import('../types/telemetry').VehicleProfilePayload>
  ): Promise<import('../types/telemetry').VehicleProfile> {
    return request<import('../types/telemetry').VehicleProfile>(
      `${RAW_BASE_URL}/profiles/${encodeURIComponent(vehicleId)}`,
      {
        method: 'PUT',
        body: JSON.stringify(payload),
      }
    )
  },

  /** Create or update a vehicle/battery profile cleanly */
  async upsertProfile(
    payload: import('../types/telemetry').VehicleProfilePayload
  ): Promise<import('../types/telemetry').VehicleProfile> {
    try {
      await request<import('../types/telemetry').VehicleProfile>(
        `${RAW_BASE_URL}/profiles/${encodeURIComponent(payload.vehicle_id)}`
      )
      return await this.updateProfile(payload.vehicle_id, payload)
    } catch (err: unknown) {
      if (err instanceof ApiError && err.status === 404) {
        return await this.createProfile(payload)
      }
      throw err
    }
  },

  /** Predict safe BMS power limit (kW / W / A) to avoid hitting temperature limit */
  async getBmsPowerLimit(
    vehicleId: string,
    targetTempLimitC?: number
  ): Promise<import('../types/telemetry').BmsPowerLimitResponse> {
    const params = new URLSearchParams({ vehicle_id: vehicleId })
    if (targetTempLimitC !== undefined && targetTempLimitC !== null) {
      params.append('target_temp_limit_c', String(targetTempLimitC))
    }
    return request<import('../types/telemetry').BmsPowerLimitResponse>(
      `${RAW_BASE_URL}/analytics/bms-power-limit?${params.toString()}`
    )
  },

  /** Trigger a controlled burst of simulated telemetry */
  async triggerSimulatorBurst(
    params: import('../types/telemetry').SimulatorBurstRequest
  ): Promise<import('../types/telemetry').SimulatorBurstResponse> {
    return request<import('../types/telemetry').SimulatorBurstResponse>(
      `${RAW_BASE_URL}/simulator/generate`,
      {
        method: 'POST',
        body: JSON.stringify(params),
      }
    )
  },

  /** Upload CSV telemetry log file with optional vehicle_id override */
  async uploadCsv(file: File, vehicleId?: string): Promise<import('../types/telemetry').CsvUploadResponse> {
    const formData = new FormData()
    formData.append('file', file)
    if (vehicleId && vehicleId.trim()) {
      formData.append('vehicle_id', vehicleId.trim())
    }

    const controller = new AbortController()
    const timeoutId = setTimeout(() => controller.abort(), 60000) // 60s timeout for large uploads

    try {
      const res = await fetch(`${RAW_BASE_URL}/telemetry/upload-csv`, {
        method: 'POST',
        signal: controller.signal,
        body: formData,
        // Do NOT set Content-Type header so browser calculates multipart boundary
        headers: {
          Accept: 'application/json',
        },
      })

      if (!res.ok) {
        let detailMsg = `HTTP ${res.status} ${res.statusText}`
        try {
          const errorBody = await res.json()
          if (errorBody && errorBody.detail) {
            detailMsg = typeof errorBody.detail === 'string' ? errorBody.detail : JSON.stringify(errorBody.detail)
          }
        } catch {
          // Fall back to status text
        }
        throw new ApiError(res.status, detailMsg)
      }

      return (await res.json()) as import('../types/telemetry').CsvUploadResponse
    } catch (err: unknown) {
      if (err instanceof ApiError) throw err
      if (err instanceof DOMException && err.name === 'AbortError') {
        throw new ApiError(408, 'Upload timed out. The file might be too large.')
      }
      const message = err instanceof Error ? err.message : 'Unknown upload error'
      throw new ApiError(0, `Failed to upload CSV file: ${message}`)
    } finally {
      clearTimeout(timeoutId)
    }
  },
}
