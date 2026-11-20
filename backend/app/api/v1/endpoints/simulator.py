"""API endpoints for controlling the EV Battery Telemetry Simulator."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.schemas.simulator import SimulatorBurstRequest, SimulatorBurstResponse
from backend.app.services.simulator_service import SimulatorService

router = APIRouter()


@router.post(
    "/generate",
    response_model=SimulatorBurstResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate and ingest simulated telemetry",
    description=(
        "Generates a finite series of physically-consistent synthetic EV battery telemetry readings "
        "and processes them through the standard TelemetryCreate and batch persistence pipeline."
    ),
)
@router.post(
    "/burst",
    response_model=SimulatorBurstResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate and ingest a controlled telemetry burst",
    description=(
        "Generates a finite series of physically-consistent synthetic EV battery telemetry readings "
        "and processes them through the standard TelemetryCreate and batch persistence pipeline."
    ),
)
def trigger_simulator_burst(
    request: SimulatorBurstRequest,
    db: Session = Depends(get_db),
) -> SimulatorBurstResponse:
    """Generate and ingest a burst of simulated telemetry records."""
    summary = SimulatorService.trigger_burst(db=db, request=request)
    return summary
