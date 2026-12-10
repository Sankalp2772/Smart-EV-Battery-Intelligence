"""FastAPI Application Entry Point."""

from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.db.base import Base
from backend.app.db.session import engine, get_db
from backend.app.api.v1.api import api_router
from backend.app.api.buggy import buggy_api_router
from backend.app.api.buggy.ws import router as ws_router
from backend.app.schemas.health import HealthResponse
from backend.app.services.health_service import check_health


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager: handles startup and shutdown tasks."""
    logger.info("Initializing Smart EV Battery Intelligence API...")
    try:
        # Create database tables if database is reachable (safe for SQLite and local dev)
        Base.metadata.create_all(bind=engine)
        logger.info("Database tables verified/initialized successfully.")

        # Seed standard default vehicle profiles if database has none
        from backend.app.db.session import SessionLocal
        from backend.app.services.profile_service import ProfileService
        seed_db = SessionLocal()
        try:
            ProfileService.seed_default_profiles_if_empty(seed_db)
        finally:
            seed_db.close()
    except Exception as exc:
        logger.warning(
            f"Database auto-migration skipped on startup (DB might be offline): {exc}"
        )

    # Start background MQTT ingestion service if enabled
    from backend.app.services.mqtt_service import mqtt_service
    from backend.app.mqtt.hivemq_manager import hivemq_manager, ws_hub
    import asyncio
    ws_hub.set_loop(asyncio.get_running_loop())
    mqtt_service.start()

    yield

    logger.info("Shutting down Smart EV Battery Intelligence API...")
    mqtt_service.stop()
    hivemq_manager.disconnect()


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description=(
        "IoT-enabled EV battery monitoring and telemetry analytics platform. "
        "Provides high-frequency telemetry ingestion, state validation, and historical analytics."
    ),
    openapi_url="/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Top-level root endpoint
@app.get("/", tags=["System"])
def root():
    """Root metadata endpoint."""
    return {
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT,
        "docs_url": "/docs",
        "health_url": "/health",
        "api_v1_prefix": "/api/v1",
    }


# Top-level health check endpoint
@app.get(
    "/health",
    response_model=HealthResponse,
    tags=["Health"],
    summary="Root Health Check",
    description="Confirms that the API is running and independently reports database connectivity.",
)
def root_health(db: Session = Depends(get_db)) -> HealthResponse:
    """Check API running state and database connectivity status."""
    return check_health(db)


# Mount versioned API router + Electric Buggy API & WebSocket routers
app.include_router(api_router, prefix="/api/v1")
app.include_router(buggy_api_router, prefix="/api")
app.include_router(ws_router)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "backend.app.main:app",
        host=settings.BACKEND_HOST,
        port=settings.BACKEND_PORT,
        reload=settings.DEBUG,
    )
