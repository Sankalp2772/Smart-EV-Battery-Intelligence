import React from 'react'
import { ShieldCheck, ShieldAlert, Cpu } from 'lucide-react'
import { AnomalyScanResult } from '../types/telemetry'

interface AnomalyAlertsCardProps {
  scanResult: AnomalyScanResult | null
  isLoading: boolean
}

export const AnomalyAlertsCard: React.FC<AnomalyAlertsCardProps> = ({
  scanResult,
  isLoading,
}) => {
  if (isLoading && !scanResult) {
    return (
      <div className="card empty-state">
        <p className="empty-state-title">Scanning Telemetry for Anomalies...</p>
      </div>
    )
  }

  const anomalies = scanResult?.anomalies || []
  const faultCount = scanResult?.fault_count || 0

  return (
    <div className="card" aria-label="Anomaly & Safety Alerts Module">
      <div className="card-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          {faultCount > 0 ? (
            <ShieldAlert size={18} color="var(--accent-rose)" />
          ) : (
            <ShieldCheck size={18} color="var(--accent-green)" />
          )}
          <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>
            Safety Alerts & Anomaly Feed
          </span>
        </div>

        <div style={{ display: 'flex', gap: '0.4rem' }}>
          {faultCount > 0 && (
            <span className="status-pill status-offline" style={{ fontSize: '0.7rem' }}>
              {faultCount} Critical Fault{faultCount > 1 ? 's' : ''}
            </span>
          )}
          <span
            className={`status-pill ${anomalies.length > 0 ? 'status-degraded' : 'status-healthy'}`}
            style={{ fontSize: '0.7rem' }}
          >
            {anomalies.length} Total Flag{anomalies.length === 1 ? '' : 's'}
          </span>
        </div>
      </div>

      {anomalies.length === 0 ? (
        <div className="empty-state" style={{ padding: '2rem 1rem' }}>
          <ShieldCheck size={36} color="var(--accent-green)" />
          <p className="empty-state-title">No Active Safety Alerts</p>
          <p style={{ fontSize: '0.8125rem', maxWidth: '420px', lineHeight: 1.4 }}>
            All observed battery parameters (voltage, temperature, current, SOC rates) remain within
            engineering safety bounds.
          </p>
          <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)', fontStyle: 'italic', marginTop: '0.25rem' }}>
            *Disclaimer: The absence of flagged anomalies confirms nominal operation within telemetry
            thresholds; it does not replace periodic physical inspection.
          </span>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem', maxHeight: '380px', overflowY: 'auto' }}>
          {anomalies.map((item, idx) => {
            const isFault = item.is_fault
            const alertClass =
              item.severity === 'critical'
                ? 'alert-critical'
                : item.severity === 'high'
                ? 'alert-high'
                : 'alert-medium'

            return (
              <div key={`${item.timestamp}-${idx}`} className={`alert-item ${alertClass}`}>
                <div className="alert-header">
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                    <span className="alert-signal">{item.signal}</span>
                    <span
                      style={{
                        fontSize: '0.65rem',
                        fontWeight: 700,
                        textTransform: 'uppercase',
                        padding: '1px 6px',
                        borderRadius: '4px',
                        backgroundColor: isFault ? 'var(--accent-rose)' : 'var(--bg-card)',
                        color: isFault ? '#0b1120' : 'var(--text-primary)',
                      }}
                    >
                      {isFault ? 'Confirmed Fault' : 'Statistical Anomaly'}
                    </span>
                  </div>

                  <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
                    {new Date(item.timestamp).toLocaleTimeString()} UTC
                  </span>
                </div>

                <p className="alert-reason">{item.reason}</p>

                <div
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    fontSize: '0.7rem',
                    color: 'var(--text-muted)',
                    marginTop: '0.2rem',
                  }}
                >
                  <span>
                    Observed: <strong>{item.observed_value}</strong> | Threshold: {item.threshold_or_expected}
                  </span>
                  <span>
                    <Cpu size={10} style={{ display: 'inline', marginRight: '3px' }} />
                    {item.detection_method.replace('_', ' ')}
                  </span>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
