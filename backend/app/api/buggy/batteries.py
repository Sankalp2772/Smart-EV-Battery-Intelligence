"""Battery Configuration & Profile CRUD endpoints (/api/batteries)."""

from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.security import get_current_user
from backend.app.db.session import get_db
from backend.app.models.buggy import BatteryProfile, User
from backend.app.schemas.buggy import (
    BatteryProfileCreate,
    BatteryProfileOut,
    BatteryProfileUpdate,
)

router = APIRouter()


@router.post("", response_model=BatteryProfileOut, status_code=status.HTTP_201_CREATED)
def create_battery_profile(
    payload: BatteryProfileCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> BatteryProfileOut:
    """Create a user-owned battery specification profile."""
    profile = BatteryProfile(
        user_id=current_user.id,
        name=payload.name.strip(),
        chemistry=payload.chemistry.strip(),
        cell_manufacturer=payload.cell_manufacturer,
        cell_model=payload.cell_model,
        series_count=payload.series_count,
        parallel_count=payload.parallel_count,
        nominal_cell_voltage=payload.nominal_cell_voltage,
        max_cell_voltage=payload.max_cell_voltage,
        min_cell_voltage=payload.min_cell_voltage,
        nominal_voltage=payload.nominal_voltage,
        max_pack_voltage=payload.max_pack_voltage,
        nominal_capacity=payload.nominal_capacity,
        total_energy_kwh=payload.total_energy_kwh,
        electrical_limits=payload.electrical_limits.model_dump(),
        thermal_limits=payload.thermal_limits.model_dump(),
        cooling_configuration=payload.cooling_configuration.model_dump(),
        bms_configuration=payload.bms_configuration.model_dump(),
        thermal_model_params=payload.thermal_model_params.model_dump(),
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return BatteryProfileOut.model_validate(profile)


@router.get("", response_model=List[BatteryProfileOut])
def list_battery_profiles(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[BatteryProfileOut]:
    """List all battery profiles owned by the authenticated user."""
    rows = db.scalars(
        select(BatteryProfile)
        .where(BatteryProfile.user_id == current_user.id)
        .order_by(BatteryProfile.created_at.desc())
    ).all()
    return [BatteryProfileOut.model_validate(r) for r in rows]


def _get_user_battery_or_404(db: Session, battery_id: str, user_id: str) -> BatteryProfile:
    row = db.scalar(
        select(BatteryProfile).where(
            BatteryProfile.id == battery_id,
            BatteryProfile.user_id == user_id,
        )
    )
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Battery profile not found.",
        )
    return row


@router.get("/{battery_id}", response_model=BatteryProfileOut)
def get_battery_profile(
    battery_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> BatteryProfileOut:
    """Get a single user battery profile."""
    row = _get_user_battery_or_404(db, battery_id, current_user.id)
    return BatteryProfileOut.model_validate(row)


@router.put("/{battery_id}", response_model=BatteryProfileOut)
def update_battery_profile(
    battery_id: str,
    payload: BatteryProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> BatteryProfileOut:
    """Update a user battery profile."""
    row = _get_user_battery_or_404(db, battery_id, current_user.id)
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if hasattr(value, "model_dump"):
            value = value.model_dump()
        setattr(row, field, value)

    if row.min_cell_voltage >= row.nominal_cell_voltage or row.nominal_cell_voltage >= row.max_cell_voltage:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Cell voltage must satisfy: min_cell_voltage < nominal_cell_voltage < max_cell_voltage",
        )
    if row.nominal_voltage >= row.max_pack_voltage:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="nominal_voltage must be strictly less than max_pack_voltage",
        )

    db.commit()
    db.refresh(row)
    return BatteryProfileOut.model_validate(row)


@router.delete("/{battery_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_battery_profile(
    battery_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    """Delete a user battery profile."""
    row = _get_user_battery_or_404(db, battery_id, current_user.id)
    db.delete(row)
    db.commit()
