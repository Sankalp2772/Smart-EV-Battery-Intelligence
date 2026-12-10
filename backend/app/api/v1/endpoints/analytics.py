"""API endpoints for Machine Learning and Battery Analytics."""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.schemas.analytics import (
    TemperatureForecastRequest,
    TemperatureForecastResponse,
    EnergySummaryResponse,
    RangeEstimationResponse,
    AnomalyScanRequest,
    AnomalyScanResponse,
    BmsPowerLimitResponse,
)
from backend.app.schemas.soh import BatterySoHResponse
from backend.app.services.analytics_service import AnalyticsService
from backend.app.services.soh_service import SoHService
from backend.app.api.v1.endpoints.telemetry import parse_query_datetime

router = APIRouter()


@router.post(
    "/temperature-forecast",
    response_model=TemperatureForecastResponse,
    summary="Forecast Battery Temperature",
    description=(
        "Forecasts battery temperature H steps into the future using causal historical signals "
        "and benchmarks against a persistence baseline."
    ),
)
def forecast_temperature(
    request: TemperatureForecastRequest,
    db: Session = Depends(get_db),
) -> TemperatureForecastResponse:
    """Predict future battery temperature from historical or supplied telemetry."""
    try:
        return AnalyticsService.forecast_temperature(db=db, request=request)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Forecasting engine error: {exc}",
        )


@router.get(
    "/energy-summary",
    response_model=EnergySummaryResponse,
    summary="Calculate Integrated Electrical Energy",
    description=(
        "Integrates instantaneous electrical power over time to compute total discharge energy (kWh), "
        "regenerative charging energy (kWh), and net energy consumed."
    ),
)
def get_energy_summary(
    vehicle_id: str = Query(..., description="Vehicle or battery pack identifier"),
    start_time: Optional[str] = Query(None, description="Start timestamp filter (ISO 8601 UTC)"),
    end_time: Optional[str] = Query(None, description="End timestamp filter (ISO 8601 UTC)"),
    max_gap_seconds: float = Query(120.0, ge=10.0, le=3600.0, description="Max continuous gap before key-off split"),
    db: Session = Depends(get_db),
) -> EnergySummaryResponse:
    """Compute numerical energy metrics from timestamped power readings."""
    parsed_start = parse_query_datetime(start_time, "start_time")
    parsed_end = parse_query_datetime(end_time, "end_time")

    if parsed_start and parsed_end and parsed_start > parsed_end:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Parameter 'start_time' must be earlier than or equal to 'end_time'.",
        )

    try:
        return AnalyticsService.compute_energy_summary(
            db=db,
            vehicle_id=vehicle_id,
            start_time=parsed_start,
            end_time=parsed_end,
            max_gap_seconds=max_gap_seconds,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )


@router.get(
    "/remaining-range",
    response_model=RangeEstimationResponse,
    summary="Estimate Remaining Driving Range",
    description=(
        "Estimates vehicle driving range (km) based on available usable battery energy and "
        "empirical or baseline consumption per kilometre."
    ),
)
def get_remaining_range(
    vehicle_id: str = Query(..., description="Vehicle or battery pack identifier"),
    pack_capacity_kwh: Optional[float] = Query(None, gt=0.0, le=500.0, description="Optional override for nominal pack battery capacity in kWh"),
    window_minutes: int = Query(60, ge=5, le=1440, description="Recent observation window in minutes"),
    db: Session = Depends(get_db),
) -> RangeEstimationResponse:
    """Compute remaining vehicle range and uncertainty bounds."""
    try:
        return AnalyticsService.estimate_range(
            db=db,
            vehicle_id=vehicle_id,
            pack_capacity_kwh=pack_capacity_kwh,
            window_minutes=window_minutes,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Range estimation error: {exc}",
        )


@router.post(
    "/anomalies",
    response_model=AnomalyScanResponse,
    summary="Scan Telemetry for Anomalies and Faults",
    description=(
        "Scans telemetry for hard engineering safety threshold violations (over-temp, under-voltage, "
        "rapid thermal spikes) and multivariate statistical outliers using Isolation Forest."
    ),
)
def scan_anomalies(
    request: AnomalyScanRequest,
    db: Session = Depends(get_db),
) -> AnomalyScanResponse:
    """Execute dual threshold and ML anomaly detection on telemetry records."""
    try:
        return AnalyticsService.scan_for_anomalies(db=db, request=request)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Anomaly scanning engine error: {exc}",
        )


@router.get(
    "/soh/{vehicle_id}",
    response_model=BatterySoHResponse,
    summary="Get Battery State of Health (SoH) and Degradation Metrics",
    description=(
        "Analyzes battery State of Health (SoH %), capacity retention, cumulative charge/discharge throughput, "
        "step-load internal resistance (mΩ), and remaining useful life (RUL) projections."
    ),
)
def get_battery_soh(
    vehicle_id: str,
    db: Session = Depends(get_db),
) -> BatterySoHResponse:
    """Retrieve verified battery State of Health and degradation analysis."""
    try:
        return SoHService.analyze_vehicle_soh(db=db, vehicle_id=vehicle_id)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"SoH analysis service error: {exc}",
        )


@router.get(
    "/bms-power-limit",
    response_model=BmsPowerLimitResponse,
    summary="Predict Safe BMS Power Limit",
    description=(
        "Calculates the maximum safe power (kW / W) and current (A) the BMS should enforce "
        "under current driving conditions to stay below the configured battery temperature limit."
    ),
)
def get_bms_power_limit(
    vehicle_id: str = Query(..., description="Vehicle or battery pack identifier"),
    target_temp_limit_c: Optional[float] = Query(
        None,
        ge=0.0,
        le=100.0,
        description="Optional thermal limit override (°C); defaults to vehicle profile warning limit",
    ),
    db: Session = Depends(get_db),
) -> BmsPowerLimitResponse:
    """Predict recommended BMS power ceiling to prevent hitting the thermal limit."""
    try:
        return AnalyticsService.predict_bms_power_limit(
            db=db,
            vehicle_id=vehicle_id,
            target_temp_limit_c=target_temp_limit_c,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"BMS power limit prediction error: {exc}",
        )

