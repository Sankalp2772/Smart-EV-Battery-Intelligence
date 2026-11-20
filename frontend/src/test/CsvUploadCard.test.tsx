import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { CsvUploadCard } from '../components/CsvUploadCard'
import { api, ApiError } from '../services/api'
import { CsvUploadResponse, VehicleProfile } from '../types/telemetry'

describe('CsvUploadCard Component', () => {
  const mockProfiles: VehicleProfile[] = [
    {
      id: 'p-1',
      vehicle_id: 'EV-FIELD-001',
      display_name: 'Field Fleet Van',
      battery_pack_name: '60V Pack',
      data_source_type: 'uploaded_file',
      created_at: '2026-10-24T10:00:00Z',
      updated_at: '2026-10-24T10:00:00Z',
    },
  ]

  beforeEach(() => {
    vi.restoreAllMocks()
  })

  it('renders upload panel with file input and disabled upload button initially', () => {
    render(
      <CsvUploadCard
        currentVehicleId="EV-FIELD-001"
        profiles={mockProfiles}
        onUploadSuccess={vi.fn()}
      />
    )

    expect(screen.getByText(/Data Source: Ingest Battery Telemetry CSV/i)).toBeInTheDocument()
    const submitBtn = screen.getByTestId('upload-submit-btn')
    expect(submitBtn).toBeDisabled()
    expect(screen.getByTestId('csv-file-input')).toBeInTheDocument()
  })

  it('allows file selection and triggers upload API call successfully', async () => {
    const mockSuccessResponse: CsvUploadResponse = {
      filename: 'concept_log.csv',
      vehicle_id: 'EV-FIELD-001',
      total_rows: 50,
      inserted_count: 48,
      duplicate_count: 0,
      invalid_rows: 2,
      errors: [{ row: 12, error: 'Voltage out of range' }],
    }

    const uploadSpy = vi.spyOn(api, 'uploadCsv').mockResolvedValue(mockSuccessResponse)
    const onUploadSuccessMock = vi.fn()

    render(
      <CsvUploadCard
        currentVehicleId="EV-FIELD-001"
        profiles={mockProfiles}
        onUploadSuccess={onUploadSuccessMock}
      />
    )

    const file = new File(['Timestamp,Voltage,Current,Temperature,SOC\n2026-10-24,57.2,10,30,85'], 'concept_log.csv', {
      type: 'text/csv',
    })

    const input = screen.getByTestId('csv-file-input')
    fireEvent.change(input, { target: { files: [file] } })

    expect(screen.getByText(/Ready: concept_log.csv/i)).toBeInTheDocument()

    const submitBtn = screen.getByTestId('upload-submit-btn')
    expect(submitBtn).not.toBeDisabled()

    fireEvent.click(submitBtn)

    await waitFor(() => {
      expect(uploadSpy).toHaveBeenCalledTimes(1)
    })
    expect(uploadSpy).toHaveBeenCalledWith(file, 'EV-FIELD-001')
    expect(onUploadSuccessMock).toHaveBeenCalledWith(mockSuccessResponse)

    // Summary rendered
    expect(screen.getByTestId('upload-result-summary')).toBeInTheDocument()
    expect(screen.getByText(/Ingestion Completed for concept_log.csv/i)).toBeInTheDocument()
    expect(screen.getByText('48')).toBeInTheDocument() // inserted
    expect(screen.getByText('2')).toBeInTheDocument() // invalid
  })

  it('handles custom vehicle ID override', async () => {
    const mockSuccessResponse: CsvUploadResponse = {
      filename: 'pack_custom.csv',
      vehicle_id: 'CUSTOM-EV-999',
      total_rows: 10,
      inserted_count: 10,
      duplicate_count: 0,
      invalid_rows: 0,
      errors: [],
    }

    const uploadSpy = vi.spyOn(api, 'uploadCsv').mockResolvedValue(mockSuccessResponse)

    render(
      <CsvUploadCard
        currentVehicleId="EV-FIELD-001"
        profiles={mockProfiles}
        onUploadSuccess={vi.fn()}
      />
    )

    // Toggle custom ID
    fireEvent.click(screen.getByText(/\+ Custom ID/i))
    const customInput = screen.getByTestId('custom-vehicle-input')
    fireEvent.change(customInput, { target: { value: 'CUSTOM-EV-999' } })

    const file = new File(['test'], 'pack_custom.csv', { type: 'text/csv' })
    const input = screen.getByTestId('csv-file-input')
    fireEvent.change(input, { target: { files: [file] } })

    fireEvent.click(screen.getByTestId('upload-submit-btn'))

    await waitFor(() => {
      expect(uploadSpy).toHaveBeenCalledWith(file, 'CUSTOM-EV-999')
    })
  })

  it('displays error banner and prevents dashboard failure on upload rejection', async () => {
    vi.spyOn(api, 'uploadCsv').mockRejectedValue(
      new ApiError(400, 'CSV is missing required battery telemetry columns: voltage, current.')
    )

    render(
      <CsvUploadCard
        currentVehicleId="EV-FIELD-001"
        profiles={mockProfiles}
        onUploadSuccess={vi.fn()}
      />
    )

    const file = new File(['bad_content'], 'invalid.csv', { type: 'text/csv' })
    fireEvent.change(screen.getByTestId('csv-file-input'), { target: { files: [file] } })
    fireEvent.click(screen.getByTestId('upload-submit-btn'))

    await waitFor(() => {
      expect(screen.getByRole('alert')).toBeInTheDocument()
      expect(screen.getByText(/missing required battery telemetry columns/i)).toBeInTheDocument()
    })
  })
})
