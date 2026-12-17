"""Autonomous Pit-Crew Thermal Triage Agent REST API (/api/agent)."""

from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.agents.triage_graph import (
    approve_triage_run,
    reject_triage_run,
    rerun_triage_with_feedback,
    run_pit_crew_triage,
)
from backend.app.core.security import get_current_user
from backend.app.db.session import get_db
from backend.app.models.buggy import AgentTriageRun, BatteryProfile, User
from backend.app.mqtt.hivemq_manager import hivemq_manager
from backend.app.schemas.buggy import (
    AgentDecisionRequest,
    AgentRerunFeedbackRequest,
    AgentTriageRunOut,
    AgentTriageTriggerRequest,
)

router = APIRouter()


def _resolve_user_profile(
    db: Session,
    user: User,
    battery_profile_id: Optional[str],
) -> BatteryProfile:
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

    prof = db.scalar(
        select(BatteryProfile)
        .where(BatteryProfile.user_id == user.id)
        .order_by(BatteryProfile.updated_at.desc())
    )
    if not prof:
        raise HTTPException(status_code=404, detail="Configure a battery profile before running Pit-Crew Triage.")
    return prof


@router.post("/triage", response_model=AgentTriageRunOut, status_code=status.HTTP_201_CREATED)
def trigger_triage(
    payload: AgentTriageTriggerRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AgentTriageRunOut:
    """Trigger the LangGraph Pit-Crew Thermal Triage Agent for the active pack or alert."""
    profile = _resolve_user_profile(db, current_user, payload.battery_profile_id)
    run = run_pit_crew_triage(
        db=db,
        profile=profile,
        trigger_source="alert" if payload.alert_id else "manual",
        user_id=current_user.id,
        target_alert_id=payload.alert_id,
        window_minutes=payload.window_minutes,
        engineer_feedback=payload.engineer_feedback,
        mqtt_status=hivemq_manager.get_status(),
        broadcast_ws=True,
    )
    return AgentTriageRunOut.model_validate(run)


@router.get("/runs")
def list_triage_runs(
    battery_profile_id: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    limit: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dict[str, object]:
    """Return Pit-Crew triage run history and count of pending HITL approvals."""
    profile_ids = list(
        db.scalars(select(BatteryProfile.id).where(BatteryProfile.user_id == current_user.id)).all()
    )
    if not profile_ids:
        return {"pending_approvals": 0, "items": []}

    query = select(AgentTriageRun).where(AgentTriageRun.battery_profile_id.in_(profile_ids))
    if battery_profile_id:
        if battery_profile_id not in profile_ids:
            raise HTTPException(status_code=404, detail="Battery profile not found.")
        query = query.where(AgentTriageRun.battery_profile_id == battery_profile_id)
    if status_filter:
        query = query.where(AgentTriageRun.status == status_filter)

    rows = list(db.scalars(query.order_by(AgentTriageRun.created_at.desc()).limit(limit)).all())
    pending = sum(1 for r in rows if r.status == "awaiting_approval")
    return {
        "pending_approvals": pending,
        "items": [AgentTriageRunOut.model_validate(r).model_dump() for r in rows],
    }


def _get_owned_run(db: Session, run_id: str, user: User) -> AgentTriageRun:
    run = db.scalar(select(AgentTriageRun).where(AgentTriageRun.id == run_id))
    if not run:
        raise HTTPException(status_code=404, detail="Agent triage run not found.")
    prof = db.scalar(
        select(BatteryProfile).where(
            BatteryProfile.id == run.battery_profile_id,
            BatteryProfile.user_id == user.id,
        )
    )
    if run.user_id != user.id and prof is None:
        raise HTTPException(status_code=403, detail="Not authorized to review this triage run.")
    return run


@router.post("/runs/{run_id}/approve", response_model=AgentTriageRunOut)
def approve_run(
    run_id: str,
    payload: AgentDecisionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AgentTriageRunOut:
    """Approve the agent's proposal (HITL gate) and optionally acknowledge correlated alerts."""
    run = _get_owned_run(db, run_id, current_user)
    if run.status != "awaiting_approval":
        raise HTTPException(status_code=400, detail=f"Triage run already finalized as '{run.status}'.")
    updated = approve_triage_run(
        db=db,
        run=run,
        reviewer_email=current_user.email,
        note=payload.note,
        acknowledge_linked_alerts=payload.acknowledge_linked_alerts,
    )
    return AgentTriageRunOut.model_validate(updated)


@router.post("/runs/{run_id}/reject", response_model=AgentTriageRunOut)
def reject_run(
    run_id: str,
    payload: AgentDecisionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AgentTriageRunOut:
    """Reject/override the agent's proposal while leaving linked alerts active."""
    run = _get_owned_run(db, run_id, current_user)
    if run.status != "awaiting_approval":
        raise HTTPException(status_code=400, detail=f"Triage run already finalized as '{run.status}'.")
    updated = reject_triage_run(
        db=db,
        run=run,
        reviewer_email=current_user.email,
        note=payload.note,
    )
    return AgentTriageRunOut.model_validate(updated)


@router.post("/runs/{run_id}/rerun-with-feedback", response_model=AgentTriageRunOut, status_code=status.HTTP_201_CREATED)
def rerun_with_feedback(
    run_id: str,
    payload: AgentRerunFeedbackRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AgentTriageRunOut:
    """Record engineer feedback on prior run and trigger a feedback-adapted LangGraph triage pass."""
    prior = _get_owned_run(db, run_id, current_user)
    profile = _resolve_user_profile(db, current_user, prior.battery_profile_id)
    new_run = rerun_triage_with_feedback(
        db=db,
        prior_run=prior,
        profile=profile,
        reviewer_email=current_user.email,
        feedback=payload.feedback.strip(),
        window_minutes=payload.window_minutes,
        mqtt_status=hivemq_manager.get_status(),
    )
    return AgentTriageRunOut.model_validate(new_run)
