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
      <div className="card-header" style={{ flexWrap: 'wrap', gap: '0.5rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
          <div style={{ padding: '6px', borderRadius: '10px', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)' }}>
            {faultCount > 0 ? (
              <ShieldAlert size={18} color="#FB7185" />
            ) : (
              <ShieldCheck size={18} color="#34D399" />
            )}
          </div>
          <span style={{ fontWeight: 800, fontSize: '1rem', color: 'var(--ink)' }}>
            Safety Alerts &amp; Anomaly Feed
          </span>
        </div>

        <div style={{ display: 'flex', gap: '0.45rem', flexWrap: 'wrap' }}>
          {faultCount > 0 && (
            <span className="badge badge-rose">
              {faultCount} Critical Fault{faultCount > 1 ? 's' : ''}
            </span>
          )}
          <span className={`badge ${anomalies.length > 0 ? 'badge-yellow' : 'badge-green'}`}>
            {anomalies.length} Total Flag{anomalies.length === 1 ? '' : 's'}
          </span>
        </div>
      </div>

      {anomalies.length === 0 ? (
        <div className="empty-state" style={{ padding: '2.25rem 1rem' }}>
          <div style={{ padding: '12px', borderRadius: '14px', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)' }}>
            <ShieldCheck size={36} color="#34D399" />
          </div>
          <p className="empty-state-title" style={{ marginTop: '0.5rem' }}>No Active Safety Alerts</p>
          <p style={{ fontSize: '0.9375rem', maxWidth: '420px', lineHeight: 1.5, color: 'var(--muted)' }}>
            All observed battery parameters (voltage, temperature, current, SOC rates) remain within
            engineering safety bounds.
          </p>
          <span style={{ fontSize: '0.875rem', color: 'var(--muted)', fontStyle: 'italic', marginTop: '0.25rem' }}>
            *Disclaimer: The absence of flagged anomalies confirms nominal operation within telemetry
            thresholds; it does not replace periodic physical inspection.
          </span>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', maxHeight: '380px', overflowY: 'auto' }}>
          {anomalies.map((item, idx) => {
            const isFault = item.is_fault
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
                  padding: '0.95rem 1.05rem',
                  backgroundColor: isFault ? 'var(--tint-rose)' : 'var(--tint-yellow)',
                  border: `1px solid ${isFault ? 'var(--accent-rose)' : 'var(--accent-yellow)'}`,
                  borderRadius: '14px',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '0.4rem',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.4rem' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', flexWrap: 'wrap' }}>
                    {isFault ? (
                      <span className="badge badge-rose">Confirmed Fault</span>
                    ) : (
                      <span className="badge badge-yellow">Statistical Anomaly</span>
                    )}
                    {item.detection_method === 'isolation_forest' && (
                      <span className="badge badge-purple" style={{ textTransform: 'uppercase' }}>
                        <Cpu size={13} /> Isolation Forest
                      </span>
                    )}
                    <span style={{ fontSize: '0.875rem', color: 'var(--muted)', fontFamily: 'var(--font-mono)' }}>
                      {new Date(item.timestamp).toLocaleTimeString([], {
                        hour12: false,
                        hour: '2-digit',
                        minute: '2-digit',
                        second: '2-digit',
                      })}
                    </span>
                  </div>

                  <span
                    style={{
                      fontSize: '0.875rem',
                      fontWeight: 700,
                      fontFamily: 'var(--font-mono)',
                      color: isFault ? '#FB7185' : '#FBBF24',
                    }}
                  >
                    Severity: {item.severity.toUpperCase()}
                  </span>
                </div>

                <p style={{ fontSize: '0.9375rem', color: 'var(--ink)', margin: '0.2rem 0' }}>
                  {reasonText}
                </p>

                <div style={{ display: 'flex', gap: '1rem', flexWrap: 'wrap', fontSize: '0.875rem', color: 'var(--muted)', fontFamily: 'var(--font-mono)' }}>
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
