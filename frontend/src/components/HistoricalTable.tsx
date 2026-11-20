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
    <div className="card" style={{ gap: '1rem' }} aria-label="Historical Telemetry Table">
      <div className="card-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <FileSpreadsheet size={18} color="#38bdf8" />
          <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>
            Historical Ingested Telemetry
          </span>
        </div>
        <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
          Total Persisted Records: <strong>{total}</strong>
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
                <td colSpan={9} style={{ textAlign: 'center', padding: '2.5rem', color: 'var(--text-muted)' }}>
                  {isLoading ? 'Querying records from persistence layer...' : 'No historical records found for this vehicle.'}
                </td>
              </tr>
            ) : (
              items.map((row) => (
                <tr key={row.id}>
                  <td>{new Date(row.timestamp).toISOString().replace('T', ' ').slice(0, 19)}</td>
                  <td>{row.voltage.toFixed(1)}</td>
                  <td style={{ color: row.current > 0 ? 'var(--accent-blue)' : row.current < 0 ? 'var(--accent-green)' : 'inherit' }}>
                    {row.current > 0 ? `+${row.current.toFixed(1)}` : row.current.toFixed(1)}
                  </td>
                  <td>{row.instantaneous_power_kw.toFixed(2)}</td>
                  <td>{row.battery_temperature.toFixed(1)}</td>
                  <td>{row.soc.toFixed(1)}%</td>
                  <td>{row.speed.toFixed(1)}</td>
                  <td>{row.odometer != null ? row.odometer.toFixed(1) : '—'}</td>
                  <td style={{ textTransform: 'capitalize' }}>{row.data_source}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Pagination Controls */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.8125rem' }}>
        <span style={{ color: 'var(--text-secondary)' }}>
          Page {currentPage} of {totalPages || 1}
        </span>

        <div style={{ display: 'flex', gap: '0.5rem' }}>
          <button
            type="button"
            className="btn btn-outline"
            style={{ padding: '0.3rem 0.65rem' }}
            disabled={currentPage <= 1 || isLoading}
            onClick={() => onPageChange(currentPage - 1)}
          >
            <ChevronLeft size={14} />
            <span>Prev</span>
          </button>
          <button
            type="button"
            className="btn btn-outline"
            style={{ padding: '0.3rem 0.65rem' }}
            disabled={currentPage >= totalPages || isLoading}
            onClick={() => onPageChange(currentPage + 1)}
          >
            <span>Next</span>
            <ChevronRight size={14} />
          </button>
        </div>
      </div>
    </div>
  )
}
