import { render, screen, fireEvent } from '@testing-library/react'
import { describe, it, expect, vi } from 'vitest'
import { HistoricalTable } from '../components/HistoricalTable'
import { syntheticTelemetryHistory } from './fixtures'

describe('HistoricalTable Component', () => {
  it('renders table headers and rows when items exist', () => {
    const handlePageChange = vi.fn()
    const paginated = {
      items: syntheticTelemetryHistory,
      total: 10,
      page: 1,
      page_size: 5,
      total_pages: 2,
    }

    render(
      <HistoricalTable
        paginatedData={paginated}
        currentPage={1}
        onPageChange={handlePageChange}
        isLoading={false}
      />,
    )

    expect(screen.getByText('Historical Ingested Telemetry')).toBeInTheDocument()
    expect(screen.getByText('10')).toBeInTheDocument() // Total count
    expect(screen.getByText('Voltage (V)')).toBeInTheDocument()
    expect(screen.getByText('SOC (%)')).toBeInTheDocument()
    expect(screen.getByText('Page 1 of 2')).toBeInTheDocument()

    // Test pagination button
    const nextBtn = screen.getByRole('button', { name: /Next/i })
    expect(nextBtn).not.toBeDisabled()
    fireEvent.click(nextBtn)
    expect(handlePageChange).toHaveBeenCalledWith(2)
  })

  it('renders empty table row when items list is empty', () => {
    render(
      <HistoricalTable
        paginatedData={{ items: [], total: 0, page: 1, page_size: 5, total_pages: 0 }}
        currentPage={1}
        onPageChange={vi.fn()}
        isLoading={false}
      />,
    )

    expect(screen.getByText('No historical records found for this vehicle.')).toBeInTheDocument()
  })
})
