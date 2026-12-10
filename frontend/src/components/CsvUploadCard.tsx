import React, { useState, useRef } from 'react'
import { Upload, FileText, CheckCircle2, AlertTriangle, X, Loader2 } from 'lucide-react'
import { api, ApiError } from '../services/api'
import { CsvUploadResponse, VehicleProfile } from '../types/telemetry'

interface CsvUploadCardProps {
  currentVehicleId: string
  profiles: VehicleProfile[]
  onUploadSuccess: (response: CsvUploadResponse) => void
}

export const CsvUploadCard: React.FC<CsvUploadCardProps> = ({
  currentVehicleId,
  profiles,
  onUploadSuccess,
}) => {
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [targetVehicleId, setTargetVehicleId] = useState<string>(currentVehicleId || '')
  const [useCustomVehicleId, setUseCustomVehicleId] = useState<boolean>(false)
  const [customVehicleId, setCustomVehicleId] = useState<string>('')
  const [isUploading, setIsUploading] = useState<boolean>(false)
  const [uploadError, setUploadError] = useState<string | null>(null)
  const [uploadResult, setUploadResult] = useState<CsvUploadResponse | null>(null)

  const fileInputRef = useRef<HTMLInputElement>(null)

  React.useEffect(() => {
    if (currentVehicleId) {
      setTargetVehicleId(currentVehicleId)
    }
  }, [currentVehicleId])

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      setSelectedFile(e.target.files[0])
      setUploadError(null)
      setUploadResult(null)
    }
  }

  const handleUpload = async (e?: React.FormEvent) => {
    if (e) e.preventDefault()
    if (!selectedFile) {
      setUploadError('Please select a CSV or supported text file to upload.')
      return
    }

    const effectiveVehicleId = useCustomVehicleId
      ? customVehicleId.trim()
      : targetVehicleId.trim()

    setIsUploading(true)
    setUploadError(null)
    setUploadResult(null)

    try {
      const response = await api.uploadCsv(
        selectedFile,
        effectiveVehicleId ? effectiveVehicleId : undefined
      )
      setUploadResult(response)
      setSelectedFile(null)
      if (fileInputRef.current) {
        fileInputRef.current.value = ''
      }
      onUploadSuccess(response)
    } catch (err: unknown) {
      const msg = err instanceof ApiError ? err.detail : 'Failed to ingest uploaded CSV file.'
      setUploadError(msg)
    } finally {
      setIsUploading(false)
    }
  }

  const handleRemoveFile = () => {
    setSelectedFile(null)
    if (fileInputRef.current) {
      fileInputRef.current.value = ''
    }
  }

  return (
    <div
      className="card"
      style={{
        padding: '1.5rem',
        borderLeft: '4px solid #34D399',
      }}
      aria-label="CSV Telemetry Upload Panel"
    >
      <div className="card-header" style={{ marginBottom: '1rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <div style={{ padding: '7px', borderRadius: '10px', backgroundColor: 'var(--surface-deep)', border: '1px solid var(--line)' }}>
            <Upload size={18} color="#34D399" />
          </div>
          <div>
            <span style={{ fontWeight: 800, fontSize: '1rem', color: 'var(--ink)' }}>
              Data Source: Ingest Battery Telemetry CSV
            </span>
            <p style={{ fontSize: '0.875rem', color: 'var(--muted)', fontWeight: 400, textTransform: 'none', letterSpacing: 0, marginTop: '3px' }}>
              Upload real-world drive cycle logs or BMS exports with automatic column mapping &amp; schema validation
            </p>
          </div>
        </div>
      </div>

      <form onSubmit={handleUpload}>
        <div
          style={{
            display: 'flex',
            flexWrap: 'wrap',
            gap: '1rem',
            alignItems: 'flex-end',
          }}
        >
          {/* File Picker input */}
          <div style={{ flex: '1 1 280px', display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
            <label htmlFor="csv-file-input" style={{ fontSize: '0.875rem', fontWeight: 600, color: 'var(--muted)' }}>
              Telemetry File (.csv, .txt)
            </label>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <input
                ref={fileInputRef}
                id="csv-file-input"
                data-testid="csv-file-input"
                type="file"
                accept=".csv,text/csv,text/plain"
                onChange={handleFileChange}
                disabled={isUploading}
                style={{ display: 'none' }}
              />
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => fileInputRef.current?.click()}
                disabled={isUploading}
                style={{ width: '100%', justifyContent: 'flex-start', textTransform: 'none', fontWeight: 600 }}
              >
                <FileText size={16} color="#38BDF8" />
                <span
                  style={{
                    overflow: 'hidden',
                    textOverflow: 'ellipsis',
                    whiteSpace: 'nowrap',
                    maxWidth: '240px',
                    color: selectedFile ? 'var(--ink)' : 'var(--muted)',
                  }}
                >
                  {selectedFile ? `Ready: ${selectedFile.name}` : 'Choose CSV file...'}
                </span>
              </button>

              {selectedFile && (
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={handleRemoveFile}
                  title="Remove selected file"
                  style={{ padding: '0.65rem' }}
                >
                  <X size={16} />
                </button>
              )}
            </div>
          </div>

          {/* Vehicle Assignment Option */}
          <div style={{ flex: '1 1 240px', display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <label htmlFor="csv-vehicle-target" style={{ fontSize: '0.875rem', fontWeight: 600, color: 'var(--muted)' }}>
                Target Vehicle Assignment
              </label>
              <button
                type="button"
                style={{
                  fontSize: '0.875rem',
                  color: '#38BDF8',
                  background: 'none',
                  border: 'none',
                  cursor: 'pointer',
                  fontWeight: 700,
                }}
                onClick={() => setUseCustomVehicleId(!useCustomVehicleId)}
              >
                {useCustomVehicleId ? 'Select Profile' : '+ Custom ID'}
              </button>
            </div>

            {useCustomVehicleId ? (
              <input
                id="csv-vehicle-custom"
                data-testid="custom-vehicle-input"
                type="text"
                className="select-input"
                placeholder="Enter vehicle ID (e.g. EV-FLEET-99)"
                value={customVehicleId}
                onChange={(e) => setCustomVehicleId(e.target.value)}
                disabled={isUploading}
                style={{ width: '100%' }}
              />
            ) : (
              <select
                id="csv-vehicle-target"
                className="select-input"
                value={targetVehicleId}
                onChange={(e) => setTargetVehicleId(e.target.value)}
                disabled={isUploading}
                style={{ width: '100%' }}
              >
                <option value="">Use ID defined in CSV file</option>
                {profiles.map((p) => (
                  <option key={p.vehicle_id} value={p.vehicle_id}>
                    {p.display_name} ({p.vehicle_id})
                  </option>
                ))}
              </select>
            )}
          </div>

          {/* Upload Button */}
          <div style={{ flex: '0 0 auto' }}>
            <button
              type="submit"
              data-testid="upload-submit-btn"
              className="btn btn-primary"
              disabled={!selectedFile || isUploading}
              style={{ minWidth: '170px' }}
            >
              {isUploading ? (
                <>
                  <Loader2 size={16} className="spin-icon" />
                  <span>Ingesting...</span>
                </>
              ) : (
                <>
                  <Upload size={16} />
                  <span>Ingest Dataset</span>
                </>
              )}
            </button>
          </div>
        </div>
      </form>

      {/* Upload Success Banner */}
      {uploadResult && (
        <div
          data-testid="upload-result-summary"
          className="alert-banner alert-success"
          style={{ marginTop: '1rem' }}
          role="status"
        >
          <CheckCircle2 size={18} color="#34D399" />
          <div style={{ fontSize: '0.9375rem' }}>
            <strong>Ingestion Completed for {uploadResult.filename}</strong>: Inserted{' '}
            <span>{uploadResult.inserted_count}</span> records (Invalid: <span>{uploadResult.invalid_rows}</span>). Target Vehicle:{' '}
            <strong>{uploadResult.vehicle_id}</strong>.
          </div>
        </div>
      )}

      {/* Upload Error Banner */}
      {uploadError && (
        <div
          className="alert-banner alert-danger"
          style={{ marginTop: '1rem' }}
          role="alert"
        >
          <AlertTriangle size={18} color="#FB7185" />
          <div style={{ fontSize: '0.9375rem' }}>{uploadError}</div>
        </div>
      )}
    </div>
  )
}
