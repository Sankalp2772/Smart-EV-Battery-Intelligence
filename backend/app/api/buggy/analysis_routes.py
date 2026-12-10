"""Historical CSV / XLS / XLSX Upload, Column Mapping, Analysis & Report Endpoints (/api/analysis)."""

import json
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.analysis.historical_analyzer import (
    analyze_historical_dataframe,
    detect_column_mapping,
    load_tabular_file,
    preview_dataframe_rows,
)
from backend.app.core.config import settings
from backend.app.core.security import get_current_user
from backend.app.db.session import get_db
from backend.app.models.buggy import (
    AnalysisResult,
    BatteryProfile,
    BatteryTelemetry,
    UploadedSession,
    User,
)

router = APIRouter()


def _validate_upload(file: UploadFile, content: bytes) -> None:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Uploaded file must have a filename.")
    lower = file.filename.lower()
    if not (lower.endswith(".csv") or lower.endswith(".xls") or lower.endswith(".xlsx")):
        raise HTTPException(status_code=400, detail="Only .csv, .xls, and .xlsx files are supported.")
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(content) > max_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.MAX_UPLOAD_SIZE_MB} MB limit.")


@router.post("/preview-columns")
async def preview_columns(
    file: UploadFile = File(...),
    _current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Detect columns and return sample preview rows for interactive column mapping."""
    content = await file.read()
    _validate_upload(file, content)
    try:
        df = load_tabular_file(content, file.filename or "upload.csv")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to parse tabular file: {exc}") from exc

    detected, unmapped = detect_column_mapping([str(c) for c in df.columns])
    return {
        "filename": file.filename,
        "row_count": int(len(df)),
        "columns": [str(c) for c in df.columns],
        "detected_mapping": detected,
        "unmapped_columns": unmapped,
        "preview_rows": preview_dataframe_rows(df, limit=5),
    }


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_and_analyze_session(
    file: UploadFile = File(...),
    battery_profile_id: Optional[str] = Form(None),
    column_mapping: Optional[str] = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Upload CSV/XLS/XLSX log, clean/validate, compute full metrics, and store session."""
    content = await file.read()
    _validate_upload(file, content)

    parsed_mapping: Optional[Dict[str, str]] = None
    if column_mapping:
        try:
            parsed_mapping = json.loads(column_mapping)
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=400, detail="Invalid JSON in column_mapping.") from exc

    profile: Optional[BatteryProfile] = None
    if battery_profile_id:
        profile = db.scalar(
            select(BatteryProfile).where(
                BatteryProfile.id == battery_profile_id,
                BatteryProfile.user_id == current_user.id,
            )
        )
        if not profile:
            raise HTTPException(status_code=404, detail="Battery profile not found.")

    try:
        df_raw = load_tabular_file(content, file.filename or "upload.csv")
        therm = (profile.thermal_limits if profile else {}) or {}
        elec = (profile.electrical_limits if profile else {}) or {}
        normalized_rows, metrics, agg_score, agg_details, thermal_analysis, recs = analyze_historical_dataframe(
            df_raw=df_raw,
            column_mapping=parsed_mapping,
            warning_temp_c=float(therm.get("warning_temp_c") or 45.0),
            critical_temp_c=float(therm.get("critical_temp_c") or 55.0),
            nominal_capacity_ah=profile.nominal_capacity if profile else None,
            max_continuous_a=elec.get("max_continuous_discharge_a"),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {exc}") from exc

    ext = (file.filename or "csv").split(".")[-1].lower()
    session_row = UploadedSession(
        user_id=current_user.id,
        battery_profile_id=profile.id if profile else None,
        filename=file.filename or "upload.csv",
        file_type=ext,
        row_count=len(normalized_rows),
        start_time=normalized_rows[0]["timestamp"],
        end_time=normalized_rows[-1]["timestamp"],
        status="analyzed",
        column_mapping=metrics["data_quality"]["applied_mapping"],
    )
    db.add(session_row)
    db.flush()

    telemetry_objs = [
        BatteryTelemetry(
            battery_profile_id=profile.id if profile else None,
            session_id=session_row.id,
            timestamp=r["timestamp"],
            voltage=r["voltage"],
            current=r["current"],
            power=r["power"],
            soc=r["soc"],
            battery_temperatures=r["battery_temperatures"],
            ambient_temperature=r["ambient_temperature"],
            motor_temperature=r["motor_temperature"],
            controller_temperature=r["controller_temperature"],
            speed=r["speed"],
            rpm=r["rpm"],
            source="upload",
        )
        for r in normalized_rows
    ]
    db.bulk_save_objects(telemetry_objs)

    analysis_row = AnalysisResult(
        uploaded_session_id=session_row.id,
        metrics=metrics,
        aggressiveness_score=agg_score,
        aggressiveness_details=agg_details,
        thermal_analysis=thermal_analysis,
        recommendations=recs,
    )
    db.add(analysis_row)
    db.commit()

    return {
        "session_id": session_row.id,
        "filename": session_row.filename,
        "file_type": session_row.file_type,
        "row_count": session_row.row_count,
        "battery_profile_id": session_row.battery_profile_id,
        "metrics": metrics,
        "aggressiveness_score": agg_score,
        "aggressiveness_details": agg_details,
        "thermal_analysis": thermal_analysis,
        "recommendations": recs,
    }


@router.get("/sessions")
def list_sessions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    """List user's uploaded historical analysis sessions."""
    sessions = db.scalars(
        select(UploadedSession)
        .where(UploadedSession.user_id == current_user.id)
        .order_by(UploadedSession.created_at.desc())
    ).all()

    results = []
    for s in sessions:
        ar = db.scalar(select(AnalysisResult).where(AnalysisResult.uploaded_session_id == s.id))
        results.append(
            {
                "id": s.id,
                "filename": s.filename,
                "file_type": s.file_type,
                "row_count": s.row_count,
                "battery_profile_id": s.battery_profile_id,
                "start_time": s.start_time.isoformat() if s.start_time else None,
                "end_time": s.end_time.isoformat() if s.end_time else None,
                "status": s.status,
                "created_at": s.created_at.isoformat(),
                "aggressiveness_score": ar.aggressiveness_score if ar else None,
                "max_temp_c": (ar.thermal_analysis or {}).get("measured_max_temp_c") if ar else None,
            }
        )
    return results


@router.get("/sessions/{session_id}")
def get_session_detail(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Retrieve complete session metrics, thermal analysis, aggressiveness, and time-series points."""
    sess = db.scalar(
        select(UploadedSession).where(
            UploadedSession.id == session_id,
            UploadedSession.user_id == current_user.id,
        )
    )
    if not sess:
        raise HTTPException(status_code=404, detail="Historical session not found.")

    ar = db.scalar(select(AnalysisResult).where(AnalysisResult.uploaded_session_id == sess.id))
    rows = db.scalars(
        select(BatteryTelemetry)
        .where(BatteryTelemetry.session_id == sess.id)
        .order_by(BatteryTelemetry.timestamp.asc())
        .limit(1000)
    ).all()

    telemetry_points = [
        {
            "timestamp": r.timestamp.isoformat(),
            "voltage": r.voltage,
            "current": r.current,
            "power": r.power,
            "soc": r.soc,
            "battery_temperatures": r.battery_temperatures,
            "max_battery_temp": max(r.battery_temperatures.values()) if r.battery_temperatures else None,
            "ambient_temperature": r.ambient_temperature,
            "motor_temperature": r.motor_temperature,
            "controller_temperature": r.controller_temperature,
            "speed": r.speed,
            "rpm": r.rpm,
        }
        for r in rows
    ]

    return {
        "session": {
            "id": sess.id,
            "filename": sess.filename,
            "file_type": sess.file_type,
            "row_count": sess.row_count,
            "battery_profile_id": sess.battery_profile_id,
            "start_time": sess.start_time.isoformat() if sess.start_time else None,
            "end_time": sess.end_time.isoformat() if sess.end_time else None,
            "column_mapping": sess.column_mapping,
        },
        "analysis": {
            "metrics": ar.metrics if ar else {},
            "aggressiveness_score": ar.aggressiveness_score if ar else 0.0,
            "aggressiveness_details": ar.aggressiveness_details if ar else {},
            "thermal_analysis": ar.thermal_analysis if ar else {},
            "recommendations": ar.recommendations if ar else {},
        },
        "telemetry": telemetry_points,
    }


@router.get("/sessions/{session_id}/report")
def download_session_report(
    session_id: str,
    format: str = Query("markdown", pattern="^(markdown|json)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generate downloadable historical analysis report (Markdown or JSON)."""
    detail = get_session_detail(session_id=session_id, db=db, current_user=current_user)
    sess = detail["session"]
    an = detail["analysis"]

    if format == "json":
        return detail

    elec = an["metrics"].get("electrical", {})
    therm = an["thermal_analysis"]
    agg = an["aggressiveness_details"]
    recs = an["recommendations"]

    md = f"""# Electric Buggy Battery Session Report
- **Session ID:** {sess['id']}
- **Filename:** {sess['filename']} ({sess['row_count']} cleaned rows)
- **Window:** {sess['start_time']} to {sess['end_time']}
- **Duration:** {an['metrics'].get('session_duration_seconds', 0)} s

## 1. Electrical Performance
- Avg / Min / Max Voltage: {elec.get('measured_avg_voltage_v')} V / {elec.get('measured_min_voltage_v')} V / {elec.get('measured_max_voltage_v')} V
- Avg / Peak Current: {elec.get('measured_avg_current_a')} A / {elec.get('measured_peak_current_a')} A
- Avg / Peak Power ({elec.get('power_source')}): {elec.get('avg_power_kw')} kW / {elec.get('peak_power_kw')} kW
- Total Energy Consumed (Calculated): {elec.get('calculated_total_energy_kwh')} kWh ({elec.get('calculated_discharge_ah')} Ah)

## 2. Thermal Analysis ({therm.get('temperature_data_status')})
- Recorded Max Temperature: {therm.get('measured_max_temp_c')} °C
- Average / Min Temperature: {therm.get('measured_avg_temp_c')} °C / {therm.get('measured_min_temp_c')} °C
- Temperature Rise / Rate: {therm.get('calculated_temp_rise_c')} °C ({therm.get('calculated_rise_rate_c_per_min')} °C/min)
- Time Above Warning / Critical: {therm.get('duration_above_warning_seconds')} s / {therm.get('duration_above_critical_seconds')} s
- Thermal Stress Index: {therm.get('thermal_stress_index')}

## 3. Driving Aggressiveness
- Score: **{an['aggressiveness_score']} / 100** ({agg.get('classification')})
- Factors: {json.dumps(agg.get('factors', {}))}

## 4. Risk & Recommendations
- Thermal Risk: **{recs.get('thermal_risk')}**
- Notes: {'; '.join(recs.get('notes', []))}
"""
    return PlainTextResponse(
        content=md,
        media_type="text/markdown",
        headers={"Content-Disposition": f'attachment; filename="battery_report_{session_id[:8]}.md"'},
    )
