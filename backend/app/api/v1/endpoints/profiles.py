"""API endpoints for Vehicle and Battery Profile management."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.schemas.vehicle_profile import (
    VehicleProfileCreate,
    VehicleProfileUpdate,
    VehicleProfileResponse,
    VehicleProfileListResponse,
)
from backend.app.services.profile_service import (
    ProfileService,
    DuplicateProfileError,
    ProfileNotFoundError,
)

router = APIRouter()


@router.post(
    "",
    response_model=VehicleProfileResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create Vehicle Profile",
    description="Registers a new vehicle/battery profile with engineering specifications and operating thresholds.",
)
def create_profile(
    profile_in: VehicleProfileCreate,
    db: Session = Depends(get_db),
) -> VehicleProfileResponse:
    """Create a new vehicle/battery profile."""
    try:
        return ProfileService.create_profile(db=db, profile_in=profile_in)
    except DuplicateProfileError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        )


@router.get(
    "",
    response_model=VehicleProfileListResponse,
    summary="List Vehicle Profiles",
    description="Retrieves all registered vehicle and battery profiles.",
)
def list_profiles(
    skip: int = Query(0, ge=0, description="Offset count for pagination"),
    limit: int = Query(100, ge=1, le=500, description="Maximum number of profiles to return"),
    db: Session = Depends(get_db),
) -> VehicleProfileListResponse:
    """List all vehicle/battery profiles."""
    return ProfileService.list_profiles(db=db, skip=skip, limit=limit)


@router.get(
    "/{vehicle_id}",
    response_model=VehicleProfileResponse,
    summary="Get Vehicle Profile",
    description="Retrieves the vehicle/battery profile for a specific vehicle identifier.",
)
def get_profile(
    vehicle_id: str,
    db: Session = Depends(get_db),
) -> VehicleProfileResponse:
    """Retrieve profile by vehicle identifier."""
    profile = ProfileService.get_by_vehicle_id(db=db, vehicle_id=vehicle_id)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vehicle profile for '{vehicle_id}' not found.",
        )
    return VehicleProfileResponse.model_validate(profile)


@router.put(
    "/{vehicle_id}",
    response_model=VehicleProfileResponse,
    summary="Update Vehicle Profile",
    description="Updates engineering specifications or thresholds for an existing vehicle profile.",
)
def update_profile(
    vehicle_id: str,
    profile_update: VehicleProfileUpdate,
    db: Session = Depends(get_db),
) -> VehicleProfileResponse:
    """Update an existing vehicle profile."""
    try:
        return ProfileService.update_profile(
            db=db,
            vehicle_id=vehicle_id,
            profile_update=profile_update,
        )
    except ProfileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        )
