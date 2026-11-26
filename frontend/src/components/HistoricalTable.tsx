import React from 'react'
import { ChevronLeft, ChevronRight, FileSpreadsheet } from 'lucide-react'
import { PaginatedTelemetry } from '../types/telemetry'

interface HistoricalTableProps {
  paginatedData: PaginatedTelemetry | null
  currentPage: number
  onPageChange: (page: number) => void
  isLoading: boolean
}

export const HistoricalTable: React.FC<HistoricalTableProps> = ({
  paginatedData,
  currentPage,
  onPageChange,
  isLoading,
}) => {
  const items = paginatedData?.items || []
  const total = paginatedData?.total || 0
  const totalPages = paginatedData?.total_pages || 1

  return (
    <div className="card" style={{ gap: '1.25rem' }} aria-label="Historical Telemetry Table">
      <div className="card-header" style={{ marginBottom: 0 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
          <div style={{ padding: '4px', borderRadius: '8px', background: 'rgba(2, 132, 199, 0.1)' }}>
            <FileSpreadsheet size={18} color="#0284c7" />
          </div>
          <span style={{ fontWeight: 700, fontSize: '0.95rem', color: 'var(--text-primary)' }}>
            Historical Ingested Telemetry
          </span>
        </div>
        <span style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
          Total Persisted Records: <strong style={{ color: 'var(--text-primary)' }}>{total}</strong>
        </span>
      </div>

      <div className="table-container">
        <table className="data-table">
          <thead>
            <tr>
              <th>Timestamp (UTC)</th>
              <th>Voltage (V)</th>
              <th>Current (A)</th>
              <th>Power (kW)</th>
              <th>Temp (°C)</th>
              <th>SOC (%)</th>
              <th>Speed (km/h)</th>
              <th>Odometer (km)</th>
              <th>Source</th>
            </tr>
          </thead>
          <tbody>
            {items.length === 0 ? (
              <tr>
                <td colSpan={9} style={{ textAlign: 'center', padding: '3rem', color: 'var(--text-muted)' }}>
                  {isLoading ? 'Querying records from persistence layer...' : 'No historical records found for this vehicle.'}
                </td>
              </tr>
            ) : (
              items.map((row) => (
                <tr key={row.id}>
                  <td style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem' }}>
                    {new Date(row.timestamp).toISOString().replace('T', ' ').substring(0, 19)}
                  </td>
                  <td style={{ fontWeight: 600 }}>{row.voltage.toFixed(1)}</td>
                  <td style={{ fontWeight: 600, color: row.current >= 0 ? '#0284c7' : '#059669' }}>
                    {row.current >= 0 ? `+${row.current.toFixed(1)}` : row.current.toFixed(1)}
                  </td>
                  <td style={{ fontWeight: 600 }}>
                    {row.instantaneous_power_kw.toFixed(2)}
                  </td>
                  <td>
                    <span
                      style={{
                        color: row.battery_temperature >= 45 ? '#e11d48' : row.battery_temperature >= 35 ? '#d97706' : '#0284c7',
                        fontWeight: 600,
                      }}
                    >
                      {row.battery_temperature.toFixed(1)}
                    </span>
                  </td>
                  <td>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                      <span style={{ fontWeight: 600 }}>{row.soc.toFixed(1)}</span>
                      <div
                        style={{
                          width: '36px',
                          height: '5px',
                          background: '#e2e8f0',
                          borderRadius: '4px',
                          overflow: 'hidden',
                        }}
                      >
                        <div
                          style={{
                            width: `${Math.min(100, Math.max(0, row.soc))}%`,
                            height: '100%',
                            background: row.soc > 50 ? '#059669' : row.soc > 20 ? '#d97706' : '#e11d48',
                          }}
                        />
                      </div>
                    </div>
                  </td>
                  <td>{row.speed.toFixed(1)}</td>
                  <td style={{ color: 'var(--text-muted)' }}>
                    {row.odometer !== null && row.odometer !== undefined ? row.odometer.toFixed(1) : '--'}
                  </td>
                  <td>
                    <span
                      className={`badge ${row.data_source === 'hardware' ? 'badge-green' : row.data_source === 'mqtt' ? 'badge-blue' : 'badge-purple'}`}
                      style={{ textTransform: 'uppercase', fontSize: '0.675rem' }}
                    >
                      {row.data_source || 'simulator'}
                    </span>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Pagination Controls */}
      {totalPages > 1 && (
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: '0.75rem', flexWrap: 'wrap', gap: '0.5rem' }}>
          <span style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
            Page {currentPage} of {totalPages}
          </span>
          <div style={{ display: 'flex', gap: '0.4rem' }}>
            <button
              type="button"
              className="btn btn-secondary"
              disabled={currentPage <= 1 || isLoading}
              onClick={() => onPageChange(currentPage - 1)}
              style={{ padding: '0.35rem 0.75rem' }}
            >
              <ChevronLeft size={16} /> Previous
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              disabled={currentPage >= totalPages || isLoading}
              onClick={() => onPageChange(currentPage + 1)}
              style={{ padding: '0.35rem 0.75rem' }}
            >
              Next <ChevronRight size={16} />
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
