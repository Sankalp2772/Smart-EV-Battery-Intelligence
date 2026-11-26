"""Service for assessing system and database connectivity health."""

from datetime import datetime, timezone
from sqlalchemy import text
from sqlalchemy.orm import Session
from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.schemas.health import HealthResponse, DatabaseHealth, MQTTHealth
from backend.app.services.mqtt_service import mqtt_service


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

    mqtt_stats = mqtt_service.stats
    mqtt_health = MQTTHealth(
        enabled=mqtt_stats["enabled"],
        connected=mqtt_stats["connected"],
        broker_host=mqtt_stats["broker_host"],
        broker_port=mqtt_stats["broker_port"],
        subscription_topic=mqtt_stats["subscription_topic"],
        messages_received=mqtt_stats["messages_received"],
        messages_ingested=mqtt_stats["messages_ingested"],
        messages_failed=mqtt_stats["messages_failed"],
        reconnect_count=mqtt_stats.get("reconnect_count", 0),
        queue_size=mqtt_stats.get("queue_size", 0),
        queue_dropped=mqtt_stats.get("queue_dropped", 0),
        last_message_at=mqtt_stats.get("last_message_at"),
    )

    return HealthResponse(
        status=overall_status,
        service=settings.PROJECT_NAME,
        version=settings.VERSION,
        environment=settings.ENVIRONMENT,
        database=db_health,
        mqtt=mqtt_health,
        timestamp=datetime.now(timezone.utc),
    )
