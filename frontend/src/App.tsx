import React from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider, ProtectedRoute } from './context/AuthContext'
import { AppShell } from './components/AppShell'
import { LoginPage, RegisterPage, ForgotPasswordPage } from './pages/AuthPages'
import { BatterySetupPage, BatteryProfilesPage } from './pages/BatteryConfigPages'
import { MainDashboardPage, LiveMonitoringPage } from './pages/DashboardAndLivePages'
import { TemperaturePredictionPage, AlertsPage } from './pages/PredictionAndAlertsPages'
import { AgentTriagePage } from './pages/AgentTriagePage'
import { UploadDataPage, HistoricalAnalysisPage, SessionDetailsPage } from './pages/HistoricalPages'
import { MqttConfigPage, ModelPerformancePage, SettingsPage } from './pages/SystemPages'
import { TwoPageLabApp } from './TwoPageLabApp'

const ShellRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <ProtectedRoute>
    <AppShell>{children}</AppShell>
  </ProtectedRoute>
)

export const App: React.FC = () => {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          {/* Public Auth Routes */}
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/forgot-password" element={<ForgotPasswordPage />} />

          {/* Protected Engineering Platform Routes */}
          <Route path="/dashboard" element={<ShellRoute><MainDashboardPage /></ShellRoute>} />
          <Route path="/battery-setup" element={<ShellRoute><BatterySetupPage /></ShellRoute>} />
          <Route path="/batteries" element={<ShellRoute><BatteryProfilesPage /></ShellRoute>} />
          <Route path="/live" element={<ShellRoute><LiveMonitoringPage /></ShellRoute>} />
          <Route path="/predictions" element={<ShellRoute><TemperaturePredictionPage /></ShellRoute>} />
          <Route path="/alerts" element={<ShellRoute><AlertsPage /></ShellRoute>} />
          <Route path="/triage" element={<ShellRoute><AgentTriagePage /></ShellRoute>} />
          <Route path="/historical" element={<ShellRoute><HistoricalAnalysisPage /></ShellRoute>} />
          <Route path="/upload" element={<ShellRoute><UploadDataPage /></ShellRoute>} />
          <Route path="/sessions/:id" element={<ShellRoute><SessionDetailsPage /></ShellRoute>} />
          <Route path="/mqtt" element={<ShellRoute><MqttConfigPage /></ShellRoute>} />
          <Route path="/model" element={<ShellRoute><ModelPerformancePage /></ShellRoute>} />
          <Route path="/settings" element={<ShellRoute><SettingsPage /></ShellRoute>} />

          {/* Standalone 2-page CSV/Simulator Lab */}
          <Route path="/lab" element={<TwoPageLabApp />} />

          {/* Default Redirect */}
          <Route path="/" element={<Navigate to="/dashboard" replace />} />
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}
