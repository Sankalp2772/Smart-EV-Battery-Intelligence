"""Pydantic schemas for simulator control requests and responses."""

from typing import List, Optional
from pydantic import BaseModel, Field, field_validator


class SimulatorBurstRequest(BaseModel):
    """Parameters for triggering a controlled telemetry burst from the simulator."""

    vehicle_id: str = Field(
        default="SIM-EV-001",
        min_length=1,
        max_length=64,
        description="Target vehicle identifier for simulated telemetry.",
        examples=["SIM-EV-001"],
    )
    record_count: Optional[int] = Field(
        default=None,
        ge=1,
        le=500,
        description="Number of telemetry records to generate (between 1 and 500).",
        examples=[60],
    )
    count: Optional[int] = Field(
        default=None,
        ge=1,
        le=500,
        description="Alias for record_count.",
        examples=[60],
    )
    mode: str = Field(
        default="driving",
        description="Operational driving scenario: 'driving', 'charging', or 'mixed'.",
        examples=["driving"],
    )
    interval_seconds: float = Field(
        default=1.0,
        ge=0.1,
        le=60.0,
        description="Time delta in seconds between sequential simulated readings.",
        examples=[1.0],
    )

    @property
    def effective_count(self) -> int:
        """Resolve effective record count between record_count and count, default to 60."""
        if self.record_count is not None:
            return self.record_count
        if self.count is not None:
            return self.count
        return 60

    @field_validator("vehicle_id")
    @classmethod
    def validate_vehicle_id(cls, v: str) -> str:
        trimmed = v.strip()
        if not trimmed:
            raise ValueError("vehicle_id cannot be blank.")
        return trimmed

    @field_validator("mode")
    @classmethod
    def validate_mode(cls, v: str) -> str:
        clean = v.strip().lower()
        if clean not in ["mixed", "driving", "charging"]:
            raise ValueError("mode must be one of 'driving', 'charging', or 'mixed'.")
        return clean


class SimulatorBurstResponse(BaseModel):
    """Summary of simulated telemetry generation and persistence."""

    vehicle_id: str
    mode: str
    generated_count: int
    inserted_count: int
    duplicate_count: int
    latest_timestamp: Optional[str] = None
    total_generated: Optional[int] = None
    invalid_count: Optional[int] = 0
    errors: List[dict] = Field(default_factory=list)
