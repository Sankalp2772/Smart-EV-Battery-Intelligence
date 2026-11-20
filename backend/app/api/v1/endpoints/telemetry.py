from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.db.session import get_db
from backend.app.schemas.telemetry import (
    TelemetryCreate,
    TelemetryResponse,
    TelemetryBatchCreate,
    TelemetryBatchResponse,
    PaginatedTelemetryResponse,
)
from backend.app.services.csv_ingest_service import CsvIngestService
from backend.app.services.telemetry_service import (
    TelemetryService,
    DuplicateRecordError,
)

router = APIRouter()


@router.post(
    "/upload-csv",
    status_code=status.HTTP_200_OK,
    summary="Upload and ingest telemetry records from a CSV file",
    description=(
        "Parses a CSV file containing EV battery telemetry, maps column aliases, validates records, "
        "and persists them in batches. Allows an optional vehicle_id override."
    ),
)
async def upload_csv_telemetry(
    file: UploadFile = File(..., description="CSV file containing EV telemetry data"),
    vehicle_id: Optional[str] = Form(None, description="Optional vehicle_id override"),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Upload and ingest EV battery telemetry from a CSV log file."""
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file must have a valid filename.",
        )

    lower_name = file.filename.lower()
    if not (lower_name.endswith(".csv") or lower_name.endswith(".txt")):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format '{file.filename}'. Please upload a CSV file (.csv).",
        )

    try:
        content_bytes = await file.read()
        if not content_bytes or len(content_bytes.strip()) == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded CSV file is empty.",
            )

        # Decode with utf-8-sig to automatically handle any BOM
        try:
            content_str = content_bytes.decode("utf-8-sig")
        except UnicodeDecodeError:
            # Fall back to latin-1 if non-UTF-8 characters exist
            content_str = content_bytes.decode("latin-1")

        summary = CsvIngestService.ingest_csv_content(
            db=db,
            content=content_str,
            filename=file.filename,
            vehicle_id_override=vehicle_id,
            data_source="uploaded_file",
        )
        return summary.to_dict()

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An unexpected error occurred while processing the CSV file: {str(exc)}",
        )



@router.post(
    "",
    response_model=TelemetryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Ingest a single telemetry record",
    description="Validates incoming EV battery telemetry, computes instantaneous power (kW), and stores the record.",
)
def ingest_telemetry(
    record: TelemetryCreate,
    db: Session = Depends(get_db),
) -> TelemetryResponse:
    """Ingest, validate, calculate power, and persist a single telemetry reading."""
    try:
        saved_record = TelemetryService.ingest_single(db=db, record_in=record)
        return saved_record
    except DuplicateRecordError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )


@router.post(
    "/batch",
    response_model=TelemetryBatchResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Ingest a batch of telemetry records",
    description=f"Ingests a batch of up to {settings.MAX_BATCH_SIZE} telemetry records with explicit duplicate reporting.",
)
def ingest_telemetry_batch(
    batch: TelemetryBatchCreate,
    db: Session = Depends(get_db),
) -> TelemetryBatchResponse:
    """Ingest a list of telemetry records, reporting inserted counts and any duplicate conflicts."""
    if len(batch.records) > settings.MAX_BATCH_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Batch size exceeds maximum permitted limit of {settings.MAX_BATCH_SIZE} records.",
        )
    return TelemetryService.ingest_batch(db=db, batch_in=batch)


@router.get(
    "/latest",
    response_model=TelemetryResponse,
    summary="Retrieve latest telemetry reading",
    description="Fetches the most recent telemetry record, optionally filtered by vehicle ID.",
)
def get_latest_telemetry(
    vehicle_id: Optional[str] = Query(None, description="Filter by vehicle identifier"),
    db: Session = Depends(get_db),
) -> TelemetryResponse:
    """Fetch the latest recorded telemetry."""
    record = TelemetryService.get_latest(db=db, vehicle_id=vehicle_id)
    if not record:
        detail_msg = f"No telemetry records found for vehicle '{vehicle_id}'" if vehicle_id else "No telemetry records found in system."
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=detail_msg,
        )
    return record


def parse_query_datetime(val: Optional[str], param_name: str) -> Optional[datetime]:
    """Parse an ISO 8601 datetime string from query parameters safely."""
    if not val:
        return None
    try:
        # Restore '+' in timezone offset if unquoted to a space by HTTP form decoding
        cleaned = val.strip().replace(" ", "+")
        dt = datetime.fromisoformat(cleaned)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid ISO 8601 datetime for parameter '{param_name}': '{val}'. Error: {exc}",
        )


@router.get(
    "",
    response_model=PaginatedTelemetryResponse,
    summary="Retrieve historical telemetry with pagination and filters",
    description="Query historical telemetry by vehicle ID, time ranges, and data source with page-based pagination.",
)
def get_historical_telemetry(
    vehicle_id: Optional[str] = Query(None, description="Filter by vehicle identifier"),
    start_time: Optional[str] = Query(None, description="Start timestamp filter (ISO 8601 UTC)"),
    end_time: Optional[str] = Query(None, description="End timestamp filter (ISO 8601 UTC)"),
    data_source: Optional[str] = Query(None, description="Filter by telemetry source label"),
    page: int = Query(1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(50, ge=1, le=500, description="Number of records per page (max 500)"),
    db: Session = Depends(get_db),
) -> PaginatedTelemetryResponse:
    """Query telemetry history with optional temporal and vehicle filtering."""
    parsed_start = parse_query_datetime(start_time, "start_time")
    parsed_end = parse_query_datetime(end_time, "end_time")

    if parsed_start and parsed_end and parsed_start > parsed_end:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Query parameter 'start_time' must be earlier than or equal to 'end_time'.",
        )

    records, total, total_pages = TelemetryService.get_historical(
        db=db,
        vehicle_id=vehicle_id,
        start_time=parsed_start,
        end_time=parsed_end,
        data_source=data_source,
        page=page,
        page_size=page_size,
    )

    return PaginatedTelemetryResponse(
        items=records,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )
