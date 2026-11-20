"""Simulator service layer connecting TelemetryGenerator to TelemetryService."""

from datetime import datetime, timezone, timedelta
from typing import List
from sqlalchemy.orm import Session

from backend.app.core.logging import logger
from backend.app.schemas.simulator import SimulatorBurstRequest, SimulatorBurstResponse
from backend.app.schemas.telemetry import TelemetryCreate, TelemetryBatchCreate
from backend.app.schemas.vehicle_profile import VehicleProfileCreate
from backend.app.services.profile_service import ProfileService
from backend.app.services.telemetry_service import TelemetryService
from simulator.config import SimulationProfile
from simulator.generator import TelemetryGenerator
from simulator.runner import generate_scenario_records


class SimulatorService:
    """Manages on-demand generation and pipeline ingestion of synthetic EV battery telemetry."""

    @classmethod
    def trigger_burst(
        cls,
        db: Session,
        request: SimulatorBurstRequest,
    ) -> SimulatorBurstResponse:
        """
        Generate finite synthetic telemetry records, validate through TelemetryCreate,
        and ingest via TelemetryService.ingest_batch.
        """
        vehicle_id = request.vehicle_id.strip()

        # Check vehicle profile; if non-existent, register minimal identity profile without inventing specs
        existing_profile = ProfileService.get_by_vehicle_id(db, vehicle_id)
        sim_profile = None

        if not existing_profile:
            try:
                ProfileService.create_profile(
                    db,
                    VehicleProfileCreate(
                        vehicle_id=vehicle_id,
                        display_name=f"Simulated Vehicle ({vehicle_id})",
                        data_source_type="simulator",
                    ),
                )
                logger.info(f"Registered minimal identity profile for simulated vehicle '{vehicle_id}'.")
            except Exception as exc:
                logger.debug(f"Profile creation notice for '{vehicle_id}': {exc}")
        else:
            # If the profile defines specific voltage ranges (e.g., 48V or 800V), customize generator
            if existing_profile.nominal_voltage_v and existing_profile.minimum_voltage_v and existing_profile.maximum_voltage_v:
                sim_profile = SimulationProfile(
                    nominal_voltage=existing_profile.nominal_voltage_v,
                    min_voltage=existing_profile.minimum_voltage_v,
                    max_voltage=existing_profile.maximum_voltage_v,
                )

        # Instantiate generator reusing existing simulator module
        generator = TelemetryGenerator(vehicle_id=vehicle_id, profile=sim_profile)

        # Generate scenario records anchored to current time
        effective_count = request.effective_count
        raw_records = generate_scenario_records(
            generator=generator,
            count=effective_count,
            interval_seconds=request.interval_seconds,
            mode=request.mode,
        )

        valid_records: List[TelemetryCreate] = []
        invalid_errors: List[dict] = []

        # Validate through strict TelemetryCreate schema
        for idx, rec in enumerate(raw_records):
            try:
                record_obj = TelemetryCreate(
                    vehicle_id=vehicle_id,
                    timestamp=rec["timestamp"],
                    voltage=float(rec["voltage"]),
                    current=float(rec["current"]),
                    battery_temperature=float(rec["battery_temperature"]),
                    soc=float(rec["soc"]),
                    speed=float(rec["speed"]),
                    odometer=float(rec.get("odometer")) if rec.get("odometer") is not None else None,
                    ambient_temperature=float(rec.get("ambient_temperature")) if rec.get("ambient_temperature") is not None else None,
                    data_source="simulator",
                )
                valid_records.append(record_obj)
            except Exception as exc:
                invalid_errors.append({
                    "record_index": idx,
                    "error": str(exc),
                })

        # Persist through existing unified batch ingestion service
        inserted_count = 0
        duplicate_count = 0

        if valid_records:
            batch_in = TelemetryBatchCreate(records=valid_records)
            batch_res = TelemetryService.ingest_batch(db, batch_in)
            inserted_count = batch_res.inserted_count
            duplicate_count = batch_res.failed_count
            for err in batch_res.errors:
                invalid_errors.append(err)

        latest_ts = raw_records[-1]["timestamp"] if raw_records else None

        return SimulatorBurstResponse(
            vehicle_id=vehicle_id,
            mode=request.mode,
            generated_count=len(raw_records),
            total_generated=len(raw_records),
            inserted_count=inserted_count,
            duplicate_count=duplicate_count,
            latest_timestamp=latest_ts,
            invalid_count=len(invalid_errors) - duplicate_count,
            errors=invalid_errors[:10],
        )
