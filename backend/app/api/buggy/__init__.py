"""Aggregated Electric Buggy Battery Thermal Intelligence routers (/api/* and /ws/telemetry)."""

from fastapi import APIRouter
from backend.app.api.buggy import (
    auth,
    batteries,
    mqtt_routes,
    analysis_routes,
    telemetry_and_ml_routes,
    agent_routes,
)

buggy_api_router = APIRouter()
buggy_api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
buggy_api_router.include_router(batteries.router, prefix="/batteries", tags=["Battery Profiles"])
buggy_api_router.include_router(mqtt_routes.router, prefix="/mqtt", tags=["MQTT Configuration"])
buggy_api_router.include_router(analysis_routes.router, prefix="/analysis", tags=["Historical Analysis"])
buggy_api_router.include_router(telemetry_and_ml_routes.router, tags=["Live Telemetry, Predictions & Alerts"])
buggy_api_router.include_router(agent_routes.router, prefix="/agent", tags=["Pit-Crew AI Triage Agent"])
