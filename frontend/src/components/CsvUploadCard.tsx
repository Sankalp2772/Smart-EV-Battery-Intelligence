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

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      setSelectedFile(e.target.files[0])
      setUploadError(null)
      setUploadResult(null)
    }
  }

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault()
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
      const msg = err instanceof ApiError ? err.detail : 'Failed to upload CSV telemetry file.'
      setUploadError(msg)
    } finally {
      setIsUploading(false)
    }
  }

  const handleDismissResult = () => {
    setUploadResult(null)
  }

  return (
    <div className="card" style={{ marginBottom: '1.25rem', padding: '1rem 1.25rem' }}>
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          marginBottom: '0.75rem',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <Upload size={18} color="#38bdf8" />
          <span style={{ fontWeight: 600, fontSize: '0.95rem' }}>
            Data Source: Ingest Battery Telemetry CSV
          </span>
        </div>
        <span
          style={{
            fontSize: '0.75rem',
            color: 'var(--text-secondary)',
            backgroundColor: 'rgba(255, 255, 255, 0.05)',
            padding: '2px 8px',
            borderRadius: '4px',
          }}
        >
          Supports .csv & .txt (Auto Column Mapping)
        </span>
      </div>

      <form onSubmit={handleUpload}>
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr)) auto',
            gap: '0.75rem',
            alignItems: 'flex-end',
          }}
        >
          {/* File Picker */}
          <div>
            <label
              htmlFor="csv-file-input"
              style={{
                display: 'block',
                fontSize: '0.75rem',
                color: 'var(--text-secondary)',
                marginBottom: '0.25rem',
              }}
            >
              Select Telemetry File
            </label>
            <div style={{ position: 'relative' }}>
              <input
                ref={fileInputRef}
                id="csv-file-input"
                type="file"
                accept=".csv,.txt"
                onChange={handleFileChange}
                disabled={isUploading}
                data-testid="csv-file-input"
                style={{
                  width: '100%',
                  padding: '0.4rem 0.6rem',
                  fontSize: '0.8rem',
                  backgroundColor: 'var(--bg-secondary)',
                  border: '1px solid var(--border-color)',
                  borderRadius: '6px',
                  color: 'var(--text-primary)',
                  boxSizing: 'border-box',
                }}
              />
            </div>
          </div>

          {/* Target Vehicle Assignment */}
          <div>
            <div
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                marginBottom: '0.25rem',
              }}
            >
              <label
                htmlFor="target-vehicle-select"
                style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}
              >
                Target Vehicle ID (Optional)
              </label>
              <button
                type="button"
                onClick={() => setUseCustomVehicleId(!useCustomVehicleId)}
                style={{
                  background: 'none',
                  border: 'none',
                  color: '#38bdf8',
                  fontSize: '0.7rem',
                  cursor: 'pointer',
                  padding: 0,
                }}
              >
                {useCustomVehicleId ? 'Choose existing' : '+ Custom ID'}
              </button>
            </div>

            {useCustomVehicleId ? (
              <input
                type="text"
                placeholder="e.g. EV-FLEET-LOG-01"
                value={customVehicleId}
                onChange={(e) => setCustomVehicleId(e.target.value)}
                disabled={isUploading}
                data-testid="custom-vehicle-input"
                style={{
                  width: '100%',
                  padding: '0.42rem 0.6rem',
                  fontSize: '0.8rem',
                  backgroundColor: 'var(--bg-secondary)',
                  border: '1px solid var(--border-color)',
                  borderRadius: '6px',
                  color: 'var(--text-primary)',
                  boxSizing: 'border-box',
                }}
              />
            ) : (
              <select
                id="target-vehicle-select"
                className="select-input"
                value={targetVehicleId}
                onChange={(e) => setTargetVehicleId(e.target.value)}
                disabled={isUploading}
                style={{ width: '100%', height: '34px', fontSize: '0.8rem' }}
                data-testid="target-vehicle-select"
              >
                <option value="">Auto-detect / from file name</option>
                {profiles.map((p) => (
                  <option key={p.vehicle_id} value={p.vehicle_id}>
                    {p.display_name} ({p.vehicle_id})
                  </option>
                ))}
              </select>
            )}
          </div>

          {/* Upload Action Button */}
          <div>
            <button
              type="submit"
              className="btn btn-primary"
              disabled={!selectedFile || isUploading}
              data-testid="upload-submit-btn"
              style={{
                height: '34px',
                padding: '0 1.25rem',
                fontSize: '0.8rem',
                display: 'flex',
                alignItems: 'center',
                gap: '0.4rem',
                width: '100%',
                justifyContent: 'center',
              }}
            >
              {isUploading ? (
                <>
                  <Loader2 size={14} className="animate-spin" />
                  <span>Ingesting...</span>
                </>
              ) : (
                <>
                  <Upload size={14} />
                  <span>Upload & Ingest</span>
                </>
              )}
            </button>
          </div>
        </div>

        {selectedFile && (
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.4rem',
              marginTop: '0.5rem',
              fontSize: '0.75rem',
              color: 'var(--text-secondary)',
            }}
          >
            <FileText size={12} color="#38bdf8" />
            <span>Ready: {selectedFile.name} ({(selectedFile.size / 1024).toFixed(1)} KB)</span>
          </div>
        )}
      </form>

      {/* Upload Error Banner */}
      {uploadError && (
        <div
          role="alert"
          style={{
            marginTop: '0.75rem',
            padding: '0.5rem 0.75rem',
            borderRadius: '6px',
            backgroundColor: 'rgba(244, 63, 94, 0.1)',
            border: '1px solid var(--accent-rose)',
            color: 'var(--accent-rose)',
            fontSize: '0.8rem',
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem',
          }}
        >
          <AlertTriangle size={15} />
          <span>{uploadError}</span>
        </div>
      )}

      {/* Upload Result Summary */}
      {uploadResult && (
        <div
          data-testid="upload-result-summary"
          style={{
            marginTop: '0.75rem',
            padding: '0.75rem',
            borderRadius: '6px',
            backgroundColor: 'rgba(56, 189, 248, 0.08)',
            border: '1px solid rgba(56, 189, 248, 0.3)',
            fontSize: '0.8rem',
          }}
        >
          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'flex-start',
              marginBottom: '0.4rem',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
              <CheckCircle2 size={15} color="var(--accent-green)" />
              <strong style={{ color: 'var(--text-primary)' }}>
                Ingestion Completed for {uploadResult.filename}
              </strong>
            </div>
            <button
              type="button"
              onClick={handleDismissResult}
              aria-label="Dismiss summary"
              style={{
                background: 'none',
                border: 'none',
                color: 'var(--text-secondary)',
                cursor: 'pointer',
                padding: '0 2px',
              }}
            >
              <X size={14} />
            </button>
          </div>

          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(130px, 1fr))',
              gap: '0.5rem',
              marginTop: '0.5rem',
            }}
          >
            <div style={{ background: 'rgba(0,0,0,0.2)', padding: '0.4rem', borderRadius: '4px' }}>
              <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>Target Vehicle</div>
              <div style={{ fontWeight: 600, color: '#38bdf8' }}>{uploadResult.vehicle_id}</div>
            </div>
            <div style={{ background: 'rgba(0,0,0,0.2)', padding: '0.4rem', borderRadius: '4px' }}>
              <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>Total Rows</div>
              <div style={{ fontWeight: 600 }}>{uploadResult.total_rows}</div>
            </div>
            <div style={{ background: 'rgba(0,0,0,0.2)', padding: '0.4rem', borderRadius: '4px' }}>
              <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>Inserted Records</div>
              <div style={{ fontWeight: 600, color: 'var(--accent-green)' }}>
                {uploadResult.inserted_count}
              </div>
            </div>
            <div style={{ background: 'rgba(0,0,0,0.2)', padding: '0.4rem', borderRadius: '4px' }}>
              <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>Duplicates Skipped</div>
              <div style={{ fontWeight: 600, color: 'var(--accent-yellow)' }}>
                {uploadResult.duplicate_count}
              </div>
            </div>
            <div style={{ background: 'rgba(0,0,0,0.2)', padding: '0.4rem', borderRadius: '4px' }}>
              <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>Invalid Rows</div>
              <div
                style={{
                  fontWeight: 600,
                  color: uploadResult.invalid_rows > 0 ? 'var(--accent-rose)' : 'var(--text-secondary)',
                }}
              >
                {uploadResult.invalid_rows}
              </div>
            </div>
          </div>

          {/* Limited row error diagnostics if present */}
          {uploadResult.errors && uploadResult.errors.length > 0 && (
            <div
              style={{
                marginTop: '0.5rem',
                paddingTop: '0.5rem',
                borderTop: '1px solid rgba(255, 255, 255, 0.08)',
              }}
            >
              <div style={{ fontSize: '0.7rem', color: 'var(--accent-yellow)', marginBottom: '0.2rem' }}>
                Sample Ingestion Diagnostics (Showing up to 3):
              </div>
              <ul style={{ margin: 0, paddingLeft: '1.1rem', fontSize: '0.72rem', color: 'var(--text-secondary)' }}>
                {uploadResult.errors.slice(0, 3).map((err, idx) => (
                  <li key={idx}>
                    Row {err.row}: {err.error}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
