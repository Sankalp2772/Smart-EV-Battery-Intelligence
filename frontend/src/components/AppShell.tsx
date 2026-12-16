import React from 'react'
import { NavLink, useNavigate } from 'react-router-dom'
import {
  LayoutDashboard,
  Radio,
  Thermometer,
  BellRing,
  History,
  UploadCloud,
  BatteryCharging,
  Wifi,
  Cpu,
  Settings,
  LogOut,
  PlusCircle,
  Bot,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Main Dashboard', icon: LayoutDashboard },
  { to: '/live', label: 'Live Monitoring', icon: Radio },
  { to: '/predictions', label: 'Temp Prediction', icon: Thermometer },
  { to: '/alerts', label: 'Alerts & Warnings', icon: BellRing },
  { to: '/triage', label: 'Pit-Crew AI Triage', icon: Bot },
  { to: '/historical', label: 'Historical Analysis', icon: History },
  { to: '/upload', label: 'Upload CSV / Excel', icon: UploadCloud },
  { to: '/batteries', label: 'Battery Profiles', icon: BatteryCharging },
  { to: '/battery-setup', label: 'Battery Config', icon: PlusCircle },
  { to: '/mqtt', label: 'MQTT Configuration', icon: Wifi },
  { to: '/model', label: 'Model Performance', icon: Cpu },
  { to: '/settings', label: 'Settings', icon: Settings },
]

export const AppShell: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, batteries, activeBattery, setActiveBatteryId, logout } = useAuth()
  const navigate = useNavigate()

  return (
    <div style={{ display: 'flex', minHeight: '100vh', backgroundColor: 'var(--paper)', color: 'var(--ink)' }}>
      {/* Left Motorsports Engineering Sidebar */}
      <aside
        style={{
          width: '264px',
          flexShrink: 0,
          backgroundColor: 'var(--surface-deep)',
          borderRight: '1px solid var(--line)',
          padding: '1.25rem 1rem',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'space-between',
          gap: '1rem',
        }}
      >
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '1.25rem', padding: '0 0.35rem' }}>
            <div className="brand-logo-badge" style={{ width: '40px', height: '40px' }}>
              <BatteryCharging size={22} color="#070B14" strokeWidth={2.5} />
            </div>
            <div>
              <div style={{ fontWeight: 800, fontSize: '0.95rem', textTransform: 'uppercase', letterSpacing: '-0.01em' }}>
                BUGGY THERMAL
              </div>
              <div style={{ fontSize: '0.75rem', fontFamily: 'var(--font-mono)', color: 'var(--accent)' }}>
                EV INTELLIGENCE
              </div>
            </div>
          </div>

          {/* Active Battery Selector */}
          <div style={{ marginBottom: '1.25rem' }}>
            <label
              htmlFor="active-battery-select"
              style={{ display: 'block', fontSize: '0.75rem', fontWeight: 700, textTransform: 'uppercase', color: 'var(--muted)', marginBottom: '0.35rem' }}
            >
              Active Buggy Pack
            </label>
            <select
              id="active-battery-select"
              className="select-input"
              style={{ width: '100%', padding: '0.5rem 0.75rem', fontSize: '0.875rem' }}
              value={activeBattery?.id || ''}
              onChange={(e) => setActiveBatteryId(e.target.value)}
            >
              {batteries.length === 0 ? (
                <option value="">No battery configured</option>
              ) : (
                batteries.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name} ({b.series_count}S{b.parallel_count}P)
                  </option>
                ))
              )}
            </select>
          </div>

          <nav aria-label="Main Sidebar Navigation" style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
            {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                style={({ isActive }) => ({
                  display: 'flex',
                  alignItems: 'center',
                  gap: '0.65rem',
                  padding: '0.6rem 0.85rem',
                  borderRadius: '12px',
                  textDecoration: 'none',
                  fontSize: '0.875rem',
                  fontWeight: isActive ? 700 : 500,
                  backgroundColor: isActive ? 'var(--accent)' : 'transparent',
                  color: isActive ? 'var(--on-accent)' : 'var(--muted)',
                  transition: 'background-color 0.15s ease',
                })}
              >
                <Icon size={17} />
                <span>{label}</span>
              </NavLink>
            ))}
          </nav>
        </div>

        <div style={{ borderTop: '1px solid var(--line)', paddingTop: '0.9rem' }}>
          <div style={{ fontSize: '0.875rem', fontWeight: 600, color: 'var(--ink)' }}>{user?.full_name}</div>
          <div style={{ fontSize: '0.75rem', fontFamily: 'var(--font-mono)', color: 'var(--muted)', marginBottom: '0.75rem', wordBreak: 'break-all' }}>
            {user?.email}
          </div>
          <button
            type="button"
            className="btn btn-secondary"
            style={{ width: '100%', minHeight: '40px', padding: '0.4rem 0.8rem', fontSize: '0.875rem' }}
            onClick={() => {
              logout()
              navigate('/login')
            }}
          >
            <LogOut size={15} />
            <span>Sign Out</span>
          </button>
        </div>
      </aside>

      {/* Main Content Area */}
      <main style={{ flex: 1, minWidth: 0, padding: '1.5rem 2rem', overflowX: 'hidden' }}>
        <div style={{ maxWidth: '1320px', margin: '0 auto', display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
          {children}
        </div>
      </main>
    </div>
  )
}
