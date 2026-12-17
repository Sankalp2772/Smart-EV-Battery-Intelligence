"""LangGraph Autonomous Pit-Crew Thermal Triage Workflow with Self-Critique Loop & HITL Gate."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, TypedDict
import httpx
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, StateGraph
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.agents.tools import (
    analyze_root_cause_signals,
    audit_prediction_model_drift,
    fetch_active_alerts,
    fetch_engineer_feedback_memory,
    fetch_latest_prediction_record,
    fetch_telemetry_window,
    make_trace_entry,
    run_what_if_current_sweep,
    self_critique_triage_plan,
)
from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.models.buggy import AgentTriageRun, BatteryProfile, ThermalAlert


class TriageState(TypedDict, total=False):
    thread_id: str
    profile_id: str
    window_minutes: int
    target_alert_id: Optional[str]
    engineer_feedback: Optional[str]
    mqtt_status: Dict[str, Any]
    telemetry_ctx: Dict[str, Any]
    alerts: List[Dict[str, Any]]
    prediction: Optional[Dict[str, Any]]
    drift_audit: Dict[str, Any]
    feedback_memory: List[Dict[str, Any]]
    diagnosis: Dict[str, Any]
    what_if: Dict[str, Any]
    critique: Dict[str, Any]
    iteration: int
    sim_horizon_minutes: int
    sim_uncertainty_c: float
    sim_deep_sweep: bool
    diagnosis_summary: str
    proposed_action: Dict[str, Any]
    llm_mode: str
    trace: List[Dict[str, Any]]


_RUNTIME_RESOURCES: Dict[str, tuple[Session, BatteryProfile]] = {}


def _call_optional_llm_reasoning(prompt: str) -> tuple[Optional[str], str]:
    """Synthesize deep pit-crew reasoning via Groq (LLaMA 3.3), Gemini, or OpenAI when configured."""
    if settings.GROQ_API_KEY.strip():
        try:
            resp = httpx.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {settings.GROQ_API_KEY.strip()}"},
                json={
                    "model": settings.GROQ_MODEL,
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                "You are an EV Battery Thermal Pit-Crew Agent. Synthesize concise engineering "
                                "triage briefs strictly from verified telemetry, drift audit, and physics sweep outputs."
                            ),
                        },
                        {"role": "user", "content": prompt},
                    ],
                    "max_tokens": 280,
                    "temperature": 0.15,
                },
                timeout=10.0,
            )
            if resp.status_code == 200:
                text = (
                    resp.json()
                    .get("choices", [{}])[0]
                    .get("message", {})
                    .get("content", "")
                    .strip()
                )
                if text:
                    return text, f"groq:{settings.GROQ_MODEL}"
        except Exception as exc:
            logger.warning(f"Groq synthesis unavailable, trying next provider: {exc}")

    if settings.GEMINI_API_KEY.strip():
        try:
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{settings.AGENT_LLM_MODEL}:generateContent?key={settings.GEMINI_API_KEY.strip()}"
            )
            resp = httpx.post(
                url,
                json={"contents": [{"parts": [{"text": prompt}]}]},
                timeout=8.0,
            )
            if resp.status_code == 200:
                text = (
                    resp.json()
                    .get("candidates", [{}])[0]
                    .get("content", {})
                    .get("parts", [{}])[0]
                    .get("text", "")
                    .strip()
                )
                if text:
                    return text, f"gemini:{settings.AGENT_LLM_MODEL}"
        except Exception as exc:
            logger.warning(f"Gemini synthesis unavailable, trying next provider: {exc}")

    if settings.OPENAI_API_KEY.strip():
        try:
            resp = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY.strip()}"},
                json={
                    "model": "gpt-4o-mini",
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": 260,
                    "temperature": 0.15,
                },
                timeout=8.0,
            )
            if resp.status_code == 200:
                text = (
                    resp.json()
                    .get("choices", [{}])[0]
                    .get("message", {})
                    .get("content", "")
                    .strip()
                )
                if text:
                    return text, "openai:gpt-4o-mini"
        except Exception as exc:
            logger.warning(f"OpenAI synthesis unavailable, falling back to deterministic reflection: {exc}")

    return None, "deterministic_reflective"


def _build_deterministic_summary(
    profile: BatteryProfile,
    diagnosis: Dict[str, Any],
    alerts: List[Dict[str, Any]],
    what_if: Dict[str, Any],
    drift_audit: Dict[str, Any],
    critique: Dict[str, Any],
    engineer_feedback: Optional[str],
    iteration: int,
) -> str:
    root = diagnosis.get("root_cause", "nominal").replace("_", " ").upper()
    evidence = " ".join(diagnosis.get("evidence") or [])
    alert_note = f" Correlated {len(alerts)} unacknowledged alert(s)." if alerts else " No unacknowledged alerts open."

    rec_note = ""
    rec = (what_if or {}).get("safe_current_recommendation") or {}
    if rec.get("available") and rec.get("recommended_max_current_a") is not None:
        rec_note = (
            f" Advisory: cap continuous discharge at {rec['recommended_max_current_a']} A "
            f"(from {rec.get('current_battery_current_a')} A) to hold {what_if.get('horizon_minutes', 10)}m forecast "
            f"within {rec.get('safety_target_temp_c')}°C (±{what_if.get('uncertainty_margin_c', 1.5)}°C margin)."
        )
    elif what_if and what_if.get("reason"):
        rec_note = f" {what_if['reason']}"

    drift_note = ""
    if drift_audit.get("drift_detected"):
        drift_note = f" Forecast drift check flagged MAE {drift_audit['mae_10m_c']}°C; margin widened."

    loop_note = f" Self-critique refined plan across {iteration + 1} pass(es)." if iteration > 0 else ""
    fb_note = f" Applied engineer instruction: '{engineer_feedback}'." if engineer_feedback else ""

    return f"[{profile.name} | {root}] {evidence}{alert_note}{rec_note}{drift_note}{loop_note}{fb_note}".strip()


def _build_proposed_action(
    diagnosis: Dict[str, Any],
    alerts: List[Dict[str, Any]],
    what_if: Dict[str, Any],
    drift_audit: Dict[str, Any],
    feedback_memory: List[Dict[str, Any]],
    critique: Dict[str, Any],
    engineer_feedback: Optional[str],
    iteration: int,
) -> Dict[str, Any]:
    root = diagnosis.get("root_cause", "nominal")
    rec = (what_if or {}).get("safe_current_recommendation") or {}
    rec_amps = rec.get("recommended_max_current_a") if rec.get("available") else None

    if root == "sensor_fault":
        headline = "Inspect battery thermistor harness & sensor calibration before cutting pack power"
        action_type = "inspect_sensor_and_acknowledge"
    elif root == "electrical_heating":
        headline = (
            f"Adopt advisory max discharge cap of {rec_amps} A ({what_if.get('horizon_minutes', 10)}m horizon) "
            f"and monitor cooling recovery"
            if rec_amps is not None
            else "Reduce buggy throttle demand and allow pack cooldown"
        )
        action_type = "apply_current_cap_advisory"
    elif root == "cooling_bottleneck":
        headline = "Inspect pack cooling airflow/fans; hold moderate discharge speed until slope turns negative"
        action_type = "cooling_check_and_acknowledge"
    elif root == "telemetry_gap":
        headline = "Restore ESP32 HiveMQ uplink or verify battery temperature topic mapping"
        action_type = "restore_telemetry_link"
    else:
        headline = "Pack operating nominally; log check and clear any resolved alerts"
        action_type = "nominal_clearance"

    return {
        "action_type": action_type,
        "headline": headline,
        "recommended_max_current_a": rec_amps,
        "correlated_alert_count": len(alerts),
        "advisory_only": True,
        "requires_human_approval": True,
        "refinement_iterations": iteration + 1,
        "self_critique": critique,
        "model_drift_audit": drift_audit,
        "feedback_memory_count": len(feedback_memory),
        "applied_engineer_feedback": engineer_feedback,
    }


def _node_gather_context(state: TriageState) -> TriageState:
    db, profile = _RUNTIME_RESOURCES[state["thread_id"]]
    trace = list(state.get("trace") or [])

    telemetry_ctx = fetch_telemetry_window(
        db=db,
        profile=profile,
        window_minutes=state.get("window_minutes", 15),
        mqtt_status=state.get("mqtt_status"),
    )
    trace.append(
        make_trace_entry(
            step="1. Gather Telemetry Context",
            tool="fetch_telemetry_window",
            summary=(
                f"Loaded {telemetry_ctx['sample_count']} samples "
                f"(stale={telemetry_ctx['stale_seconds']}s, mqtt={telemetry_ctx['mqtt_state']})."
            ),
            payload={"sample_count": telemetry_ctx["sample_count"], "stale_seconds": telemetry_ctx["stale_seconds"]},
        )
    )

    alerts = fetch_active_alerts(db=db, profile_id=profile.id, target_alert_id=state.get("target_alert_id"))
    trace.append(
        make_trace_entry(
            step="2. Correlate Alerts",
            tool="fetch_active_alerts",
            summary=f"Found {len(alerts)} active alert(s) to correlate.",
            payload={"alert_types": [a["alert_type"] for a in alerts[:6]]},
        )
    )

    prediction = fetch_latest_prediction_record(db=db, profile_id=profile.id)
    drift_audit = audit_prediction_model_drift(db=db, profile_id=profile.id)
    trace.append(
        make_trace_entry(
            step="3. Audit Forecast & Model Drift",
            tool="audit_prediction_model_drift",
            summary=(
                f"Drift audit: {drift_audit['status']} "
                f"(pairs={drift_audit['evaluated_pairs']}, mae_10m={drift_audit['mae_10m_c']}°C)."
            ),
            payload={"prediction": prediction or {}, "drift_audit": drift_audit},
        )
    )

    feedback_memory = fetch_engineer_feedback_memory(db=db, profile_id=profile.id)
    trace.append(
        make_trace_entry(
            step="4. Load Engineer Feedback Memory",
            tool="fetch_engineer_feedback_memory",
            summary=f"Loaded {len(feedback_memory)} prior pit-crew review note(s).",
            payload={"feedback_memory": feedback_memory},
        )
    )

    return {
        "telemetry_ctx": telemetry_ctx,
        "alerts": alerts,
        "prediction": prediction,
        "drift_audit": drift_audit,
        "feedback_memory": feedback_memory,
        "iteration": 0,
        "sim_horizon_minutes": 10,
        "sim_uncertainty_c": 1.5,
        "sim_deep_sweep": False,
        "trace": trace,
    }


def _node_diagnose_and_simulate(state: TriageState) -> TriageState:
    _, profile = _RUNTIME_RESOURCES[state["thread_id"]]
    telemetry_ctx = state["telemetry_ctx"]
    alerts = state["alerts"]
    prediction = state.get("prediction")
    iteration = int(state.get("iteration", 0))
    horizon_min = int(state.get("sim_horizon_minutes", 10))
    margin_c = float(state.get("sim_uncertainty_c", 1.5))
    deep_sweep = bool(state.get("sim_deep_sweep", False))
    trace = list(state.get("trace") or [])

    if iteration == 0:
        diagnosis = analyze_root_cause_signals(
            profile=profile,
            telemetry_ctx=telemetry_ctx,
            alerts=alerts,
            prediction=prediction,
        )
        trace.append(
            make_trace_entry(
                step="5. Root-Cause Signal Analysis",
                tool="analyze_root_cause_signals",
                summary=f"Classified root cause as '{diagnosis['root_cause']}' ({diagnosis['severity']}).",
                payload=diagnosis,
            )
        )
    else:
        diagnosis = state["diagnosis"]

    what_if = run_what_if_current_sweep(
        profile=profile,
        latest=telemetry_ctx.get("latest"),
        horizon_minutes=horizon_min,
        uncertainty_margin_c=margin_c,
        deep_cool_sweep=deep_sweep,
    )
    pass_label = "Initial" if iteration == 0 else f"Refined Pass #{iteration + 1}"
    trace.append(
        make_trace_entry(
            step=f"{'6' if iteration == 0 else '6b'}. What-If Thermal Sweep ({pass_label})",
            tool="run_what_if_current_sweep",
            summary=(
                f"Simulated {len(what_if.get('scenarios') or [])} scenarios "
                f"(horizon={horizon_min}m, margin=±{margin_c}°C, deep_sweep={deep_sweep})."
                if what_if.get("available")
                else str(what_if.get("reason"))
            ),
            payload={"scenarios": what_if.get("scenarios") or []},
        )
    )

    return {"diagnosis": diagnosis, "what_if": what_if, "trace": trace}


def _node_self_critique(state: TriageState) -> TriageState:
    _, profile = _RUNTIME_RESOURCES[state["thread_id"]]
    iteration = int(state.get("iteration", 0))
    trace = list(state.get("trace") or [])

    critique = self_critique_triage_plan(
        profile=profile,
        diagnosis=state["diagnosis"],
        what_if=state["what_if"],
        drift_audit=state.get("drift_audit") or {},
        feedback_memory=state.get("feedback_memory") or [],
        engineer_feedback=state.get("engineer_feedback"),
        iteration=iteration,
    )
    verdict = "REFINEMENT REQUIRED -> looping back" if critique["needs_refinement"] else "VERIFIED"
    trace.append(
        make_trace_entry(
            step=f"7. Self-Critique Verification (Pass #{iteration + 1})",
            tool="self_critique_triage_plan",
            summary=f"Critique verdict: {verdict}. {' '.join(critique.get('issues') or ['All safety checks passed.'])}",
            payload=critique,
        )
    )

    return {
        "critique": critique,
        "iteration": iteration + 1,
        "sim_horizon_minutes": int(critique.get("next_horizon_minutes", 10)),
        "sim_uncertainty_c": float(critique.get("next_uncertainty_margin_c", 1.5)),
        "sim_deep_sweep": bool(critique.get("enable_deep_sweep", False)),
        "trace": trace,
    }


def _route_after_critique(state: TriageState) -> str:
    critique = state.get("critique") or {}
    iteration = int(state.get("iteration", 1))
    if critique.get("needs_refinement") and iteration <= 1:
        return "refine"
    return "finalize"


def _node_synthesize_proposal(state: TriageState) -> TriageState:
    _, profile = _RUNTIME_RESOURCES[state["thread_id"]]
    diagnosis = state["diagnosis"]
    alerts = state["alerts"]
    what_if = state["what_if"]
    drift_audit = state.get("drift_audit") or {}
    feedback_memory = state.get("feedback_memory") or []
    critique = state.get("critique") or {}
    engineer_feedback = state.get("engineer_feedback")
    # iteration was incremented after critique, so completed refinement loops = max(0, iteration - 1)
    refinement_index = max(0, int(state.get("iteration", 1)) - 1)
    trace = list(state.get("trace") or [])

    deterministic_brief = _build_deterministic_summary(
        profile=profile,
        diagnosis=diagnosis,
        alerts=alerts,
        what_if=what_if,
        drift_audit=drift_audit,
        critique=critique,
        engineer_feedback=engineer_feedback,
        iteration=refinement_index,
    )
    prompt = (
        "Synthesize an exact 2-3 sentence EV Battery Pit-Crew Triage brief strictly from these tool outputs "
        "(never invent numbers or alter safety margins):\n"
        f"{deterministic_brief}\n"
        f"Critique issues: {critique.get('issues') or []}\n"
        f"Past engineer notes: {[f.get('review_note') for f in feedback_memory]}\n"
        f"Scenarios: {what_if.get('scenarios') or []}"
    )
    llm_text, llm_mode = _call_optional_llm_reasoning(prompt)
    final_summary = llm_text or deterministic_brief
    proposed_action = _build_proposed_action(
        diagnosis=diagnosis,
        alerts=alerts,
        what_if=what_if,
        drift_audit=drift_audit,
        feedback_memory=feedback_memory,
        critique=critique,
        engineer_feedback=engineer_feedback,
        iteration=refinement_index,
    )

    trace.append(
        make_trace_entry(
            step="8. Synthesize Pit Decision & HITL Gate",
            tool="synthesize_pit_brief",
            summary=f"Prepared '{proposed_action['action_type']}' proposal via {llm_mode}; paused for engineer sign-off.",
            payload=proposed_action,
        )
    )

    return {
        "diagnosis_summary": final_summary,
        "proposed_action": proposed_action,
        "llm_mode": llm_mode,
        "trace": trace,
    }


def _compile_triage_graph():
    builder = StateGraph(TriageState)
    builder.add_node("gather_context", _node_gather_context)
    builder.add_node("diagnose_and_simulate", _node_diagnose_and_simulate)
    builder.add_node("self_critique", _node_self_critique)
    builder.add_node("synthesize_proposal", _node_synthesize_proposal)

    builder.set_entry_point("gather_context")
    builder.add_edge("gather_context", "diagnose_and_simulate")
    builder.add_edge("diagnose_and_simulate", "self_critique")
    builder.add_conditional_edges(
        "self_critique",
        _route_after_critique,
        {
            "refine": "diagnose_and_simulate",
            "finalize": "synthesize_proposal",
        },
    )
    builder.add_edge("synthesize_proposal", END)
    return builder.compile(checkpointer=InMemorySaver())


_TRIAGE_GRAPH = _compile_triage_graph()


def run_pit_crew_triage(
    db: Session,
    profile: BatteryProfile,
    trigger_source: str = "manual",
    user_id: Optional[str] = None,
    target_alert_id: Optional[str] = None,
    window_minutes: int = 15,
    engineer_feedback: Optional[str] = None,
    mqtt_status: Optional[Dict[str, Any]] = None,
    broadcast_ws: bool = True,
) -> AgentTriageRun:
    """Execute the LangGraph reflective triage workflow and persist an awaiting_approval HITL checkpoint."""
    thread_id = f"triage-{profile.id}-{datetime.now(timezone.utc).timestamp()}"
    _RUNTIME_RESOURCES[thread_id] = (db, profile)
    try:
        result = _TRIAGE_GRAPH.invoke(
            {
                "thread_id": thread_id,
                "profile_id": profile.id,
                "window_minutes": window_minutes,
                "target_alert_id": target_alert_id,
                "engineer_feedback": engineer_feedback,
                "mqtt_status": mqtt_status or {},
                "trace": [],
            },
            config={"configurable": {"thread_id": thread_id}},
        )
    finally:
        _RUNTIME_RESOURCES.pop(thread_id, None)

    alerts = result.get("alerts") or []
    diagnosis = result.get("diagnosis") or {}
    what_if = result.get("what_if") or {}

    run = AgentTriageRun(
        user_id=user_id or profile.user_id,
        battery_profile_id=profile.id,
        trigger_source=trigger_source,
        alert_ids_json=[a["id"] for a in alerts],
        status="awaiting_approval",
        root_cause=diagnosis.get("root_cause", "nominal"),
        severity=diagnosis.get("severity", "info"),
        diagnosis_summary=result.get("diagnosis_summary", ""),
        tool_trace_json=result.get("trace") or [],
        what_if_matrix_json=what_if.get("scenarios") or [],
        proposed_action_json=result.get("proposed_action") or {},
        llm_mode=result.get("llm_mode", "deterministic_reflective"),
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    if broadcast_ws:
        try:
            from backend.app.mqtt.hivemq_manager import ws_hub

            ws_hub.broadcast_sync(
                {
                    "type": "agent_triage",
                    "run_id": run.id,
                    "battery_profile_id": run.battery_profile_id,
                    "status": run.status,
                    "root_cause": run.root_cause,
                    "severity": run.severity,
                    "diagnosis_summary": run.diagnosis_summary,
                }
            )
        except Exception as exc:
            logger.debug(f"WebSocket broadcast skipped for triage run: {exc}")

    return run


def maybe_auto_trigger_triage(
    db: Session,
    profile: BatteryProfile,
    created_alerts: List[ThermalAlert],
    mqtt_status: Optional[Dict[str, Any]] = None,
) -> Optional[AgentTriageRun]:
    """Automatically spawn a triage run on warning/critical alerts respecting cooldown."""
    if not settings.AGENT_AUTO_TRIAGE_ENABLED or not created_alerts:
        return None

    actionable = [
        a for a in created_alerts
        if a.severity in ("warning", "critical")
        or a.alert_type in ("excessive_sensor_delta", "rapid_temp_rise", "predictive_warning", "predictive_critical")
    ]
    if not actionable:
        return None

    cutoff = datetime.now(timezone.utc) - timedelta(seconds=settings.AGENT_TRIAGE_COOLDOWN_SECONDS)
    recent_open = db.scalar(
        select(AgentTriageRun).where(
            AgentTriageRun.battery_profile_id == profile.id,
            AgentTriageRun.status == "awaiting_approval",
            AgentTriageRun.created_at >= cutoff,
        )
    )
    if recent_open:
        return None

    return run_pit_crew_triage(
        db=db,
        profile=profile,
        trigger_source="alert",
        user_id=profile.user_id,
        target_alert_id=actionable[0].id,
        window_minutes=15,
        mqtt_status=mqtt_status,
        broadcast_ws=True,
    )


def approve_triage_run(
    db: Session,
    run: AgentTriageRun,
    reviewer_email: str,
    note: Optional[str] = None,
    acknowledge_linked_alerts: bool = True,
) -> AgentTriageRun:
    """HITL approval: mark run approved and optionally acknowledge correlated alerts."""
    now = datetime.now(timezone.utc)
    run.status = "approved"
    run.reviewed_by = reviewer_email
    run.review_note = note or "Approved by engineer in Pit-Crew Triage."

    if acknowledge_linked_alerts and run.alert_ids_json:
        linked = list(
            db.scalars(select(ThermalAlert).where(ThermalAlert.id.in_(run.alert_ids_json))).all()
        )
        for alert in linked:
            if not alert.acknowledged:
                alert.acknowledged = True
                alert.acknowledged_at = now

    trace = list(run.tool_trace_json or [])
    trace.append(
        make_trace_entry(
            step="9. HITL Engineer Decision",
            tool="approve_triage_run",
            summary=f"Approved by {reviewer_email} (acknowledged_alerts={acknowledge_linked_alerts}).",
            payload={"note": run.review_note},
        )
    )
    run.tool_trace_json = trace
    run.updated_at = now
    db.commit()
    db.refresh(run)
    return run


def reject_triage_run(
    db: Session,
    run: AgentTriageRun,
    reviewer_email: str,
    note: Optional[str] = None,
) -> AgentTriageRun:
    """HITL rejection: keep linked alerts untouched and log engineer override."""
    now = datetime.now(timezone.utc)
    run.status = "rejected"
    run.reviewed_by = reviewer_email
    run.review_note = note or "Rejected / overridden by engineer."

    trace = list(run.tool_trace_json or [])
    trace.append(
        make_trace_entry(
            step="9. HITL Engineer Decision",
            tool="reject_triage_run",
            summary=f"Rejected by {reviewer_email}; linked alerts left active.",
            payload={"note": run.review_note},
        )
    )
    run.tool_trace_json = trace
    run.updated_at = now
    db.commit()
    db.refresh(run)
    return run


def rerun_triage_with_feedback(
    db: Session,
    prior_run: AgentTriageRun,
    profile: BatteryProfile,
    reviewer_email: str,
    feedback: str,
    window_minutes: int = 15,
    mqtt_status: Optional[Dict[str, Any]] = None,
) -> AgentTriageRun:
    """Log engineer feedback against the prior run and launch a feedback-conditioned triage pass."""
    if prior_run.status == "awaiting_approval":
        reject_triage_run(db=db, run=prior_run, reviewer_email=reviewer_email, note=feedback)

    target_alert = prior_run.alert_ids_json[0] if prior_run.alert_ids_json else None
    return run_pit_crew_triage(
        db=db,
        profile=profile,
        trigger_source="feedback_rerun",
        user_id=prior_run.user_id,
        target_alert_id=target_alert,
        window_minutes=window_minutes,
        engineer_feedback=feedback,
        mqtt_status=mqtt_status,
        broadcast_ws=True,
    )
