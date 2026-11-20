"""API v1 Router aggregation."""

from fastapi import APIRouter
from backend.app.api.v1.endpoints import health, telemetry, analytics, profiles, simulator

api_router = APIRouter()

api_router.include_router(health.router, tags=["Health"])
api_router.include_router(profiles.router, prefix="/profiles", tags=["Profiles"])
api_router.include_router(telemetry.router, prefix="/telemetry", tags=["Telemetry"])
api_router.include_router(analytics.router, prefix="/analytics", tags=["Analytics"])
api_router.include_router(simulator.router, prefix="/simulator", tags=["Simulator"])

