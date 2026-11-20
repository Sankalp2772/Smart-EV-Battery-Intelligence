"""Pydantic schemas for health and system status checks."""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class DatabaseHealth(BaseModel):
    """Health information regarding database connectivity."""

    status: str = Field(..., description="Database connection status: 'connected' or 'disconnected'")
    database_type: Optional[str] = Field(None, description="Database dialect in use (e.g., postgresql, sqlite)")
    details: Optional[str] = Field(None, description="Diagnostic detail or error message if disconnected")


class HealthResponse(BaseModel):
    """System health response model."""

    status: str = Field(..., description="Overall service status: 'healthy' or 'degraded'")
    service: str = Field(..., description="Service name")
    version: str = Field(..., description="Current application version")
    environment: str = Field(..., description="Active runtime environment")
    database: DatabaseHealth = Field(..., description="Database connectivity breakdown")
    timestamp: datetime = Field(..., description="Timestamp of the health check in UTC")
