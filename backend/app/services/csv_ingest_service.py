"""Service for parsing and importing EV battery telemetry from CSV files."""

import csv
import io
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from pydantic import ValidationError
from sqlalchemy.orm import Session

from backend.app.core.logging import logger
from backend.app.models.vehicle_profile import VehicleProfile
from backend.app.schemas.telemetry import (
    TelemetryCreate,
    TelemetryBatchCreate,
    calculate_instantaneous_power_kw,
)
from backend.app.schemas.vehicle_profile import VehicleProfileCreate
from backend.app.services.profile_service import ProfileService
from backend.app.services.telemetry_service import TelemetryService


# Normalized field mapping for CSV headers
COLUMN_ALIASES: Dict[str, List[str]] = {
    "timestamp": [
        "timestamp",
        "timestamp (utc)",
        "timestamp_utc",
        "datetime",
        "datetime (utc)",
        "time",
        "date_time",
        "ts",
        "iso_timestamp",
    ],
    "voltage": [
        "voltage",
        "voltage (v)",
        "voltage_v",
        "pack_voltage",
        "battery_voltage",
        "v_pack",
        "volts",
        "v",
    ],
    "current": [
        "current",
        "current (a)",
        "current_a",
        "pack_current",
        "battery_current",
        "i_pack",
        "amps",
        "a",
    ],
    "battery_temperature": [
        "battery_temperature",
        "temperature",
        "temperature (c)",
        "temperature_c",
        "temp",
        "temp (c)",
        "temp_c",
        "pack_temperature",
        "cell_temperature",
        "batt_temp",
    ],
    "soc": [
        "soc",
        "soc (%)",
        "state_of_charge",
        "state_of_charge (%)",
        "soc_pct",
        "soc_percentage",
        "battery_soc",
    ],
    "speed": [
        "speed",
        "speed (km/h)",
        "speed_kmh",
        "speed (kph)",
        "speed_kph",
        "ground_speed",
        "vehicle_speed",
        "velocity",
    ],
    "odometer": [
        "odometer",
        "odometer (km)",
        "odometer_km",
        "distance",
        "distance (km)",
        "odo",
    ],
    "ambient_temperature": [
        "ambient_temperature",
        "ambient_temperature (c)",
        "ambient_temp",
        "ambient_temp (c)",
        "ambient_temp_c",
        "outside_temp",
        "env_temp",
    ],
    "vehicle_id": [
        "vehicle_id",
        "vehicle",
        "vehicle_name",
        "pack_id",
        "battery_id",
        "device_id",
    ],
}


def _clean_header(header: str) -> str:
    """Normalize a header string: strip BOM, lowercase, strip whitespace."""
    if not header:
        return ""
    # Strip potential UTF-8 BOM
    clean = header.lstrip("\ufeff").strip().lower()
    # Normalize multiple whitespace to single space
    clean = re.sub(r"\s+", " ", clean)
    return clean


def build_column_mapping(headers: List[str]) -> Dict[str, str]:
    """
    Map raw CSV headers to standard Telemetry schema field names.
    Returns: Dict[standard_field_name, raw_header_name]
    """
    cleaned_to_raw = {_clean_header(h): h for h in headers if h}
    mapping: Dict[str, str] = {}

    for field, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            if alias in cleaned_to_raw:
                mapping[field] = cleaned_to_raw[alias]
                break

    return mapping


class CsvIngestSummary:
    """Encapsulates the result of a CSV ingestion operation."""

    def __init__(
        self,
        filename: str,
        total_rows: int,
        inserted_count: int,
        duplicate_count: int,
        invalid_rows: int,
        errors: List[Dict[str, Any]],
        vehicle_id: str,
    ):
        self.filename = filename
        self.total_rows = total_rows
        self.inserted_count = inserted_count
        self.duplicate_count = duplicate_count
        self.invalid_rows = invalid_rows
        self.errors = errors
        self.vehicle_id = vehicle_id

    def to_dict(self) -> Dict[str, Any]:
        return {
            "filename": self.filename,
            "vehicle_id": self.vehicle_id,
            "total_rows": self.total_rows,
            "inserted_count": self.inserted_count,
            "duplicate_count": self.duplicate_count,
            "invalid_rows": self.invalid_rows,
            "errors": self.errors[:25],  # Cap returned error diagnostics to 25 items
        }


class CsvIngestService:
    """Service to handle reading, validating, and persisting CSV telemetry."""

    CHUNK_SIZE = 250

    @classmethod
    def ingest_csv_content(
        cls,
        db: Session,
        content: str,
        filename: str = "upload.csv",
        vehicle_id_override: Optional[str] = None,
        data_source: str = "uploaded_file",
    ) -> CsvIngestSummary:
        """
        Parse CSV text content, validate individual rows via TelemetryCreate,
        and batch insert through TelemetryService.
        """
        # Ensure we have non-empty text content
        if not content or not content.strip():
            raise ValueError("CSV file content is empty.")

        f = io.StringIO(content.strip())
        reader = csv.DictReader(f)

        if not reader.fieldnames:
            raise ValueError("CSV file has no header row.")

        col_map = build_column_mapping(reader.fieldnames)

        # Validate that essential columns exist
        missing_critical: List[str] = []
        for essential in ["timestamp", "voltage", "current", "battery_temperature", "soc"]:
            if essential not in col_map:
                missing_critical.append(essential)

        if missing_critical:
            raise ValueError(
                f"CSV is missing required battery telemetry columns: {', '.join(missing_critical)}. "
                f"Found headers: {reader.fieldnames}"
            )

        # Determine effective vehicle_id
        resolved_vehicle_id = vehicle_id_override.strip() if vehicle_id_override and vehicle_id_override.strip() else None

        valid_records: List[TelemetryCreate] = []
        parsing_errors: List[Dict[str, Any]] = []
        row_count = 0

        for row_idx, row in enumerate(reader, start=2):  # start=2 considering header is line 1
            row_count += 1

            # Determine vehicle_id for this row
            row_vehicle_id = resolved_vehicle_id
            if not row_vehicle_id and "vehicle_id" in col_map:
                raw_vid = row.get(col_map["vehicle_id"])
                if raw_vid and raw_vid.strip():
                    row_vehicle_id = raw_vid.strip()

            if not row_vehicle_id:
                # If still unresolved, default to a clean derivation from filename or fallback
                clean_name = re.sub(r"[^A-Za-z0-9_-]", "-", filename.rsplit(".", 1)[0])
                row_vehicle_id = f"VEH-{clean_name[:24]}".strip("-")

            # Extract raw values using column mapping
            raw_ts = row.get(col_map["timestamp"])
            raw_v = row.get(col_map["voltage"])
            raw_i = row.get(col_map["current"])
            raw_temp = row.get(col_map["battery_temperature"])
            raw_soc = row.get(col_map["soc"])

            # Check critical non-empty
            if any(val is None or str(val).strip() == "" for val in [raw_ts, raw_v, raw_i, raw_temp, raw_soc]):
                parsing_errors.append({
                    "row": row_idx,
                    "error": "Missing required field values (timestamp, voltage, current, temp, or soc is blank).",
                })
                continue

            # Optional speed (defaults to 0.0 if not logged or blank, e.g. bench tests)
            speed_val = 0.0
            if "speed" in col_map:
                raw_speed = row.get(col_map["speed"])
                if raw_speed is not None and str(raw_speed).strip() != "":
                    try:
                        speed_val = float(raw_speed)
                    except ValueError:
                        parsing_errors.append({
                            "row": row_idx,
                            "field": "speed",
                            "error": f"Invalid float value for speed: '{raw_speed}'",
                        })
                        continue

            # Optional odometer
            odo_val: Optional[float] = None
            if "odometer" in col_map:
                raw_odo = row.get(col_map["odometer"])
                if raw_odo is not None and str(raw_odo).strip() != "":
                    try:
                        odo_val = float(raw_odo)
                    except ValueError:
                        parsing_errors.append({
                            "row": row_idx,
                            "field": "odometer",
                            "error": f"Invalid float value for odometer: '{raw_odo}'",
                        })
                        continue

            # Optional ambient temp
            ambient_val: Optional[float] = None
            if "ambient_temperature" in col_map:
                raw_amb = row.get(col_map["ambient_temperature"])
                if raw_amb is not None and str(raw_amb).strip() != "":
                    try:
                        ambient_val = float(raw_amb)
                    except ValueError:
                        parsing_errors.append({
                            "row": row_idx,
                            "field": "ambient_temperature",
                            "error": f"Invalid float value for ambient_temperature: '{raw_amb}'",
                        })
                        continue

            try:
                # Construct Pydantic model for strict boundary and timestamp parsing
                record = TelemetryCreate(
                    vehicle_id=row_vehicle_id,
                    timestamp=raw_ts.strip(),
                    voltage=float(raw_v),
                    current=float(raw_i),
                    battery_temperature=float(raw_temp),
                    soc=float(raw_soc),
                    speed=speed_val,
                    odometer=odo_val,
                    ambient_temperature=ambient_val,
                    data_source=data_source,
                )
                valid_records.append(record)
            except (ValueError, TypeError, ValidationError) as exc:
                err_msg = str(exc)
                if isinstance(exc, ValidationError):
                    err_msg = "; ".join([f"{e['loc'][-1]}: {e['msg']}" for e in exc.errors()])
                parsing_errors.append({
                    "row": row_idx,
                    "error": err_msg,
                })

        # Ensure vehicle profile exists for all vehicles encountered (without inventing pack specs)
        encountered_vehicles = set(r.vehicle_id for r in valid_records)
        for vid in encountered_vehicles:
            existing = ProfileService.get_by_vehicle_id(db, vid)
            if not existing:
                try:
                    ProfileService.create_profile(
                        db,
                        VehicleProfileCreate(
                            vehicle_id=vid,
                            display_name=f"Imported Vehicle {vid}",
                            data_source_type=data_source,
                        ),
                    )
                    logger.info(f"Auto-registered minimal identity profile for uploaded vehicle '{vid}'.")
                except Exception as exc:
                    logger.debug(f"Profile creation notice for '{vid}': {exc}")

        # Ingest valid records in chunks through TelemetryService.ingest_batch
        inserted_total = 0
        duplicate_total = 0

        for chunk_start in range(0, len(valid_records), cls.CHUNK_SIZE):
            chunk = valid_records[chunk_start : chunk_start + cls.CHUNK_SIZE]
            batch_in = TelemetryBatchCreate(records=chunk)
            batch_res = TelemetryService.ingest_batch(db, batch_in)
            inserted_total += batch_res.inserted_count
            duplicate_total += batch_res.failed_count

            # Collect any database errors from batch ingestion
            for err in batch_res.errors:
                parsing_errors.append({
                    "row": "db_batch",
                    "error": f"Duplicate or conflict for vehicle '{err.get('vehicle_id')}' at timestamp '{err.get('timestamp')}': {err.get('reason')}",
                })

        final_vid = resolved_vehicle_id or (list(encountered_vehicles)[0] if encountered_vehicles else "UNKNOWN")

        return CsvIngestSummary(
            filename=filename,
            total_rows=row_count,
            inserted_count=inserted_total,
            duplicate_count=duplicate_total,
            invalid_rows=len(parsing_errors) - duplicate_total,
            errors=parsing_errors,
            vehicle_id=final_vid,
        )
