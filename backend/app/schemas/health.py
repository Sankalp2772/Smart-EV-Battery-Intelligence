"""Pydantic schemas for health and system status checks."""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class DatabaseHealth(BaseModel):
    """Health information regarding database connectivity."""

    status: str = Field(..., description="Database connection status: 'connected' or 'disconnected'")
    database_type: Optional[str] = Field(None, description="Database dialect in use (e.g., postgresql, sqlite)")
    details: Optional[str] = Field(None, description="Diagnostic detail or error message if disconnected")


class MQTTHealth(BaseModel):
    """Health information regarding MQTT broker connectivity."""

    enabled: bool = Field(..., description="Whether MQTT ingestion is enabled")
    connected: bool = Field(..., description="Whether client is connected to broker")
    broker_host: Optional[str] = Field(None, description="MQTT broker host")
    broker_port: Optional[int] = Field(None, description="MQTT broker port")
    subscription_topic: Optional[str] = Field(None, description="MQTT topic pattern subscribed")
    messages_received: int = Field(default=0, description="Total MQTT messages received")
    messages_ingested: int = Field(default=0, description="Total valid messages persisted")
    messages_failed: int = Field(default=0, description="Total messages rejected or failed")
    reconnect_count: int = Field(default=0, description="Number of broker reconnect events")
    queue_size: int = Field(default=0, description="Current pending messages in worker queue")
    queue_dropped: int = Field(default=0, description="Messages dropped due to queue overflow")
    last_message_at: Optional[str] = Field(None, description="ISO timestamp of last successfully ingested message")


class HealthResponse(BaseModel):
    """System health response model."""

    status: str = Field(..., description="Overall service status: 'healthy' or 'degraded'")
    service: str = Field(..., description="Service name")
    version: str = Field(..., description="Current application version")
    environment: str = Field(..., description="Active runtime environment")
    database: DatabaseHealth = Field(..., description="Database connectivity breakdown")
    mqtt: Optional[MQTTHealth] = Field(None, description="MQTT service health breakdown")
    timestamp: datetime = Field(..., description="Timestamp of the health check in UTC")
