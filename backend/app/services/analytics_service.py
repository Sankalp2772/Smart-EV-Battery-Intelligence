"""Service layer coordinating machine learning and analytics workflows."""

from datetime import datetime, timezone, timedelta
import os
from pathlib import Path
from typing import List, Optional
from sqlalchemy import select, desc
from sqlalchemy.orm import Session

from backend.app.core.logging import logger
from backend.app.models.telemetry import TelemetryRecord
from backend.app.models.vehicle_profile import VehicleProfile
from backend.app.schemas.analytics import (
    TemperatureForecastRequest,
    TemperatureForecastResponse,
    EnergySummaryResponse,
    RangeEstimationResponse,
    AnomalyScanRequest,
    AnomalyScanResponse,
    BmsPowerLimitResponse,
)
from backend.app.services.profile_service import ProfileService
from ml.validation import prepare_telemetry_dataframe
from ml.energy import calculate_energy_consumption
from ml.range import estimate_remaining_range
from ml.anomalies import BatteryAnomalyDetector, scan_telemetry_for_anomalies, ThresholdConfig
from ml.forecasting import TemperatureForecaster
from ml.power_limit import calculate_bms_power_limit


# Path to pre-trained forecaster artifact
DEFAULT_MODEL_PATH = Path("ml/models/temperature_forecaster.joblib")


class AnalyticsService:
    """Orchestrates ML pipelines, numerical energy integration, and anomaly detection."""

    _forecaster_instance: Optional[TemperatureForecaster] = None
    _anomaly_detector_instance: Optional[BatteryAnomalyDetector] = None

    @classmethod
    def get_forecaster(cls) -> TemperatureForecaster:
        """Lazy load or return initialized temperature forecasting model."""
        if cls._forecaster_instance is None:
            if DEFAULT_MODEL_PATH.exists():
                try:
                    cls._forecaster_instance = TemperatureForecaster.load(DEFAULT_MODEL_PATH)
                    logger.info(f"Loaded existing temperature forecasting artifact from {DEFAULT_MODEL_PATH}")
                except Exception as exc:
                    logger.warning(f"Failed to load artifact from {DEFAULT_MODEL_PATH}: {exc}. Initializing fallback.")
                    cls._forecaster_instance = TemperatureForecaster(horizon_steps=5)
            else:
                logger.info("No saved forecaster artifact found. Creating new forecaster instance.")
                cls._forecaster_instance = TemperatureForecaster(horizon_steps=5)
        return cls._forecaster_instance

    @classmethod
    def get_anomaly_detector(cls) -> BatteryAnomalyDetector:
        """Lazy load or return fitted Isolation Forest anomaly detector."""
        if cls._anomaly_detector_instance is None:
            cls._anomaly_detector_instance = BatteryAnomalyDetector(contamination=0.05, random_state=42)
        return cls._anomaly_detector_instance

    @staticmethod
    def _fetch_records_for_vehicle(
        db: Session,
        vehicle_id: str,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        limit: int = 1000,
        most_recent_first: bool = True,
    ) -> List[dict]:
        """Query raw telemetry dicts for a vehicle ordered chronologically."""
        query = select(TelemetryRecord).filter(TelemetryRecord.vehicle_id == vehicle_id.strip())
        if start_time:
            query = query.filter(TelemetryRecord.timestamp >= start_time)
        if end_time:
            query = query.filter(TelemetryRecord.timestamp <= end_time)

        if most_recent_first:
            query = query.order_by(TelemetryRecord.timestamp.desc()).limit(limit)
            records = list(db.execute(query).scalars().all())
            # Re-order ascending to maintain chronological sequence for time-series analytics
            records.reverse()
        else:
            query = query.order_by(TelemetryRecord.timestamp.asc()).limit(limit)
            records = list(db.execute(query).scalars().all())

        return [
            {
                "vehicle_id": r.vehicle_id,
                "timestamp": r.timestamp.isoformat(),
                "voltage": r.voltage,
                "current": r.current,
                "instantaneous_power_kw": r.instantaneous_power_kw,
                "battery_temperature": r.battery_temperature,
                "soc": r.soc,
                "speed": r.speed,
                "odometer": r.odometer,
                "ambient_temperature": r.ambient_temperature,
                "data_source": r.data_source,
            }
            for r in records
        ]


    @classmethod
    def forecast_temperature(
        cls,
        db: Session,
        request: TemperatureForecastRequest,
    ) -> TemperatureForecastResponse:
        """Execute temperature forecast using recent vehicle history or provided records."""
        forecaster = cls.get_forecaster()

        if request.records and len(request.records) >= 5:
            raw_records = [r.model_dump() for r in request.records]
        elif request.vehicle_id:
            # Query recent 50 records from database
            raw_records = cls._fetch_records_for_vehicle(db, vehicle_id=request.vehicle_id, limit=50)
            if len(raw_records) < 5:
                raise ValueError(
                    f"Insufficient telemetry for vehicle '{request.vehicle_id}': found {len(raw_records)} records, "
                    f"minimum 5 required for forecasting."
                )
        else:
            raise ValueError("Must provide either 'vehicle_id' or a sequence of 'records' (minimum 5).")

        # If forecaster is not fitted yet, fit it on current batch
        if not forecaster.is_fitted:
            if len(raw_records) >= 20:
                forecaster.train_and_evaluate(raw_records, train_ratio=0.8)
            else:
                raise ValueError(
                    f"Forecasting model is not yet fitted and requires at least 20 records to train; got {len(raw_records)}."
                )

        prediction_result = forecaster.predict_temperature(raw_records)

        return TemperatureForecastResponse(
            current_temperature=prediction_result["current_temperature"],
            forecast_temperature=prediction_result["forecast_temperature"],
            forecast_horizon_steps=prediction_result["forecast_horizon_steps"],
            predicted_delta_deg=prediction_result["predicted_delta_deg"],
            baseline_persistence_temperature=prediction_result["baseline_persistence_temperature"],
            evaluation_metrics=prediction_result.get("evaluation_metrics"),
        )

    @classmethod
    def compute_energy_summary(
        cls,
        db: Session,
        vehicle_id: str,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        max_gap_seconds: float = 120.0,
    ) -> EnergySummaryResponse:
        """Integrate power over time into energy (kWh) for a vehicle over a designated time range."""
        raw_records = cls._fetch_records_for_vehicle(
            db, vehicle_id=vehicle_id, start_time=start_time, end_time=end_time, limit=5000
        )
        if not raw_records:
            raise ValueError(f"No telemetry found for vehicle '{vehicle_id}' in specified window.")

        energy_res = calculate_energy_consumption(raw_records, max_gap_seconds=max_gap_seconds)
        issues = energy_res.quality_report.issues if energy_res.quality_report else []

        return EnergySummaryResponse(
            vehicle_id=vehicle_id,
            start_time=start_time,
            end_time=end_time,
            discharge_kwh=energy_res.discharge_kwh,
            charge_kwh=energy_res.charge_kwh,
            net_energy_kwh=energy_res.net_energy_kwh,
            duration_seconds=energy_res.duration_seconds,
            active_driving_seconds=energy_res.active_driving_seconds,
            active_charging_seconds=energy_res.active_charging_seconds,
            idle_seconds=energy_res.idle_seconds,
            avg_discharge_power_kw=energy_res.avg_discharge_power_kw,
            avg_charge_power_kw=energy_res.avg_charge_power_kw,
            peak_discharge_power_kw=energy_res.peak_discharge_power_kw,
            peak_charge_power_kw=energy_res.peak_charge_power_kw,
            integrated_intervals=energy_res.integrated_intervals,
            skipped_large_gaps=energy_res.skipped_large_gaps,
            data_quality_issues=issues,
        )

    @classmethod
    def estimate_range(
        cls,
        db: Session,
        vehicle_id: str,
        pack_capacity_kwh: Optional[float] = None,
        window_minutes: int = 60,
    ) -> RangeEstimationResponse:
        """Estimate remaining vehicle driving range based on usable battery energy and consumption."""
        # 1. Resolve capacity from profile if available, or supplied parameter
        profile = ProfileService.get_by_vehicle_id(db, vehicle_id=vehicle_id)
        effective_capacity = pack_capacity_kwh
        if effective_capacity is None and profile is not None:
            effective_capacity = profile.usable_capacity_kwh or profile.battery_capacity_kwh

        cutoff_time = datetime.now(timezone.utc) - timedelta(minutes=window_minutes)
        raw_records = cls._fetch_records_for_vehicle(
            db, vehicle_id=vehicle_id, start_time=cutoff_time, limit=1000
        )

        if not raw_records:
            # Fall back to latest available records if window had none
            raw_records = cls._fetch_records_for_vehicle(db, vehicle_id=vehicle_id, limit=50)

        if not raw_records:
            return RangeEstimationResponse(
                vehicle_id=vehicle_id,
                is_available=False,
                explanation=f"No telemetry records exist for vehicle '{vehicle_id}'.",
                limitations=["Vehicle has never reported telemetry."],
            )

        range_result = estimate_remaining_range(
            telemetry_history=raw_records,
            battery_capacity_kwh=effective_capacity,
        )

        return RangeEstimationResponse(
            vehicle_id=vehicle_id,
            is_available=range_result.is_available,
            estimated_range_km=range_result.estimated_range_km,
            min_range_km=range_result.min_range_km,
            max_range_km=range_result.max_range_km,
            usable_energy_kwh=range_result.usable_energy_kwh,
            consumption_kwh_per_km=range_result.consumption_kwh_per_km,
            consumption_source=range_result.consumption_source,
            battery_soc_percent=range_result.battery_soc_percent,
            pack_capacity_kwh=range_result.pack_capacity_kwh,
            explanation=range_result.explanation,
            limitations=range_result.limitations,
        )

    @classmethod
    def scan_for_anomalies(
        cls,
        db: Session,
        request: AnomalyScanRequest,
    ) -> AnomalyScanResponse:
        """Scan telemetry for engineering safety violations and statistical outliers using vehicle profile thresholds."""
        detector = cls.get_anomaly_detector()

        # 1. Resolve vehicle profile thresholds if vehicle_id is provided
        threshold_config: Optional[ThresholdConfig] = None
        if request.vehicle_id:
            profile = ProfileService.get_by_vehicle_id(db, vehicle_id=request.vehicle_id)
            if profile:
                threshold_config = ThresholdConfig(
                    over_temp_critical=profile.temperature_critical_c,
                    over_temp_warning=profile.temperature_warning_c,
                    under_voltage_fault=profile.minimum_voltage_v,
                    over_voltage_fault=profile.maximum_voltage_v,
                    max_discharge_current=profile.maximum_discharge_current_a,
                )

        if request.records and len(request.records) > 0:
            raw_records = [r.model_dump() for r in request.records]
        elif request.vehicle_id:
            raw_records = cls._fetch_records_for_vehicle(db, vehicle_id=request.vehicle_id, limit=500)
            if not raw_records:
                raise ValueError(f"No telemetry found for vehicle '{request.vehicle_id}'.")
        else:
            raise ValueError("Must provide either 'vehicle_id' or 'records' list.")

        # If detector is not fitted and we have enough records, fit it
        if not detector.is_fitted and len(raw_records) >= 20:
            df_temp, _ = prepare_telemetry_dataframe(raw_records, min_records=20)
            if not df_temp.empty:
                detector.fit(df_temp)

        scan_result = scan_telemetry_for_anomalies(
            raw_records,
            detector=detector,
            config=threshold_config,
        )

        return AnomalyScanResponse(
            total_records_scanned=scan_result["total_records_scanned"],
            anomaly_count=scan_result["anomaly_count"],
            fault_count=scan_result["fault_count"],
            is_clean=(scan_result["anomaly_count"] == 0),
            anomalies=scan_result["anomalies"],
            data_quality_issues=scan_result["quality_report"].get("issues", []),
        )

    @classmethod
    def predict_bms_power_limit(
        cls,
        db: Session,
        vehicle_id: str,
        target_temp_limit_c: Optional[float] = None,
    ) -> BmsPowerLimitResponse:
        """Predict safe BMS power limit (kW / W / A) so battery does not breach thermal limits."""
        raw_records = cls._fetch_records_for_vehicle(db, vehicle_id=vehicle_id, limit=50)
        if not raw_records:
            raise ValueError(f"No telemetry found for vehicle '{vehicle_id}'.")

        profile = ProfileService.get_by_vehicle_id(db, vehicle_id=vehicle_id)
        forecaster = cls.get_forecaster()
        if not forecaster.is_fitted and len(raw_records) >= 30:
            try:
                forecaster.train_and_evaluate(raw_records, train_ratio=0.8)
            except ValueError:
                pass

        result = calculate_bms_power_limit(
            telemetry_history=raw_records,
            forecaster=forecaster if forecaster.is_fitted else None,
            nominal_voltage_v=profile.nominal_voltage_v if profile else None,
            max_discharge_current_a=profile.maximum_discharge_current_a if profile else None,
            temp_warning_c=profile.temperature_warning_c if profile else None,
            temp_critical_c=profile.temperature_critical_c if profile else None,
            target_temp_limit_c=target_temp_limit_c,
        )
        return BmsPowerLimitResponse(vehicle_id=vehicle_id, **result.to_dict())
