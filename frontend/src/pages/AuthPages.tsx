import React, { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { BatteryCharging, AlertTriangle, CheckCircle2, Lock } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { buggyApi } from '../services/buggyApi'

const AuthCardShell: React.FC<{ title: string; subtitle: string; children: React.ReactNode }> = ({
  title,
  subtitle,
  children,
}) => (
  <div
    style={{
      minHeight: '100vh',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      padding: '2rem 1rem',
      backgroundColor: 'var(--paper)',
    }}
  >
    <div className="card" style={{ width: '100%', maxWidth: '460px', padding: '2rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '1.25rem' }}>
        <div className="brand-logo-badge">
          <BatteryCharging size={24} color="#070B14" strokeWidth={2.5} />
        </div>
        <div>
          <h1 style={{ fontSize: '1.25rem', fontWeight: 800, textTransform: 'uppercase', color: 'var(--ink)' }}>
            {title}
          </h1>
          <p style={{ fontSize: '0.875rem', color: 'var(--muted)' }}>{subtitle}</p>
        </div>
      </div>
      {children}
    </div>
  </div>
)

export const LoginPage: React.FC = () => {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setBusy(true)
    try {
      await login(email, password)
      navigate('/dashboard')
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Invalid email or password.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthCardShell title="Buggy Thermal Sign In" subtitle="Electric Buggy Battery Intelligence Platform">
      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        <div>
          <label htmlFor="login-email" style={{ display: 'block', fontSize: '0.875rem', color: 'var(--muted)', marginBottom: '0.35rem' }}>
            Email Address
          </label>
          <input
            id="login-email"
            type="email"
            className="select-input"
            style={{ width: '100%' }}
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
        </div>
        <div>
          <label htmlFor="login-password" style={{ display: 'block', fontSize: '0.875rem', color: 'var(--muted)', marginBottom: '0.35rem' }}>
            Password
          </label>
          <input
            id="login-password"
            type="password"
            className="select-input"
            style={{ width: '100%' }}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
        </div>

        {error && (
          <div className="alert-banner alert-danger" role="alert">
            <AlertTriangle size={18} color="#FB7185" />
            <span>{error}</span>
          </div>
        )}

        <button type="submit" className="btn btn-primary" disabled={busy}>
          <Lock size={16} />
          <span>{busy ? 'Signing In...' : 'Sign In'}</span>
        </button>

        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.875rem', marginTop: '0.5rem' }}>
          <Link to="/register" style={{ color: 'var(--accent)', fontWeight: 600 }}>Create account</Link>
          <Link to="/forgot-password" style={{ color: 'var(--muted)' }}>Forgot password?</Link>
        </div>
      </form>
    </AuthCardShell>
  )
}

export const RegisterPage: React.FC = () => {
  const { register } = useAuth()
  const navigate = useNavigate()
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setBusy(true)
    try {
      await register(email, password, fullName)
      navigate('/battery-setup')
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Registration failed.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthCardShell title="Create Engineer Account" subtitle="Configure your electric buggy battery after sign up">
      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        <div>
          <label htmlFor="reg-name" style={{ display: 'block', fontSize: '0.875rem', color: 'var(--muted)', marginBottom: '0.35rem' }}>
            Full Name
          </label>
          <input
            id="reg-name"
            type="text"
            className="select-input"
            style={{ width: '100%' }}
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            required
          />
        </div>
        <div>
          <label htmlFor="reg-email" style={{ display: 'block', fontSize: '0.875rem', color: 'var(--muted)', marginBottom: '0.35rem' }}>
            Email Address
          </label>
          <input
            id="reg-email"
            type="email"
            className="select-input"
            style={{ width: '100%' }}
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
        </div>
        <div>
          <label htmlFor="reg-password" style={{ display: 'block', fontSize: '0.875rem', color: 'var(--muted)', marginBottom: '0.35rem' }}>
            Password (minimum 8 characters)
          </label>
          <input
            id="reg-password"
            type="password"
            minLength={8}
            className="select-input"
            style={{ width: '100%' }}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
        </div>

        {error && (
          <div className="alert-banner alert-danger" role="alert">
            <AlertTriangle size={18} color="#FB7185" />
            <span>{error}</span>
          </div>
        )}

        <button type="submit" className="btn btn-primary" disabled={busy}>
          <span>{busy ? 'Creating Account...' : 'Register & Configure Battery'}</span>
        </button>

        <div style={{ fontSize: '0.875rem', textAlign: 'center', marginTop: '0.25rem' }}>
          Already registered? <Link to="/login" style={{ color: 'var(--accent)', fontWeight: 600 }}>Sign in</Link>
        </div>
      </form>
    </AuthCardShell>
  )
}

export const ForgotPasswordPage: React.FC = () => {
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [resetToken, setResetToken] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [step, setStep] = useState<'request' | 'reset'>('request')
  const [info, setInfo] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const requestReset = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    try {
      const res = await buggyApi.forgotPassword(email)
      setInfo(res.reset_token_preview ? `${res.message} Token: ${res.reset_token_preview}` : res.message)
      if (res.reset_token_preview) setResetToken(res.reset_token_preview)
      setStep('reset')
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Request failed.')
    }
  }

  const completeReset = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    try {
      const res = await buggyApi.resetPassword(email, resetToken, newPassword)
      setInfo(res.message)
      setTimeout(() => navigate('/login'), 1200)
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Password reset failed.')
    }
  }

  return (
    <AuthCardShell title="Reset Password" subtitle="Recover access to your engineering workspace">
      {step === 'request' ? (
        <form onSubmit={requestReset} style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          <input
            type="email"
            className="select-input"
            placeholder="Registered email address"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
          {error && <div className="alert-banner alert-danger">{error}</div>}
          <button type="submit" className="btn btn-primary">Generate Reset Token</button>
          <Link to="/login" style={{ color: 'var(--accent)', fontSize: '0.875rem', textAlign: 'center' }}>Back to Sign In</Link>
        </form>
      ) : (
        <form onSubmit={completeReset} style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          {info && (
            <div className="alert-banner alert-success">
              <CheckCircle2 size={18} color="#34D399" />
              <span style={{ fontSize: '0.875rem', wordBreak: 'break-all' }}>{info}</span>
            </div>
          )}
          <input
            type="text"
            className="select-input"
            placeholder="Reset token"
            value={resetToken}
            onChange={(e) => setResetToken(e.target.value)}
            required
          />
          <input
            type="password"
            minLength={8}
            className="select-input"
            placeholder="New password (min 8 chars)"
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
            required
          />
          {error && <div className="alert-banner alert-danger">{error}</div>}
          <button type="submit" className="btn btn-primary">Update Password</button>
        </form>
      )}
    </AuthCardShell>
  )
}
