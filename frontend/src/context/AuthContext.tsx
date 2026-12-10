import React, { createContext, useContext, useEffect, useState, useCallback } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import {
  ACTIVE_BATTERY_KEY,
  AuthUser,
  BatteryProfileData,
  buggyApi,
  TOKEN_STORAGE_KEY,
} from '../services/buggyApi'

interface AuthContextValue {
  user: AuthUser | null
  loading: boolean
  batteries: BatteryProfileData[]
  activeBattery: BatteryProfileData | null
  setActiveBatteryId: (id: string) => void
  refreshBatteries: () => Promise<BatteryProfileData[]>
  login: (email: string, password: string) => Promise<void>
  register: (email: string, password: string, fullName: string) => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<AuthUser | null>(null)
  const [loading, setLoading] = useState<boolean>(true)
  const [batteries, setBatteries] = useState<BatteryProfileData[]>([])
  const [activeBatteryId, setActiveBatteryIdState] = useState<string>(
    () => localStorage.getItem(ACTIVE_BATTERY_KEY) || ''
  )

  const setActiveBatteryId = useCallback((id: string) => {
    localStorage.setItem(ACTIVE_BATTERY_KEY, id)
    setActiveBatteryIdState(id)
  }, [])

  const refreshBatteries = useCallback(async () => {
    try {
      const list = await buggyApi.listBatteries()
      setBatteries(list)
      if (list.length > 0 && (!activeBatteryId || !list.some((b) => b.id === activeBatteryId))) {
        setActiveBatteryId(list[0].id)
      }
      return list
    } catch {
      return []
    }
  }, [activeBatteryId, setActiveBatteryId])

  useEffect(() => {
    const init = async () => {
      const token = localStorage.getItem(TOKEN_STORAGE_KEY)
      if (!token) {
        setLoading(false)
        return
      }
      try {
        const u = await buggyApi.me()
        setUser(u)
        await refreshBatteries()
      } catch {
        localStorage.removeItem(TOKEN_STORAGE_KEY)
        setUser(null)
      } finally {
        setLoading(false)
      }
    }
    init()
  }, [refreshBatteries])

  const login = async (email: string, password: string) => {
    const res = await buggyApi.login(email, password)
    localStorage.setItem(TOKEN_STORAGE_KEY, res.access_token)
    setUser(res.user)
    await refreshBatteries()
  }

  const register = async (email: string, password: string, fullName: string) => {
    const res = await buggyApi.register(email, password, fullName)
    localStorage.setItem(TOKEN_STORAGE_KEY, res.access_token)
    setUser(res.user)
    await refreshBatteries()
  }

  const logout = () => {
    localStorage.removeItem(TOKEN_STORAGE_KEY)
    setUser(null)
    setBatteries([])
  }

  const activeBattery = batteries.find((b) => b.id === activeBatteryId) || batteries[0] || null

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        batteries,
        activeBattery,
        setActiveBatteryId,
        refreshBatteries,
        login,
        register,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}

export const ProtectedRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, loading } = useAuth()
  const location = useLocation()

  if (loading) {
    return (
      <div className="app-container" style={{ paddingTop: '4rem', textAlign: 'center' }}>
        <p className="empty-state-title">Verifying Session...</p>
      </div>
    )
  }

  if (!user) {
    return <Navigate to="/login" state={{ from: location }} replace />
  }

  return <>{children}</>
}
