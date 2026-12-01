"""Service layer for Vehicle and Battery Profile management."""

from typing import List, Optional
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from backend.app.core.logging import logger
from backend.app.models.vehicle_profile import VehicleProfile
from backend.app.schemas.vehicle_profile import (
    VehicleProfileCreate,
    VehicleProfileUpdate,
    VehicleProfileResponse,
    VehicleProfileListResponse,
)


class DuplicateProfileError(Exception):
    """Raised when attempting to create a profile with an existing vehicle_id."""
    pass


class ProfileNotFoundError(Exception):
    """Raised when a requested profile does not exist."""
    pass


class ProfileService:
    """Handles CRUD operations and association for Vehicle and Battery Profiles."""

    @staticmethod
    def get_by_vehicle_id(db: Session, vehicle_id: str) -> Optional[VehicleProfile]:
        """Fetch a vehicle profile by its vehicle_id."""
        stmt = select(VehicleProfile).where(VehicleProfile.vehicle_id == vehicle_id.strip())
        return db.scalars(stmt).first()

    @staticmethod
    def get_by_id(db: Session, profile_id: str) -> Optional[VehicleProfile]:
        """Fetch a vehicle profile by its primary key UUID."""
        stmt = select(VehicleProfile).where(VehicleProfile.id == profile_id)
        return db.scalars(stmt).first()

    @staticmethod
    def list_profiles(db: Session, skip: int = 0, limit: int = 100) -> VehicleProfileListResponse:
        """List all registered vehicle profiles."""
        total_stmt = select(func.count(VehicleProfile.id))
        total = db.scalar(total_stmt) or 0

        stmt = select(VehicleProfile).order_by(VehicleProfile.created_at.asc()).offset(skip).limit(limit)
        items = list(db.scalars(stmt).all())

        return VehicleProfileListResponse(
            total=total,
            items=[VehicleProfileResponse.model_validate(p) for p in items],
        )

    @staticmethod
    def create_profile(db: Session, profile_in: VehicleProfileCreate) -> VehicleProfileResponse:
        """Create and persist a new vehicle profile."""
        existing = ProfileService.get_by_vehicle_id(db, profile_in.vehicle_id)
        if existing:
            raise DuplicateProfileError(
                f"A profile for vehicle_id '{profile_in.vehicle_id}' already exists."
            )

        db_profile = VehicleProfile(
            vehicle_id=profile_in.vehicle_id,
            display_name=profile_in.display_name,
            battery_pack_name=profile_in.battery_pack_name,
            nominal_voltage_v=profile_in.nominal_voltage_v,
            minimum_voltage_v=profile_in.minimum_voltage_v,
            maximum_voltage_v=profile_in.maximum_voltage_v,
            battery_capacity_kwh=profile_in.battery_capacity_kwh,
            usable_capacity_kwh=profile_in.usable_capacity_kwh,
            temperature_warning_c=profile_in.temperature_warning_c,
            temperature_critical_c=profile_in.temperature_critical_c,
            maximum_discharge_current_a=profile_in.maximum_discharge_current_a,
            data_source_type=profile_in.data_source_type,
        )

        db.add(db_profile)
        db.commit()
        db.refresh(db_profile)
        logger.info(f"Created vehicle profile: {db_profile.vehicle_id} ({db_profile.display_name})")
        return VehicleProfileResponse.model_validate(db_profile)

    @staticmethod
    def update_profile(
        db: Session,
        vehicle_id: str,
        profile_update: VehicleProfileUpdate,
    ) -> VehicleProfileResponse:
        """Update an existing vehicle profile."""
        db_profile = ProfileService.get_by_vehicle_id(db, vehicle_id)
        if not db_profile:
            raise ProfileNotFoundError(f"Profile for vehicle_id '{vehicle_id}' not found.")

        update_data = profile_update.model_dump(exclude_unset=True)

        # Merge with existing values to validate full engineering constraints
        merged_min_v = update_data.get("minimum_voltage_v", db_profile.minimum_voltage_v)
        merged_max_v = update_data.get("maximum_voltage_v", db_profile.maximum_voltage_v)
        if merged_min_v is not None and merged_max_v is not None and merged_min_v >= merged_max_v:
            raise ValueError(
                f"Updated minimum_voltage_v ({merged_min_v}V) must be strictly less than "
                f"maximum_voltage_v ({merged_max_v}V)"
            )

        merged_warn_t = update_data.get("temperature_warning_c", db_profile.temperature_warning_c)
        merged_crit_t = update_data.get("temperature_critical_c", db_profile.temperature_critical_c)
        if merged_warn_t is not None and merged_crit_t is not None and merged_warn_t >= merged_crit_t:
            raise ValueError(
                f"Updated temperature_warning_c ({merged_warn_t}°C) must be strictly less than "
                f"temperature_critical_c ({merged_crit_t}°C)"
            )

        merged_usable = update_data.get("usable_capacity_kwh", db_profile.usable_capacity_kwh)
        merged_total = update_data.get("battery_capacity_kwh", db_profile.battery_capacity_kwh)
        if merged_usable is not None and merged_total is not None and merged_usable > merged_total:
            raise ValueError("usable_capacity_kwh cannot exceed battery_capacity_kwh")

        for key, value in update_data.items():
            setattr(db_profile, key, value)

        db.commit()
        db.refresh(db_profile)
        logger.info(f"Updated vehicle profile: {db_profile.vehicle_id}")
        return VehicleProfileResponse.model_validate(db_profile)

    @staticmethod
    def seed_default_profiles_if_empty(db: Session) -> None:
        """
        Idempotently ensure default profiles exist for known simulation and demonstration vehicles.
        Does NOT overwrite custom profiles or delete any data.
        """
        # 1. High-voltage 400V Fleet EV (matching simulator default)
        if not ProfileService.get_by_vehicle_id(db, "SIM-EV-001"):
            db.add(
                VehicleProfile(
                    vehicle_id="SIM-EV-001",
                    display_name="Simulated Fleet EV (400V Pack)",
                    battery_pack_name="100S Lithium-Ion 75Ah",
                    nominal_voltage_v=400.0,
                    minimum_voltage_v=300.0,
                    maximum_voltage_v=420.0,
                    battery_capacity_kwh=30.0,
                    usable_capacity_kwh=28.5,
                    temperature_warning_c=45.0,
                    temperature_critical_c=55.0,
                    maximum_discharge_current_a=250.0,
                    data_source_type="simulator",
                )
            )

        # 2. 48V Light EV / Scooter Pack (14S Li-Ion: min 42.0V, max 58.8V, cutoff 60°C)
        if not ProfileService.get_by_vehicle_id(db, "EV-FIELD-001"):
            db.add(
                VehicleProfile(
                    vehicle_id="EV-FIELD-001",
                    display_name="Light EV Fleet Log (48V Pack)",
                    battery_pack_name="14S Li-Ion 48V Pack",
                    nominal_voltage_v=51.8,
                    minimum_voltage_v=42.0,
                    maximum_voltage_v=58.8,
                    battery_capacity_kwh=5.18,
                    usable_capacity_kwh=4.9,
                    temperature_warning_c=50.0,
                    temperature_critical_c=60.0,
                    maximum_discharge_current_a=180.0,
                    data_source_type="dataset",
                )
            )

        # 3. Fleet Vehicle 1 (Generic baseline EV)
        if not ProfileService.get_by_vehicle_id(db, "EV-BAT-001"):
            db.add(
                VehicleProfile(
                    vehicle_id="EV-BAT-001",
                    display_name="Fleet Vehicle 1 (Standard 400V)",
                    battery_pack_name="Standard 400V Lithium Pack",
                    nominal_voltage_v=400.0,
                    minimum_voltage_v=300.0,
                    maximum_voltage_v=420.0,
                    battery_capacity_kwh=60.0,
                    usable_capacity_kwh=57.0,
                    temperature_warning_c=45.0,
                    temperature_critical_c=55.0,
                    maximum_discharge_current_a=300.0,
                    data_source_type="simulator",
                )
            )

        # 4. Physical / Bench ESP32 Hardware Node
        if not ProfileService.get_by_vehicle_id(db, "ESP32-EV-001"):
            db.add(
                VehicleProfile(
                    vehicle_id="ESP32-EV-001",
                    display_name="ESP32 Hardware Node (48V Pack)",
                    battery_pack_name="14S Li-Ion Hardware / Bench Pack",
                    nominal_voltage_v=51.8,
                    minimum_voltage_v=42.0,
                    maximum_voltage_v=58.8,
                    battery_capacity_kwh=2.5,
                    usable_capacity_kwh=2.3,
                    temperature_warning_c=50.0,
                    temperature_critical_c=60.0,
                    maximum_discharge_current_a=60.0,
                    data_source_type="hardware",
                )
            )

        try:
            db.commit()

        except Exception as exc:
            db.rollback()
            logger.warning(f"Default profile seeding skipped or rolled back: {exc}")
