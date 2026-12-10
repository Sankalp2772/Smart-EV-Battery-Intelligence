"""Live Telemetry, Predictions, Alerts, Safe Current & Model Training Routes (Section 15)."""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.security import get_current_user
from backend.app.db.session import get_db
from backend.app.models.buggy import (
    BatteryProfile,
    BatteryTelemetry,
    PredictionRecord,
    ThermalAlert,
    User,
)
from backend.app.mqtt.hivemq_manager import hivemq_manager
from backend.app.prediction.thermal_engine import (
    XGBoostThermalForecaster,
    extract_battery_temp_stats,
)
from backend.app.thermal.current_recommender import recommend_safe_discharge_current

router = APIRouter()
_shared_forecaster = XGBoostThermalForecaster()
_shared_forecaster.load_if_exists()


def _resolve_profile(
    db: Session,
    user: User,
    battery_profile_id: Optional[str],
) -> Optional[BatteryProfile]:
    if battery_profile_id:
        prof = db.scalar(
            select(BatteryProfile).where(
                BatteryProfile.id == battery_profile_id,
                BatteryProfile.user_id == user.id,
            )
        )
        if not prof:
            raise HTTPException(status_code=404, detail="Battery profile not found.")
        return prof
    return db.scalar(
        select(BatteryProfile)
        .where(BatteryProfile.user_id == user.id)
        .order_by(BatteryProfile.updated_at.desc())
    )


def _row_to_dict(r: BatteryTelemetry) -> Dict[str, Any]:
    max_t, avg_t, delta_t, cnt = extract_battery_temp_stats(r.battery_temperatures)
    return {
        "id": r.id,
        "battery_profile_id": r.battery_profile_id,
        "session_id": r.session_id,
        "timestamp": r.timestamp.isoformat(),
        "voltage": r.voltage,
        "current": r.current,
        "power": r.power,
        "soc": r.soc,
        "battery_temperatures": r.battery_temperatures or {},
        "max_battery_temp": max_t,
        "avg_battery_temp": avg_t,
        "sensor_delta_c": delta_t,
        "temp_sensor_count": cnt,
        "ambient_temperature": r.ambient_temperature,
        "motor_temperature": r.motor_temperature,
        "controller_temperature": r.controller_temperature,
        "speed": r.speed,
        "rpm": r.rpm,
        "regen": r.regen,
        "status": r.status,
        "source": r.source,
    }


@router.get("/telemetry/latest")
def get_latest_telemetry(
    battery_profile_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Return latest live/stored telemetry reading and freshness status."""
    profile = _resolve_profile(db, current_user, battery_profile_id)
    query = select(BatteryTelemetry)
    if profile:
        query = query.where(BatteryTelemetry.battery_profile_id == profile.id)
    row = db.scalar(query.order_by(BatteryTelemetry.timestamp.desc()))
    mqtt_status = hivemq_manager.get_status()
    if not row:
        return {
            "available": False,
            "freshness_seconds": None,
            "is_stale": True,
            "mqtt_status": mqtt_status,
            "telemetry": None,
        }

    ts = row.timestamp if row.timestamp.tzinfo else row.timestamp.replace(tzinfo=timezone.utc)
    freshness = max(0.0, (datetime.now(timezone.utc) - ts).total_seconds())
    return {
        "available": True,
        "freshness_seconds": round(freshness, 1),
        "is_stale": freshness > 30.0,
        "mqtt_status": mqtt_status,
        "telemetry": _row_to_dict(row),
    }


@router.get("/telemetry/history")
def get_telemetry_history(
    battery_profile_id: Optional[str] = Query(None),
    window_minutes: Optional[int] = Query(None, ge=1, le=1440),
    limit: int = Query(300, ge=1, le=2000),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Return time-series telemetry history with selectable 1m/5m/15m/30m/session window."""
    profile = _resolve_profile(db, current_user, battery_profile_id)
    query = select(BatteryTelemetry)
    if profile:
        query = query.where(BatteryTelemetry.battery_profile_id == profile.id)
    if window_minutes is not None:
        cutoff = datetime.now(timezone.utc) - timedelta(minutes=window_minutes)
        query = query.where(BatteryTelemetry.timestamp >= cutoff)

    rows = list(db.scalars(query.order_by(BatteryTelemetry.timestamp.desc()).limit(limit)).all())
    rows.reverse()
    return {
        "count": len(rows),
        "window_minutes": window_minutes,
        "items": [_row_to_dict(r) for r in rows],
    }


@router.get("/predictions/latest")
def get_latest_prediction(
    battery_profile_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Compute or return latest 5/10/15/20m battery temperature forecast."""
    profile = _resolve_profile(db, current_user, battery_profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Configure a battery profile first.")

    rows = list(
        db.scalars(
            select(BatteryTelemetry)
            .where(BatteryTelemetry.battery_profile_id == profile.id)
            .order_by(BatteryTelemetry.timestamp.desc())
            .limit(60)
        ).all()
    )
    rows.reverse()
    records = [_row_to_dict(r) for r in rows]
    therm = profile.thermal_limits or {}

    _shared_forecaster.load_if_exists()
    pred = _shared_forecaster.predict_horizons(
        records=records,
        warning_temp_c=float(therm.get("warning_temp_c") or 45.0),
        critical_temp_c=float(therm.get("critical_temp_c") or 55.0),
        thermal_params=profile.thermal_model_params,
    )
    return {
        "battery_profile_id": profile.id,
        "warning_temp_c": float(therm.get("warning_temp_c") or 45.0),
        "critical_temp_c": float(therm.get("critical_temp_c") or 55.0),
        **pred.to_dict(),
    }


@router.get("/predictions/history")
def get_prediction_history(
    battery_profile_id: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Return historical predictions paired with actual temperatures for comparison."""
    profile = _resolve_profile(db, current_user, battery_profile_id)
    if not profile:
        return {"items": []}

    preds = list(
        db.scalars(
            select(PredictionRecord)
            .where(PredictionRecord.battery_profile_id == profile.id)
            .order_by(PredictionRecord.timestamp.desc())
            .limit(limit)
        ).all()
    )
    preds.reverse()
    return {
        "battery_profile_id": profile.id,
        "items": [
            {
                "id": p.id,
                "timestamp": p.timestamp.isoformat(),
                "actual_temperature": p.current_temperature,
                "predicted_5m": p.predicted_5m,
                "predicted_10m": p.predicted_10m,
                "predicted_15m": p.predicted_15m,
                "predicted_20m": p.predicted_20m,
                "predicted_peak_10m": p.predicted_peak_10m,
                "predicted_peak_20m": p.predicted_peak_20m,
                "uncertainty": p.uncertainty,
                "confidence": p.confidence,
                "model_version": p.model_version,
            }
            for p in preds
        ],
    }


@router.get("/predictions/metrics")
def get_prediction_metrics(
    battery_profile_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Compare stored predictions against actual future readings + model training metrics."""
    _shared_forecaster.load_if_exists()
    profile = _resolve_profile(db, current_user, battery_profile_id)
    live_comparison = {"paired_samples": 0, "live_5m_mae": None}

    if profile:
        preds = list(
            db.scalars(
                select(PredictionRecord)
                .where(PredictionRecord.battery_profile_id == profile.id)
                .order_by(PredictionRecord.timestamp.asc())
                .limit(200)
            ).all()
        )
        tels = list(
            db.scalars(
                select(BatteryTelemetry)
                .where(BatteryTelemetry.battery_profile_id == profile.id)
                .order_by(BatteryTelemetry.timestamp.asc())
                .limit(1000)
            ).all()
        )
        errors_5m: List[float] = []
        for p in preds:
            if p.predicted_5m is None:
                continue
            target_ts = p.timestamp + timedelta(minutes=5)
            closest = None
            best_diff = 90.0
            for t in tels:
                diff = abs((t.timestamp - target_ts).total_seconds())
                max_t, _, _, _ = extract_battery_temp_stats(t.battery_temperatures)
                if max_t is not None and diff < best_diff:
                    best_diff = diff
                    closest = max_t
            if closest is not None:
                errors_5m.append(abs(p.predicted_5m - closest))
        if errors_5m:
            live_comparison = {
                "paired_samples": len(errors_5m),
                "live_5m_mae": round(sum(errors_5m) / len(errors_5m), 3),
            }

    return {
        "model_trained": _shared_forecaster.is_trained,
        "training_metrics": _shared_forecaster.metrics,
        "live_comparison": live_comparison,
    }


@router.get("/alerts")
def list_alerts(
    battery_profile_id: Optional[str] = Query(None),
    unacknowledged_only: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """List predictive and immediate thermal/telemetry alerts for user."""
    profile = _resolve_profile(db, current_user, battery_profile_id)
    query = select(ThermalAlert)
    if profile:
        query = query.where(ThermalAlert.battery_profile_id == profile.id)
    if unacknowledged_only:
        query = query.where(ThermalAlert.acknowledged == False)  # noqa: E712

    rows = list(db.scalars(query.order_by(ThermalAlert.timestamp.desc()).limit(100)).all())
    return {
        "total": len(rows),
        "unacknowledged": sum(1 for r in rows if not r.acknowledged),
        "items": [
            {
                "id": r.id,
                "battery_profile_id": r.battery_profile_id,
                "timestamp": r.timestamp.isoformat(),
                "severity": r.severity,
                "alert_type": r.alert_type,
                "trigger_condition": r.trigger_condition,
                "actual_temperature": r.actual_temperature,
                "predicted_temperature": r.predicted_temperature,
                "forecast_horizon_min": r.forecast_horizon_min,
                "recommendation": r.recommendation,
                "acknowledged": r.acknowledged,
                "acknowledged_at": r.acknowledged_at.isoformat() if r.acknowledged_at else None,
            }
            for r in rows
        ],
    }


@router.post("/alerts/{alert_id}/acknowledge")
def acknowledge_alert(
    alert_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Acknowledge a specific alert owned by the user's battery profile."""
    alert = db.scalar(select(ThermalAlert).where(ThermalAlert.id == alert_id))
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found.")
    if alert.battery_profile_id:
        prof = db.scalar(
            select(BatteryProfile).where(
                BatteryProfile.id == alert.battery_profile_id,
                BatteryProfile.user_id == current_user.id,
            )
        )
        if not prof:
            raise HTTPException(status_code=403, detail="Not authorized to acknowledge this alert.")

    alert.acknowledged = True
    alert.acknowledged_at = datetime.now(timezone.utc)
    db.commit()
    return {"id": alert.id, "acknowledged": True, "acknowledged_at": alert.acknowledged_at.isoformat()}


@router.get("/thermal/recommended-current")
def get_recommended_current(
    battery_profile_id: Optional[str] = Query(None),
    horizon_minutes: int = Query(10, ge=5, le=20),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Simulate candidate discharge currents and return safe recommended ceiling."""
    profile = _resolve_profile(db, current_user, battery_profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Battery profile required.")

    latest = db.scalar(
        select(BatteryTelemetry)
        .where(BatteryTelemetry.battery_profile_id == profile.id)
        .order_by(BatteryTelemetry.timestamp.desc())
    )
    if not latest:
        rec = recommend_safe_discharge_current(
            current_temp_c=None,
            latest_current_a=None,
            ambient_temp_c=None,
            latest_voltage_v=None,
            electrical_limits=profile.electrical_limits,
            thermal_limits=profile.thermal_limits,
            thermal_model_params=profile.thermal_model_params,
            horizon_minutes=horizon_minutes,
        )
        return {"battery_profile_id": profile.id, **rec.to_dict()}

    max_t, _, _, _ = extract_battery_temp_stats(latest.battery_temperatures)
    rec = recommend_safe_discharge_current(
        current_temp_c=max_t,
        latest_current_a=latest.current,
        ambient_temp_c=latest.ambient_temperature,
        latest_voltage_v=latest.voltage,
        electrical_limits=profile.electrical_limits,
        thermal_limits=profile.thermal_limits,
        thermal_model_params=profile.thermal_model_params,
        horizon_minutes=horizon_minutes,
    )
    return {"battery_profile_id": profile.id, **rec.to_dict()}


@router.get("/model/status")
def get_model_status(_current_user: User = Depends(get_current_user)) -> Dict[str, Any]:
    """Return XGBoost model training state and metadata."""
    _shared_forecaster.load_if_exists()
    return {
        "is_trained": _shared_forecaster.is_trained,
        "trained_at": _shared_forecaster.trained_at,
        "model_path": str(_shared_forecaster.model_path),
        "metrics": _shared_forecaster.metrics,
    }


@router.post("/model/train")
def train_thermal_model(
    battery_profile_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Train multi-horizon XGBoost thermal regression models on user's stored sessions."""
    query = select(BatteryTelemetry)
    if battery_profile_id:
        profile = _resolve_profile(db, current_user, battery_profile_id)
        if profile:
            query = query.where(BatteryTelemetry.battery_profile_id == profile.id)

    rows = list(db.scalars(query.order_by(BatteryTelemetry.timestamp.asc()).limit(5000)).all())
    records = [_row_to_dict(r) for r in rows]

    try:
        metrics = _shared_forecaster.train(records)
        hivemq_manager.reload_forecaster()
        return {"status": "trained", "metrics": metrics}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/model/evaluation")
def get_model_evaluation(_current_user: User = Depends(get_current_user)) -> Dict[str, Any]:
    """Return chronological test MAE, RMSE, R², and persistence baseline comparisons."""
    _shared_forecaster.load_if_exists()
    if not _shared_forecaster.is_trained:
        return {
            "is_trained": False,
            "message": "Model has not been trained yet. Upload historical sessions with battery temperature data and click Train Model.",
            "metrics": None,
        }
    return {"is_trained": True, "metrics": _shared_forecaster.metrics}
