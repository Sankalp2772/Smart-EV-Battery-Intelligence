"""Service for assessing system and database connectivity health."""

from datetime import datetime, timezone
from sqlalchemy import text
from sqlalchemy.orm import Session
from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.schemas.health import HealthResponse, DatabaseHealth


def check_health(db: Session = None) -> HealthResponse:
    """
    Check API operational health and probe database connection.

    Confirms the API process is alive and independently checks whether
    the database is reachable.
    """
    db_health = DatabaseHealth(status="disconnected")

    if db is not None:
        try:
            dialect = db.bind.dialect.name if db.bind else "unknown"
            db_health.database_type = dialect
            # Execute ping probe
            db.execute(text("SELECT 1"))
            db_health.status = "connected"
        except Exception as exc:
            logger.warning(f"Database health check probe failed: {exc}")
            db_health.status = "disconnected"
            db_health.details = str(exc)
    else:
        db_health.details = "No database session supplied"

    overall_status = "healthy" if db_health.status == "connected" else "degraded"

    return HealthResponse(
        status=overall_status,
        service=settings.PROJECT_NAME,
        version=settings.VERSION,
        environment=settings.ENVIRONMENT,
        database=db_health,
        timestamp=datetime.now(timezone.utc),
    )
