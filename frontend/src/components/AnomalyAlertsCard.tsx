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
      <div className="card empty-state" style={{ minHeight: '320px' }}>
        <p className="empty-state-title">Scanning Telemetry for Anomalies...</p>
      </div>
    )
  }

  const anomalies = scanResult?.anomalies || []
  const faultCount = scanResult?.fault_count || 0

  return (
    <div className="card" aria-label="Anomaly & Safety Alerts Module">
      <div className="card-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
          <div style={{ padding: '4px', borderRadius: '8px', background: faultCount > 0 ? 'rgba(225, 29, 72, 0.1)' : 'rgba(5, 150, 105, 0.1)' }}>
            {faultCount > 0 ? (
              <ShieldAlert size={18} color="#e11d48" />
            ) : (
              <ShieldCheck size={18} color="#059669" />
            )}
          </div>
          <span style={{ fontWeight: 700, fontSize: '0.95rem', color: 'var(--text-primary)' }}>
            Safety Alerts & Anomaly Feed
          </span>
        </div>

        <div style={{ display: 'flex', gap: '0.4rem' }}>
          {faultCount > 0 && (
            <span className="badge badge-rose" style={{ fontSize: '0.725rem' }}>
              {faultCount} Critical Fault{faultCount > 1 ? 's' : ''}
            </span>
          )}
          <span
            className={`badge ${anomalies.length > 0 ? 'badge-yellow' : 'badge-green'}`}
            style={{ fontSize: '0.725rem' }}
          >
            {anomalies.length} Total Flag{anomalies.length === 1 ? '' : 's'}
          </span>
        </div>
      </div>

      {anomalies.length === 0 ? (
        <div className="empty-state" style={{ padding: '2.5rem 1rem' }}>
          <div style={{ padding: '10px', borderRadius: '50%', background: 'rgba(5, 150, 105, 0.1)' }}>
            <ShieldCheck size={36} color="#059669" />
          </div>
          <p className="empty-state-title" style={{ marginTop: '0.5rem' }}>No Active Safety Alerts</p>
          <p style={{ fontSize: '0.825rem', maxWidth: '420px', lineHeight: 1.4, color: 'var(--text-secondary)' }}>
            All observed battery parameters (voltage, temperature, current, SOC rates) remain within
            engineering safety bounds.
          </p>
          <span style={{ fontSize: '0.725rem', color: 'var(--text-muted)', fontStyle: 'italic', marginTop: '0.25rem' }}>
            *Disclaimer: The absence of flagged anomalies confirms nominal operation within telemetry
            thresholds; it does not replace periodic physical inspection.
          </span>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem', maxHeight: '380px', overflowY: 'auto' }}>
          {anomalies.map((item, idx) => {
            const isFault = item.is_fault
            // Safely handle reason string or legacy array
            const recordAny = item as unknown as Record<string, unknown>
            const reasonText = typeof item.reason === 'string'
              ? item.reason
              : Array.isArray(recordAny.reasons)
              ? (recordAny.reasons as string[]).join(' | ')
              : 'Anomaly detected'

            return (
              <div
                key={idx}
                style={{
                  padding: '0.85rem 1rem',
                  backgroundColor: isFault ? '#fff1f2' : '#fffbeb',
                  border: `1px solid ${isFault ? '#fecdd3' : '#fde68a'}`,
                  borderRadius: '10px',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '0.35rem',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                    {isFault ? (
                      <span className="badge badge-rose">
                        Confirmed Fault
                      </span>
                    ) : (
                      <span className="badge badge-yellow">
                        Statistical Anomaly
                      </span>
                    )}
                    {item.detection_method === 'isolation_forest' && (
                      <span className="badge badge-purple" style={{ textTransform: 'uppercase' }}>
                        <Cpu size={11} style={{ marginRight: '2px' }} /> Isolation Forest
                      </span>
                    )}
                    <span style={{ fontSize: '0.725rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
                      {new Date(item.timestamp).toLocaleTimeString([], { hour12: false, hour: '2-digit', minute: '2-digit', second: '2-digit' })}
                    </span>
                  </div>

                  <span style={{ fontSize: '0.75rem', fontWeight: 600, color: isFault ? '#be123c' : '#b45309' }}>
                    Severity: {item.severity.toUpperCase()}
                  </span>
                </div>

                {/* Reason description */}
                <p style={{ fontSize: '0.825rem', color: 'var(--text-primary)', margin: '0.2rem 0' }}>
                  {reasonText}
                </p>

                {/* Signal details */}
                <div style={{ display: 'flex', gap: '1rem', fontSize: '0.725rem', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)' }}>
                  <span>Signal: {item.signal}</span>
                  <span>Observed: {item.observed_value.toFixed(2)}</span>
                  <span>Threshold: {item.threshold_or_expected.toFixed(2)}</span>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
