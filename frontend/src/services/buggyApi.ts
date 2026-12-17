import axios from 'axios'

export const TOKEN_STORAGE_KEY = 'buggy_thermal_jwt'
export const ACTIVE_BATTERY_KEY = 'buggy_active_battery_id'

export const http = axios.create({
  baseURL: '/api',
  timeout: 15000,
})

http.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_STORAGE_KEY)
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

export interface AuthUser {
  id: string
  email: string
  full_name: string
  created_at: string
}

export interface BatteryProfileData {
  id: string
  user_id: string
  name: string
  chemistry: string
  cell_manufacturer?: string | null
  cell_model?: string | null
  series_count: number
  parallel_count: number
  nominal_cell_voltage: number
  max_cell_voltage: number
  min_cell_voltage: number
  nominal_voltage: number
  max_pack_voltage: number
  nominal_capacity: number
  total_energy_kwh: number
  electrical_limits: {
    max_continuous_discharge_a: number
    max_peak_discharge_a: number
    max_charge_current_a: number
    max_discharge_power_kw: number
  }
  thermal_limits: {
    max_cell_temp_c: number
    warning_temp_c: number
    critical_temp_c: number
    max_sensor_delta_c: number
    sensor_count: number
    sensor_locations: string[]
    ambient_sensor_available: boolean
  }
  cooling_configuration: {
    cooling_type: string
    airflow_notes?: string | null
  }
  bms_configuration: {
    manufacturer?: string | null
    model?: string | null
    bms_temp_limit_c?: number | null
  }
  thermal_model_params: {
    internal_resistance_ohm?: number | null
    thermal_mass_j_per_k?: number | null
    cooling_coeff_w_per_k?: number | null
    calibrated: boolean
    calibration_source?: string | null
  }
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface AgentToolTraceEntry {
  step: string
  tool: string
  timestamp: string
  summary: string
  data?: Record<string, any>
}

export interface AgentWhatIfScenario {
  label: string
  current_a: number
  t_5m: number
  t_10m: number
  t_15m: number
  t_20m: number
  peak_20m_c: number
  status: string
}

export interface AgentTriageRunData {
  id: string
  user_id?: string | null
  battery_profile_id?: string | null
  trigger_source: string
  alert_ids_json: string[]
  status: 'running' | 'awaiting_approval' | 'approved' | 'rejected'
  root_cause: string
  severity: string
  diagnosis_summary: string
  tool_trace_json: AgentToolTraceEntry[]
  what_if_matrix_json: AgentWhatIfScenario[]
  proposed_action_json: {
    action_type?: string
    headline?: string
    recommended_max_current_a?: number | null
    correlated_alert_count?: number
    advisory_only?: boolean
    requires_human_approval?: boolean
    refinement_iterations?: number
    self_critique?: {
      passed?: boolean
      needs_refinement?: boolean
      issues?: string[]
    }
    model_drift_audit?: {
      evaluated_pairs?: number
      mae_10m_c?: number | null
      mean_bias_c?: number | null
      drift_detected?: boolean
      status?: string
    }
    feedback_memory_count?: number
    applied_engineer_feedback?: string | null
  }
  llm_mode: string
  reviewed_by?: string | null
  review_note?: string | null
  created_at: string
  updated_at: string
}

export const buggyApi = {
  // Auth
  async register(email: string, password: string, full_name: string) {
    const { data } = await http.post<{ access_token: string; user: AuthUser }>('/auth/register', {
      email,
      password,
      full_name,
    })
    return data
  },
  async login(email: string, password: string) {
    const { data } = await http.post<{ access_token: string; user: AuthUser }>('/auth/login', {
      email,
      password,
    })
    return data
  },
  async forgotPassword(email: string) {
    const { data } = await http.post<{ message: string; reset_token_preview?: string }>('/auth/forgot-password', { email })
    return data
  },
  async resetPassword(email: string, reset_token: string, new_password: string) {
    const { data } = await http.post<{ message: string }>('/auth/reset-password', {
      email,
      reset_token,
      new_password,
    })
    return data
  },
  async me() {
    const { data } = await http.get<AuthUser>('/auth/me')
    return data
  },

  // Batteries
  async listBatteries() {
    const { data } = await http.get<BatteryProfileData[]>('/batteries')
    return data
  },
  async createBattery(payload: Record<string, unknown>) {
    const { data } = await http.post<BatteryProfileData>('/batteries', payload)
    return data
  },
  async updateBattery(id: string, payload: Record<string, unknown>) {
    const { data } = await http.put<BatteryProfileData>(`/batteries/${id}`, payload)
    return data
  },
  async deleteBattery(id: string) {
    await http.delete(`/batteries/${id}`)
  },

  // MQTT
  async getMqttConfig() {
    const { data } = await http.get('/mqtt/configure')
    return data
  },
  async saveMqttConfig(payload: Record<string, unknown>) {
    const { data } = await http.post('/mqtt/configure', payload)
    return data
  },
  async connectMqtt(batteryProfileId?: string) {
    const { data } = await http.post('/mqtt/connect', null, {
      params: batteryProfileId ? { battery_profile_id: batteryProfileId } : {},
    })
    return data
  },
  async disconnectMqtt() {
    const { data } = await http.post('/mqtt/disconnect')
    return data
  },
  async getMqttStatus() {
    const { data } = await http.get('/mqtt/status')
    return data
  },
  async testMqtt(payload: Record<string, unknown>) {
    const { data } = await http.post('/mqtt/test', payload)
    return data
  },

  // Live Telemetry, Predictions, Safe Current & Alerts
  async getLatestTelemetry(batteryProfileId?: string) {
    const { data } = await http.get('/telemetry/latest', {
      params: batteryProfileId ? { battery_profile_id: batteryProfileId } : {},
    })
    return data
  },
  async getTelemetryHistory(batteryProfileId?: string, windowMinutes?: number) {
    const params: Record<string, unknown> = {}
    if (batteryProfileId) params.battery_profile_id = batteryProfileId
    if (windowMinutes) params.window_minutes = windowMinutes
    const { data } = await http.get('/telemetry/history', { params })
    return data
  },
  async getLatestPrediction(batteryProfileId?: string) {
    const { data } = await http.get('/predictions/latest', {
      params: batteryProfileId ? { battery_profile_id: batteryProfileId } : {},
    })
    return data
  },
  async getPredictionHistory(batteryProfileId?: string) {
    const { data } = await http.get('/predictions/history', {
      params: batteryProfileId ? { battery_profile_id: batteryProfileId } : {},
    })
    return data
  },
  async getPredictionMetrics(batteryProfileId?: string) {
    const { data } = await http.get('/predictions/metrics', {
      params: batteryProfileId ? { battery_profile_id: batteryProfileId } : {},
    })
    return data
  },
  async getRecommendedCurrent(batteryProfileId?: string, horizonMinutes = 10) {
    const params: Record<string, unknown> = { horizon_minutes: horizonMinutes }
    if (batteryProfileId) params.battery_profile_id = batteryProfileId
    const { data } = await http.get('/thermal/recommended-current', { params })
    return data
  },
  async listAlerts(batteryProfileId?: string, unacknowledgedOnly = false) {
    const params: Record<string, unknown> = { unacknowledged_only: unacknowledgedOnly }
    if (batteryProfileId) params.battery_profile_id = batteryProfileId
    const { data } = await http.get('/alerts', { params })
    return data
  },
  async acknowledgeAlert(alertId: string) {
    const { data } = await http.post(`/alerts/${alertId}/acknowledge`)
    return data
  },

  // Historical Analysis & File Upload
  async previewColumns(file: File) {
    const fd = new FormData()
    fd.append('file', file)
    const { data } = await http.post('/analysis/preview-columns', fd)
    return data
  },
  async uploadSession(file: File, batteryProfileId?: string, columnMapping?: Record<string, string>) {
    const fd = new FormData()
    fd.append('file', file)
    if (batteryProfileId) fd.append('battery_profile_id', batteryProfileId)
    if (columnMapping) fd.append('column_mapping', JSON.stringify(columnMapping))
    const { data } = await http.post('/analysis/upload', fd, { timeout: 60000 })
    return data
  },
  async listSessions() {
    const { data } = await http.get('/analysis/sessions')
    return data
  },
  async getSessionDetail(sessionId: string) {
    const { data } = await http.get(`/analysis/sessions/${sessionId}`)
    return data
  },
  async downloadSessionReport(sessionId: string) {
    const { data } = await http.get(`/analysis/sessions/${sessionId}/report`, {
      params: { format: 'markdown' },
      responseType: 'text',
    })
    return data as string
  },

  // ML Model
  async getModelStatus() {
    const { data } = await http.get('/model/status')
    return data
  },
  async trainModel(batteryProfileId?: string) {
    const { data } = await http.post('/model/train', null, {
      params: batteryProfileId ? { battery_profile_id: batteryProfileId } : {},
      timeout: 60000,
    })
    return data
  },
  async getModelEvaluation() {
    const { data } = await http.get('/model/evaluation')
    return data
  },

  // Autonomous Pit-Crew Thermal Triage Agent
  async triggerAgentTriage(payload: { battery_profile_id?: string; alert_id?: string; window_minutes?: number } = {}) {
    const { data } = await http.post<AgentTriageRunData>('/agent/triage', payload)
    return data
  },
  async listAgentRuns(batteryProfileId?: string, statusFilter?: string) {
    const params: Record<string, unknown> = {}
    if (batteryProfileId) params.battery_profile_id = batteryProfileId
    if (statusFilter) params.status = statusFilter
    const { data } = await http.get<{ pending_approvals: number; items: AgentTriageRunData[] }>('/agent/runs', { params })
    return data
  },
  async approveAgentRun(runId: string, note?: string, acknowledgeLinkedAlerts = true) {
    const { data } = await http.post<AgentTriageRunData>(`/agent/runs/${runId}/approve`, {
      note: note || undefined,
      acknowledge_linked_alerts: acknowledgeLinkedAlerts,
    })
    return data
  },
  async rejectAgentRun(runId: string, note?: string) {
    const { data } = await http.post<AgentTriageRunData>(`/agent/runs/${runId}/reject`, {
      note: note || undefined,
      acknowledge_linked_alerts: false,
    })
    return data
  },
  async rerunAgentWithFeedback(runId: string, feedback: string, windowMinutes = 15) {
    const { data } = await http.post<AgentTriageRunData>(`/agent/runs/${runId}/rerun-with-feedback`, {
      feedback,
      window_minutes: windowMinutes,
    })
    return data
  },
}
