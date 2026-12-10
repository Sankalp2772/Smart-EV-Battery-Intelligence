import React, { useEffect, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { BatteryCharging, CheckCircle2, AlertTriangle, Trash2, Edit3, Plus } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { buggyApi } from '../services/buggyApi'

export const BatterySetupPage: React.FC = () => {
  const { batteries, refreshBatteries, setActiveBatteryId } = useAuth()
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const editId = searchParams.get('edit')

  const [name, setName] = useState('Baja Electric Buggy Pack')
  const [chemistry, setChemistry] = useState('LiFePO4')
  const [cellManufacturer, setCellManufacturer] = useState('')
  const [cellModel, setCellModel] = useState('')
  const [seriesCount, setSeriesCount] = useState('16')
  const [parallelCount, setParallelCount] = useState('4')
  const [nomCellV, setNomCellV] = useState('3.2')
  const [maxCellV, setMaxCellV] = useState('3.65')
  const [minCellV, setMinCellV] = useState('2.5')
  const [nomPackV, setNomPackV] = useState('51.2')
  const [maxPackV, setMaxPackV] = useState('58.4')
  const [nomCapAh, setNomCapAh] = useState('100')
  const [energyKwh, setEnergyKwh] = useState('5.12')

  const [maxContA, setMaxContA] = useState('120')
  const [maxPeakA, setMaxPeakA] = useState('180')
  const [maxChargeA, setMaxChargeA] = useState('50')
  const [maxPowerKw, setMaxPowerKw] = useState('8.0')

  const [maxCellTemp, setMaxCellTemp] = useState('60')
  const [warnTemp, setWarnTemp] = useState('45')
  const [critTemp, setCritTemp] = useState('55')
  const [maxDelta, setMaxDelta] = useState('8')
  const [sensorCount, setSensorCount] = useState('3')
  const [sensorLocations, setSensorLocations] = useState('pack_front, pack_center, pack_rear')
  const [ambientAvail, setAmbientAvail] = useState(true)
  const [coolingType, setCoolingType] = useState('forced_air')
  const [bmsMfg, setBmsMfg] = useState('')
  const [bmsModel, setBmsModel] = useState('')
  const [bmsLimit, setBmsLimit] = useState('60')

  const [saving, setSaving] = useState(false)
  const [msg, setMsg] = useState<string | null>(null)
  const [err, setErr] = useState<string | null>(null)

  useEffect(() => {
    if (!editId) return
    const existing = batteries.find((b) => b.id === editId)
    if (!existing) return
    setName(existing.name)
    setChemistry(existing.chemistry)
    setCellManufacturer(existing.cell_manufacturer || '')
    setCellModel(existing.cell_model || '')
    setSeriesCount(String(existing.series_count))
    setParallelCount(String(existing.parallel_count))
    setNomCellV(String(existing.nominal_cell_voltage))
    setMaxCellV(String(existing.max_cell_voltage))
    setMinCellV(String(existing.min_cell_voltage))
    setNomPackV(String(existing.nominal_voltage))
    setMaxPackV(String(existing.max_pack_voltage))
    setNomCapAh(String(existing.nominal_capacity))
    setEnergyKwh(String(existing.total_energy_kwh))
    setMaxContA(String(existing.electrical_limits?.max_continuous_discharge_a ?? 120))
    setMaxPeakA(String(existing.electrical_limits?.max_peak_discharge_a ?? 180))
    setMaxChargeA(String(existing.electrical_limits?.max_charge_current_a ?? 50))
    setMaxPowerKw(String(existing.electrical_limits?.max_discharge_power_kw ?? 8.0))
    setMaxCellTemp(String(existing.thermal_limits?.max_cell_temp_c ?? 60))
    setWarnTemp(String(existing.thermal_limits?.warning_temp_c ?? 45))
    setCritTemp(String(existing.thermal_limits?.critical_temp_c ?? 55))
    setMaxDelta(String(existing.thermal_limits?.max_sensor_delta_c ?? 8))
    setSensorCount(String(existing.thermal_limits?.sensor_count ?? 3))
    setSensorLocations((existing.thermal_limits?.sensor_locations || ['pack_center']).join(', '))
    setAmbientAvail(Boolean(existing.thermal_limits?.ambient_sensor_available ?? true))
    setCoolingType(existing.cooling_configuration?.cooling_type || 'forced_air')
    setBmsMfg(existing.bms_configuration?.manufacturer || '')
    setBmsModel(existing.bms_configuration?.model || '')
    setBmsLimit(String(existing.bms_configuration?.bms_temp_limit_c ?? ''))
  }, [editId, batteries])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setErr(null)
    setMsg(null)
    setSaving(true)

    const payload = {
      name,
      chemistry,
      cell_manufacturer: cellManufacturer || null,
      cell_model: cellModel || null,
      series_count: Number(seriesCount),
      parallel_count: Number(parallelCount),
      nominal_cell_voltage: Number(nomCellV),
      max_cell_voltage: Number(maxCellV),
      min_cell_voltage: Number(minCellV),
      nominal_voltage: Number(nomPackV),
      max_pack_voltage: Number(maxPackV),
      nominal_capacity: Number(nomCapAh),
      total_energy_kwh: Number(energyKwh),
      electrical_limits: {
        max_continuous_discharge_a: Number(maxContA),
        max_peak_discharge_a: Number(maxPeakA),
        max_charge_current_a: Number(maxChargeA),
        max_discharge_power_kw: Number(maxPowerKw),
      },
      thermal_limits: {
        max_cell_temp_c: Number(maxCellTemp),
        warning_temp_c: Number(warnTemp),
        critical_temp_c: Number(critTemp),
        max_sensor_delta_c: Number(maxDelta),
        sensor_count: Number(sensorCount),
        sensor_locations: sensorLocations.split(',').map((s) => s.trim()).filter(Boolean),
        ambient_sensor_available: ambientAvail,
      },
      cooling_configuration: { cooling_type: coolingType },
      bms_configuration: {
        manufacturer: bmsMfg || null,
        model: bmsModel || null,
        bms_temp_limit_c: bmsLimit ? Number(bmsLimit) : null,
      },
    }

    try {
      const saved = editId
        ? await buggyApi.updateBattery(editId, payload)
        : await buggyApi.createBattery(payload)
      setActiveBatteryId(saved.id)
      await refreshBatteries()
      setMsg(`Battery profile "${saved.name}" saved successfully.`)
      setTimeout(() => navigate('/dashboard'), 900)
    } catch (error: any) {
      const detail = error?.response?.data?.detail
      setErr(typeof detail === 'string' ? detail : JSON.stringify(detail || 'Validation error'))
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="card" style={{ padding: '1.75rem' }}>
      <div className="card-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem' }}>
          <BatteryCharging size={22} color="#38BDF8" />
          <span style={{ fontSize: '1.1rem', fontWeight: 800 }}>
            {editId ? 'Edit Battery Configuration' : 'Configure Electric Buggy Battery'}
          </span>
        </div>
      </div>

      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
        {/* Battery Specs */}
        <div>
          <h3 style={{ fontSize: '0.95rem', fontWeight: 800, color: 'var(--accent)', marginBottom: '0.75rem', textTransform: 'uppercase' }}>
            1. Cell &amp; Pack Specifications
          </h3>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '0.85rem' }}>
            <Field label="Profile Name" value={name} onChange={setName} required />
            <Field label="Chemistry" value={chemistry} onChange={setChemistry} required />
            <Field label="Cell Manufacturer" value={cellManufacturer} onChange={setCellManufacturer} />
            <Field label="Cell Model" value={cellModel} onChange={setCellModel} />
            <Field label="Series Cells (S)" value={seriesCount} onChange={setSeriesCount} type="number" required />
            <Field label="Parallel Cells (P)" value={parallelCount} onChange={setParallelCount} type="number" required />
            <Field label="Nominal Cell V" value={nomCellV} onChange={setNomCellV} type="number" required />
            <Field label="Max Cell V" value={maxCellV} onChange={setMaxCellV} type="number" required />
            <Field label="Min Cell V" value={minCellV} onChange={setMinCellV} type="number" required />
            <Field label="Nominal Pack V" value={nomPackV} onChange={setNomPackV} type="number" required />
            <Field label="Max Pack V" value={maxPackV} onChange={setMaxPackV} type="number" required />
            <Field label="Nominal Capacity (Ah)" value={nomCapAh} onChange={setNomCapAh} type="number" required />
            <Field label="Total Energy (kWh)" value={energyKwh} onChange={setEnergyKwh} type="number" required />
          </div>
        </div>

        {/* Electrical Limits */}
        <div>
          <h3 style={{ fontSize: '0.95rem', fontWeight: 800, color: 'var(--accent)', marginBottom: '0.75rem', textTransform: 'uppercase' }}>
            2. Electrical Limits
          </h3>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '0.85rem' }}>
            <Field label="Max Continuous Discharge (A)" value={maxContA} onChange={setMaxContA} type="number" required />
            <Field label="Max Peak Discharge (A)" value={maxPeakA} onChange={setMaxPeakA} type="number" required />
            <Field label="Max Charging Current (A)" value={maxChargeA} onChange={setMaxChargeA} type="number" required />
            <Field label="Max Discharge Power (kW)" value={maxPowerKw} onChange={setMaxPowerKw} type="number" required />
          </div>
        </div>

        {/* Thermal & BMS Configuration */}
        <div>
          <h3 style={{ fontSize: '0.95rem', fontWeight: 800, color: 'var(--accent)', marginBottom: '0.75rem', textTransform: 'uppercase' }}>
            3. Thermal, Cooling &amp; BMS Limits
          </h3>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '0.85rem' }}>
            <Field label="Max Permitted Cell Temp (°C)" value={maxCellTemp} onChange={setMaxCellTemp} type="number" required />
            <Field label="Warning Temp (°C)" value={warnTemp} onChange={setWarnTemp} type="number" required />
            <Field label="Critical Temp (°C)" value={critTemp} onChange={setCritTemp} type="number" required />
            <Field label="Max Sensor Delta (°C)" value={maxDelta} onChange={setMaxDelta} type="number" required />
            <Field label="Number of Temp Sensors" value={sensorCount} onChange={setSensorCount} type="number" required />
            <Field label="Sensor Locations (comma sep)" value={sensorLocations} onChange={setSensorLocations} />
            <Field label="Cooling Type" value={coolingType} onChange={setCoolingType} />
            <Field label="BMS Manufacturer" value={bmsMfg} onChange={setBmsMfg} />
            <Field label="BMS Model" value={bmsModel} onChange={setBmsModel} />
            <Field label="BMS Temp Limit (°C)" value={bmsLimit} onChange={setBmsLimit} type="number" />
          </div>
          <label style={{ display: 'inline-flex', alignItems: 'center', gap: '0.5rem', marginTop: '0.85rem', fontSize: '0.9rem' }}>
            <input type="checkbox" checked={ambientAvail} onChange={(e) => setAmbientAvail(e.target.checked)} />
            <span>Ambient temperature sensor available</span>
          </label>
        </div>

        {msg && (
          <div className="alert-banner alert-success">
            <CheckCircle2 size={18} color="#34D399" />
            <span>{msg}</span>
          </div>
        )}
        {err && (
          <div className="alert-banner alert-danger">
            <AlertTriangle size={18} color="#FB7185" />
            <span>{err}</span>
          </div>
        )}

        <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem' }}>
          <button type="submit" className="btn btn-primary" disabled={saving}>
            {saving ? 'Saving Profile...' : editId ? 'Update Battery Profile' : 'Save Battery Profile'}
          </button>
        </div>
      </form>
    </div>
  )
}

const Field: React.FC<{
  label: string
  value: string
  onChange: (v: string) => void
  type?: string
  required?: boolean
}> = ({ label, value, onChange, type = 'text', required = false }) => (
  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
    <label style={{ fontSize: '0.8rem', fontWeight: 600, color: 'var(--muted)' }}>{label}</label>
    <input
      type={type}
      step={type === 'number' ? 'any' : undefined}
      className="select-input"
      style={{ fontFamily: type === 'number' ? 'var(--font-mono)' : 'var(--font-sans)' }}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      required={required}
    />
  </div>
)

export const BatteryProfilesPage: React.FC = () => {
  const { batteries, activeBattery, setActiveBatteryId, refreshBatteries } = useAuth()
  const navigate = useNavigate()

  const handleDelete = async (id: string) => {
    await buggyApi.deleteBattery(id)
    await refreshBatteries()
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h1 style={{ fontSize: '1.5rem', fontWeight: 800, textTransform: 'uppercase' }}>Saved Battery Profiles</h1>
          <p style={{ color: 'var(--muted)', fontSize: '0.9375rem' }}>Select, edit, or manage your electric buggy battery configurations.</p>
        </div>
        <button type="button" className="btn btn-primary" onClick={() => navigate('/battery-setup')}>
          <Plus size={16} />
          <span>New Battery Profile</span>
        </button>
      </div>

      {batteries.length === 0 ? (
        <div className="card empty-state">
          <p className="empty-state-title">No Battery Profiles Configured</p>
          <p>Create your electric buggy pack specifications to unlock thermal forecasts and alerts.</p>
          <button type="button" className="btn btn-primary" onClick={() => navigate('/battery-setup')}>
            Configure First Battery
          </button>
        </div>
      ) : (
        <div className="analytics-grid">
          {batteries.map((b) => {
            const isSelected = activeBattery?.id === b.id
            return (
              <div key={b.id} className="card" style={{ borderColor: isSelected ? 'var(--accent)' : 'var(--line)' }}>
                <div className="card-header">
                  <span>{b.name}</span>
                  <span className={`badge ${isSelected ? 'badge-green' : 'badge-blue'}`}>
                    {isSelected ? 'ACTIVE' : b.chemistry}
                  </span>
                </div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.9rem', display: 'flex', flexDirection: 'column', gap: '0.35rem', color: 'var(--muted)' }}>
                  <div>Config: <strong style={{ color: 'var(--ink)' }}>{b.series_count}S{b.parallel_count}P</strong> · {b.nominal_voltage}V ({b.total_energy_kwh} kWh)</div>
                  <div>Discharge Ceiling: <strong style={{ color: 'var(--ink)' }}>{b.electrical_limits?.max_continuous_discharge_a} A</strong> (Peak {b.electrical_limits?.max_peak_discharge_a} A)</div>
                  <div>Thermal Limits: <strong style={{ color: '#FBBF24' }}>{b.thermal_limits?.warning_temp_c}°C Warn</strong> / <strong style={{ color: '#FB7185' }}>{b.thermal_limits?.critical_temp_c}°C Crit</strong></div>
                </div>
                <div style={{ display: 'flex', gap: '0.5rem', marginTop: '1rem', flexWrap: 'wrap' }}>
                  {!isSelected && (
                    <button type="button" className="btn btn-primary" style={{ minHeight: '40px', padding: '0.4rem 0.9rem', fontSize: '0.8rem' }} onClick={() => setActiveBatteryId(b.id)}>
                      Set Active
                    </button>
                  )}
                  <button type="button" className="btn btn-secondary" style={{ minHeight: '40px', padding: '0.4rem 0.9rem', fontSize: '0.8rem' }} onClick={() => navigate(`/battery-setup?edit=${b.id}`)}>
                    <Edit3 size={14} /> Edit
                  </button>
                  <button type="button" className="btn btn-outline" style={{ minHeight: '40px', padding: '0.4rem 0.9rem', fontSize: '0.8rem' }} onClick={() => handleDelete(b.id)}>
                    <Trash2 size={14} /> Delete
                  </button>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
