"""Service layer for EV battery telemetry ingestion and querying."""

import math
from datetime import datetime
from typing import List, Optional, Tuple
from sqlalchemy import select, func, desc
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.core.logging import logger
from backend.app.models.telemetry import TelemetryRecord
from backend.app.schemas.telemetry import (
    TelemetryCreate,
    TelemetryBatchCreate,
    TelemetryBatchResponse,
    calculate_instantaneous_power_kw,
)


class DuplicateRecordError(Exception):
    """Raised when attempting to insert a duplicate telemetry reading."""
    pass


class TelemetryService:
    """Business operations for EV battery telemetry."""

    @staticmethod
    def ingest_single(db: Session, record_in: TelemetryCreate) -> TelemetryRecord:
        """
        Ingest and persist a single validated telemetry record.

        Computes instantaneous electrical power (kW) and enforces unique constraints.
        """
        power_kw = calculate_instantaneous_power_kw(record_in.voltage, record_in.current)

        db_record = TelemetryRecord(
            vehicle_id=record_in.vehicle_id,
            timestamp=record_in.timestamp,
            voltage=record_in.voltage,
            current=record_in.current,
            instantaneous_power_kw=power_kw,
            battery_temperature=record_in.battery_temperature,
            soc=record_in.soc,
            speed=record_in.speed,
            odometer=record_in.odometer,
            ambient_temperature=record_in.ambient_temperature,
            data_source=record_in.data_source or "simulator",
        )

        try:
            db.add(db_record)
            db.commit()
            db.refresh(db_record)
            return db_record
        except IntegrityError as exc:
            db.rollback()
            logger.warning(
                f"Duplicate telemetry detected for vehicle {record_in.vehicle_id} at {record_in.timestamp}: {exc}"
            )
            raise DuplicateRecordError(
                f"Telemetry record already exists for vehicle '{record_in.vehicle_id}' at timestamp '{record_in.timestamp}'"
            ) from exc
        except Exception as exc:
            db.rollback()
            logger.error(f"Transaction failure while ingesting single telemetry: {exc}")
            raise

    @staticmethod
    def ingest_batch(db: Session, batch_in: TelemetryBatchCreate) -> TelemetryBatchResponse:
        """
        Ingest a batch of telemetry records with per-record savepoints.

        Enables partial success: persists non-duplicate valid records while
        explicitly capturing duplicate conflicts or database failures.
        """
        total = len(batch_in.records)
        inserted = 0
        errors = []

        for idx, item in enumerate(batch_in.records):
            power_kw = calculate_instantaneous_power_kw(item.voltage, item.current)
            db_record = TelemetryRecord(
                vehicle_id=item.vehicle_id,
                timestamp=item.timestamp,
                voltage=item.voltage,
                current=item.current,
                instantaneous_power_kw=power_kw,
                battery_temperature=item.battery_temperature,
                soc=item.soc,
                speed=item.speed,
                odometer=item.odometer,
                ambient_temperature=item.ambient_temperature,
                data_source=item.data_source or "simulator",
            )

            try:
                # Use savepoint so one duplicate does not invalidate whole batch
                with db.begin_nested():
                    db.add(db_record)
                inserted += 1
            except IntegrityError:
                errors.append({
                    "index": idx,
                    "vehicle_id": item.vehicle_id,
                    "timestamp": item.timestamp.isoformat(),
                    "reason": "Duplicate record for vehicle and timestamp",
                })
            except Exception as exc:
                errors.append({
                    "index": idx,
                    "vehicle_id": item.vehicle_id,
                    "timestamp": item.timestamp.isoformat(),
                    "reason": f"Persistence failure: {str(exc)}",
                })

        try:
            db.commit()
        except Exception as exc:
            db.rollback()
            logger.error(f"Failed to commit batch telemetry: {exc}")
            raise

        return TelemetryBatchResponse(
            total_received=total,
            inserted_count=inserted,
            failed_count=len(errors),
            errors=errors,
        )

    @staticmethod
    def get_latest(db: Session, vehicle_id: Optional[str] = None) -> Optional[TelemetryRecord]:
        """Retrieve the most recent telemetry record, optionally filtered by vehicle_id."""
        query = select(TelemetryRecord)
        if vehicle_id:
            query = query.filter(TelemetryRecord.vehicle_id == vehicle_id.strip())
        query = query.order_by(desc(TelemetryRecord.timestamp)).limit(1)

        result = db.execute(query).scalar_one_or_none()
        return result

    @staticmethod
    def get_historical(
        db: Session,
        vehicle_id: Optional[str] = None,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        data_source: Optional[str] = None,
        page: int = 1,
        page_size: int = 50,
    ) -> Tuple[List[TelemetryRecord], int, int]:
        """
        Query historical telemetry with pagination and optional time/vehicle filters.

        Returns: (items, total_count, total_pages)
        """
        base_query = select(TelemetryRecord)
        count_query = select(func.count()).select_from(TelemetryRecord)

        filters = []
        if vehicle_id and vehicle_id.strip():
            filters.append(TelemetryRecord.vehicle_id == vehicle_id.strip())
        if start_time:
            filters.append(TelemetryRecord.timestamp >= start_time)
        if end_time:
            filters.append(TelemetryRecord.timestamp <= end_time)
        if data_source and data_source.strip():
            filters.append(TelemetryRecord.data_source == data_source.strip())

        if filters:
            base_query = base_query.filter(*filters)
            count_query = count_query.filter(*filters)

        total = db.execute(count_query).scalar_one()

        total_pages = math.ceil(total / page_size) if total > 0 else 0
        offset = (page - 1) * page_size

        records = (
            db.execute(
                base_query.order_by(desc(TelemetryRecord.timestamp))
                .offset(offset)
                .limit(page_size)
            )
            .scalars()
            .all()
        )

        return list(records), total, total_pages
