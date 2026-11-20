"""Health check endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.schemas.health import HealthResponse
from backend.app.services.health_service import check_health

router = APIRouter()


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Service & Database Health Status",
    description="Confirms that the FastAPI service is active and independently reports database connectivity.",
)
def get_system_health(db: Session = Depends(get_db)) -> HealthResponse:
    """Return application operational status and database probe result."""
    return check_health(db)
