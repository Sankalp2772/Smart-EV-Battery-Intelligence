import React, { useEffect, useState } from 'react'
import { Settings2, CheckCircle2, AlertTriangle, Loader2, Sliders } from 'lucide-react'
import { api, ApiError } from '../services/api'
import { VehicleProfile, VehicleProfilePayload } from '../types/telemetry'

interface BatteryDetailsFormProps {
  mode: 'simulation' | 'live'
  currentVehicleId: string
  selectedProfile: VehicleProfile | null
  profiles: VehicleProfile[]
  onSaved: (savedProfile: VehicleProfile) => void
  onSelectExisting?: (vehicleId: string) => void
  compact?: boolean
}

interface PresetSpec {
  id: string
  label: string
  config: string
  nominalV: number
  minV: number
  maxV: number
  capacityKwh: number
  usableKwh: number
  wattageW: number
  tempWarnC: number
  tempCritC: number
}

const PRESETS: PresetSpec[] = [
  {
    id: '48v_liion',
    label: '48V 14S Li-ion',
    config: '14S Li-ion Pack',
    nominalV: 51.8,
    minV: 42.0,
    maxV: 58.8,
    capacityKwh: 2.5,
    usableKwh: 2.3,
    wattageW: 3108,
    tempWarnC: 50.0,
    tempCritC: 60.0,
  },
  {
    id: '48v_lfp',
    label: '48V 16S LiFePO4',
    config: '16S LiFePO4 (LFP)',
    nominalV: 51.2,
    minV: 40.0,
    maxV: 58.4,
    capacityKwh: 5.12,
    usableKwh: 4.8,
    wattageW: 5120,
    tempWarnC: 55.0,
    tempCritC: 65.0,
  },
  {
    id: '60v_light',
    label: '60V Light EV',
    config: '17S Light EV Pack',
    nominalV: 62.9,
    minV: 51.0,
    maxV: 71.4,
    capacityKwh: 5.4,
    usableKwh: 5.0,
    wattageW: 6290,
    tempWarnC: 48.0,
    tempCritC: 58.0,
  },
  {
    id: '400v_hv',
    label: '400V HV EV Pack',
    config: '100S HV Lithium-Ion',
    nominalV: 400.0,
    minV: 300.0,
    maxV: 420.0,
    capacityKwh: 60.0,
    usableKwh: 57.0,
    wattageW: 100000,
    tempWarnC: 45.0,
    tempCritC: 55.0,
  },
]

export const BatteryDetailsForm: React.FC<BatteryDetailsFormProps> = ({
  mode,
  currentVehicleId,
  selectedProfile,
  profiles,
  onSaved,
  onSelectExisting,
}) => {
  const defaultId = mode === 'live' ? 'ESP32-EV-001' : currentVehicleId || 'SIM-EV-001'

  const [vehicleId, setVehicleId] = useState<string>(defaultId)
  const [displayName, setDisplayName] = useState<string>(
    mode === 'live' ? 'ESP32 Live EV Pack' : 'Simulated Fleet EV'
  )
  const [batteryConfig, setBatteryConfig] = useState<string>('14S Li-ion Pack')
  const [nominalVoltage, setNominalVoltage] = useState<string>('51.8')
  const [minVoltage, setMinVoltage] = useState<string>('42.0')
  const [maxVoltage, setMaxVoltage] = useState<string>('58.8')
  const [capacityKwh, setCapacityKwh] = useState<string>('2.5')
  const [usableKwh, setUsableKwh] = useState<string>('2.3')
  const [wattageW, setWattageW] = useState<string>('3108')
  const [tempWarningC, setTempWarningC] = useState<string>('50.0')
  const [tempCriticalC, setTempCriticalC] = useState<string>('60.0')

  const [isSaving, setIsSaving] = useState<boolean>(false)
  const [saveError, setSaveError] = useState<string | null>(null)
  const [saveSuccess, setSaveSuccess] = useState<string | null>(null)

  // Hydrate form when selectedProfile or currentVehicleId changes
  useEffect(() => {
    const profileToUse =
      selectedProfile && selectedProfile.vehicle_id === currentVehicleId
        ? selectedProfile
        : profiles.find((p) => p.vehicle_id === currentVehicleId) || null

    if (profileToUse) {
      setVehicleId(profileToUse.vehicle_id)
      setDisplayName(profileToUse.display_name)
      setBatteryConfig(profileToUse.battery_pack_name || 'Standard EV Pack')
      const vNom = profileToUse.nominal_voltage_v ?? 51.8
      setNominalVoltage(String(vNom))
      setMinVoltage(String(profileToUse.minimum_voltage_v ?? (vNom >= 150 ? 300.0 : 42.0)))
      setMaxVoltage(String(profileToUse.maximum_voltage_v ?? (vNom >= 150 ? 420.0 : 58.8)))
      const cap = profileToUse.battery_capacity_kwh ?? 5.0
      setCapacityKwh(String(cap))
      setUsableKwh(String(profileToUse.usable_capacity_kwh ?? Number((cap * 0.94).toFixed(2))))
      const maxI = profileToUse.maximum_discharge_current_a ?? (vNom >= 150 ? 250 : 60)
      setWattageW(String(Math.round(vNom * maxI)))
      setTempWarningC(String(profileToUse.temperature_warning_c ?? 45.0))
      setTempCriticalC(String(profileToUse.temperature_critical_c ?? 55.0))
    } else if (currentVehicleId) {
      setVehicleId(currentVehicleId)
    }
  }, [currentVehicleId, selectedProfile, profiles])

  const applyPreset = (preset: PresetSpec) => {
    setBatteryConfig(preset.config)
    setNominalVoltage(String(preset.nominalV))
    setMinVoltage(String(preset.minV))
    setMaxVoltage(String(preset.maxV))
    setCapacityKwh(String(preset.capacityKwh))
    setUsableKwh(String(preset.usableKwh))
    setWattageW(String(preset.wattageW))
    setTempWarningC(String(preset.tempWarnC))
    setTempCriticalC(String(preset.tempCritC))
    setSaveError(null)
    setSaveSuccess(null)
  }

  const parsedNomV = Number(nominalVoltage) || 0
  const parsedWattW = Number(wattageW) || 0
  const derivedMaxAmps = parsedNomV > 0 && parsedWattW > 0 ? parsedWattW / parsedNomV : 0

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSaveError(null)
    setSaveSuccess(null)

    const cleanId = vehicleId.trim()
    const cleanName = displayName.trim()
    if (!cleanId || !cleanName) {
      setSaveError('Please provide both a Vehicle Name and Vehicle ID.')
      return
    }

    const vNom = Number(nominalVoltage)
    const vMin = Number(minVoltage)
    const vMax = Number(maxVoltage)
    const cap = Number(capacityKwh)
    const usable = Number(usableKwh)
    const watts = Number(wattageW)
    const tWarn = Number(tempWarningC)
    const tCrit = Number(tempCriticalC)

    if ([vNom, vMin, vMax, cap, usable, watts, tWarn, tCrit].some((n) => Number.isNaN(n) || n <= 0)) {
      setSaveError('All electrical, capacity, and thermal values must be valid positive numbers.')
      return
    }

    if (vMin >= vNom || vNom >= vMax) {
      setSaveError('Voltage constraints require: Min Cutoff < Nominal Voltage < Max Charge Voltage.')
      return
    }

    if (usable > cap) {
      setSaveError('Usable capacity (kWh) cannot exceed total battery capacity (kWh).')
      return
    }

    if (tWarn >= tCrit) {
      setSaveError('Temperature Warning Limit must be strictly lower than Critical Cutoff.')
      return
    }

    const maxCurrentA = Number((watts / vNom).toFixed(2))

    const payload: VehicleProfilePayload = {
      vehicle_id: cleanId,
      display_name: cleanName,
      battery_pack_name: batteryConfig.trim() || 'Custom EV Pack',
      nominal_voltage_v: vNom,
      minimum_voltage_v: vMin,
      maximum_voltage_v: vMax,
      battery_capacity_kwh: cap,
      usable_capacity_kwh: usable,
      temperature_warning_c: tWarn,
      temperature_critical_c: tCrit,
      maximum_discharge_current_a: maxCurrentA,
      data_source_type: mode === 'live' ? 'hardware' : 'uploaded_file',
    }

    setIsSaving(true)
    try {
      const saved = await api.upsertProfile(payload)
      setSaveSuccess(
        `Battery specs saved for "${saved.display_name}" (${saved.vehicle_id}). All range, thermal, and BMS power limit analytics now use these specs.`
      )
      onSaved(saved)
    } catch (err: unknown) {
      const msg = err instanceof ApiError ? err.detail : 'Failed to save vehicle & battery specifications.'
      setSaveError(msg)
    } finally {
      setIsSaving(false)
    }
  }

  return (
    <div
      className="card"
      style={{ borderLeft: `4px solid ${mode === 'live' ? '#34D399' : '#38BDF8'}` }}
      aria-label="Battery and Vehicle Details Intake"
    >
      <div className="card-header" style={{ flexWrap: 'wrap', gap: '0.75rem', marginBottom: '1rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <div
            style={{
              padding: '8px',
              borderRadius: '10px',
              backgroundColor: 'var(--surface-deep)',
              border: '1px solid var(--line)',
            }}
          >
            <Settings2 size={20} color={mode === 'live' ? '#34D399' : '#38BDF8'} />
          </div>
          <div>
            <span style={{ fontWeight: 800, fontSize: '1.05rem', color: 'var(--ink)' }}>
              {mode === 'live'
                ? 'Step 1: Live Vehicle & Battery Specifications'
                : 'Step 1: Vehicle & Battery Details Intake'}
            </span>
            <p
              style={{
                fontSize: '0.875rem',
                color: 'var(--muted)',
                fontWeight: 400,
                textTransform: 'none',
                letterSpacing: 0,
                marginTop: '3px',
              }}
            >
              {mode === 'live'
                ? 'Configure vehicle name, battery W, V, config, capacity, and thermal limit before analyzing live stream.'
                : 'Define battery pack specs so CSV / simulated analytics calculate range, faults, and BMS power limits accurately.'}
            </p>
          </div>
        </div>

        {/* Quick Select Existing Vehicle */}
        {profiles.length > 0 && onSelectExisting && (
          <div style={{ minWidth: '230px' }}>
            <select
              className="select-input"
              aria-label="Load Saved Vehicle Profile"
              value={vehicleId}
              onChange={(e) => onSelectExisting(e.target.value)}
              style={{ width: '100%' }}
            >
              {profiles.map((p) => (
                <option key={p.vehicle_id} value={p.vehicle_id}>
                  {p.display_name} ({p.vehicle_id})
                </option>
              ))}
              {!profiles.some((p) => p.vehicle_id === vehicleId) && (
                <option value={vehicleId}>{vehicleId} (New Profile)</option>
              )}
            </select>
          </div>
        )}
      </div>

      {/* Quick Presets Bar */}
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem', alignItems: 'center', marginBottom: '1.15rem' }}>
        <span style={{ fontSize: '0.875rem', color: 'var(--muted)', display: 'inline-flex', alignItems: 'center', gap: '0.35rem', marginRight: '0.25rem' }}>
          <Sliders size={15} color="#38BDF8" /> Quick Presets:
        </span>
        {PRESETS.map((preset) => (
          <button
            key={preset.id}
            type="button"
            className="btn btn-outline"
            style={{ minHeight: '38px', padding: '0.35rem 0.85rem', fontSize: '0.875rem', textTransform: 'none' }}
            onClick={() => applyPreset(preset)}
          >
            {preset.label}
          </button>
        ))}
      </div>

      <form onSubmit={handleSubmit}>
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))',
            gap: '1rem',
          }}
        >
          {/* Vehicle Name */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
            <label htmlFor={`${mode}-vehicle-name`} style={{ fontSize: '0.875rem', fontWeight: 600, color: 'var(--muted)' }}>
              Vehicle Name
            </label>
            <input
              id={`${mode}-vehicle-name`}
              data-testid="intake-vehicle-name"
              type="text"
              className="select-input"
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              placeholder="e.g. Urban EV Sedan"
              required
            />
          </div>

          {/* Vehicle ID / Node ID */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
            <label htmlFor={`${mode}-vehicle-id`} style={{ fontSize: '0.875rem', fontWeight: 600, color: 'var(--muted)' }}>
              {mode === 'live' ? 'Hardware / MQTT Vehicle ID' : 'Vehicle Profile ID'}
            </label>
            <input
              id={`${mode}-vehicle-id`}
              data-testid="intake-vehicle-id"
              type="text"
              className="select-input"
              style={{ fontFamily: 'var(--font-mono)' }}
              value={vehicleId}
              onChange={(e) => setVehicleId(e.target.value)}
              placeholder={mode === 'live' ? 'ESP32-EV-001' : 'SIM-EV-001'}
              required
            />
          </div>

          {/* Battery Config */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
            <label htmlFor={`${mode}-battery-config`} style={{ fontSize: '0.875rem', fontWeight: 600, color: 'var(--muted)' }}>
              Battery Configuration
            </label>
            <input
              id={`${mode}-battery-config`}
              data-testid="intake-battery-config"
              type="text"
              className="select-input"
              value={batteryConfig}
              onChange={(e) => setBatteryConfig(e.target.value)}
              placeholder="e.g. 14S2P Li-ion / 100S HV"
            />
          </div>

          {/* Battery Wattage (W) */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
            <label htmlFor={`${mode}-wattage`} style={{ fontSize: '0.875rem', fontWeight: 600, color: 'var(--muted)' }}>
              Rated Power / Wattage (W)
            </label>
            <input
              id={`${mode}-wattage`}
              data-testid="intake-wattage"
              type="number"
              step="any"
              min="1"
              className="select-input"
              style={{ fontFamily: 'var(--font-mono)' }}
              value={wattageW}
              onChange={(e) => setWattageW(e.target.value)}
              required
            />
            <span style={{ fontSize: '0.875rem', fontFamily: 'var(--font-mono)', color: 'var(--accent)' }}>
              {(parsedWattW / 1000).toFixed(2)} kW · {derivedMaxAmps.toFixed(1)} A max
            </span>
          </div>

          {/* Nominal Voltage */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
            <label htmlFor={`${mode}-nom-v`} style={{ fontSize: '0.875rem', fontWeight: 600, color: 'var(--muted)' }}>
              Nominal Voltage (V)
            </label>
            <input
              id={`${mode}-nom-v`}
              data-testid="intake-nominal-v"
              type="number"
              step="any"
              min="1"
              max="1200"
              className="select-input"
              style={{ fontFamily: 'var(--font-mono)' }}
              value={nominalVoltage}
              onChange={(e) => setNominalVoltage(e.target.value)}
              required
            />
          </div>

          {/* Min / Max Voltage */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
            <label htmlFor={`${mode}-min-v`} style={{ fontSize: '0.875rem', fontWeight: 600, color: 'var(--muted)' }}>
              Min / Max Voltage (V)
            </label>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem' }}>
              <input
                id={`${mode}-min-v`}
                type="number"
                step="any"
                className="select-input"
                style={{ fontFamily: 'var(--font-mono)', width: '100%' }}
                value={minVoltage}
                onChange={(e) => setMinVoltage(e.target.value)}
                title="Minimum cutoff voltage (V)"
                required
              />
              <input
                id={`${mode}-max-v`}
                type="number"
                step="any"
                className="select-input"
                style={{ fontFamily: 'var(--font-mono)', width: '100%' }}
                value={maxVoltage}
                onChange={(e) => setMaxVoltage(e.target.value)}
                title="Maximum full-charge voltage (V)"
                required
              />
            </div>
          </div>

          {/* Battery Capacity (kWh) */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
            <label htmlFor={`${mode}-cap-kwh`} style={{ fontSize: '0.875rem', fontWeight: 600, color: 'var(--muted)' }}>
              Total / Usable Capacity (kWh)
            </label>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem' }}>
              <input
                id={`${mode}-cap-kwh`}
                data-testid="intake-capacity-kwh"
                type="number"
                step="any"
                min="0.1"
                max="500"
                className="select-input"
                style={{ fontFamily: 'var(--font-mono)', width: '100%' }}
                value={capacityKwh}
                onChange={(e) => setCapacityKwh(e.target.value)}
                title="Total pack capacity (kWh)"
                required
              />
              <input
                id={`${mode}-usable-kwh`}
                type="number"
                step="any"
                min="0.1"
                max="500"
                className="select-input"
                style={{ fontFamily: 'var(--font-mono)', width: '100%' }}
                value={usableKwh}
                onChange={(e) => setUsableKwh(e.target.value)}
                title="Usable capacity (kWh)"
                required
              />
            </div>
          </div>

          {/* Temperature Warning & Critical Limit */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
            <label htmlFor={`${mode}-temp-warn`} style={{ fontSize: '0.875rem', fontWeight: 600, color: 'var(--muted)' }}>
              Temp Limit: Warn / Cutoff (°C)
            </label>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem' }}>
              <input
                id={`${mode}-temp-warn`}
                data-testid="intake-temp-warn"
                type="number"
                step="any"
                className="select-input"
                style={{ fontFamily: 'var(--font-mono)', width: '100%' }}
                value={tempWarningC}
                onChange={(e) => setTempWarningC(e.target.value)}
                title="Target thermal warning limit for BMS power limiting (°C)"
                required
              />
              <input
                id={`${mode}-temp-crit`}
                data-testid="intake-temp-crit"
                type="number"
                step="any"
                className="select-input"
                style={{ fontFamily: 'var(--font-mono)', width: '100%' }}
                value={tempCriticalC}
                onChange={(e) => setTempCriticalC(e.target.value)}
                title="Critical thermal cutoff (°C)"
                required
              />
            </div>
          </div>
        </div>

        <div style={{ marginTop: '1.25rem', display: 'flex', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: '1rem' }}>
          <span style={{ fontSize: '0.875rem', color: 'var(--muted)' }}>
            BMS power limiting targets <strong style={{ color: 'var(--ink)' }}>{tempWarningC}°C</strong> warning ceiling and cuts off at <strong style={{ color: '#FB7185' }}>{tempCriticalC}°C</strong>.
          </span>
          <button
            type="submit"
            data-testid="intake-save-btn"
            className="btn btn-primary"
            disabled={isSaving}
          >
            {isSaving ? (
              <>
                <Loader2 size={16} className="spin-icon" />
                <span>Saving Specs...</span>
              </>
            ) : (
              <span>
                {mode === 'live'
                  ? 'Save Specs & Connect Live Analytics'
                  : 'Save Battery Specs & Apply'}
              </span>
            )}
          </button>
        </div>
      </form>

      {saveSuccess && (
        <div className="alert-banner alert-success" style={{ marginTop: '1rem' }} role="status">
          <CheckCircle2 size={18} color="#34D399" />
          <span style={{ fontSize: '0.9375rem' }}>{saveSuccess}</span>
        </div>
      )}

      {saveError && (
        <div className="alert-banner alert-danger" style={{ marginTop: '1rem' }} role="alert">
          <AlertTriangle size={18} color="#FB7185" />
          <span style={{ fontSize: '0.9375rem' }}>{saveError}</span>
        </div>
      )}
    </div>
  )
}
