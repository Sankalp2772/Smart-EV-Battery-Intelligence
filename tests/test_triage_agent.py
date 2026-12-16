"""Automated tests for Autonomous Pit-Crew Thermal Triage Agent (LangGraph + HITL)."""

from datetime import datetime, timedelta, timezone

from backend.app.models.buggy import BatteryTelemetry, ThermalAlert


def _auth_headers(client, email="triage@test.dev", password="Password123!"):
    res = client.post(
        "/api/auth/register",
        json={"email": email, "password": password, "full_name": "Triage Engineer"},
    )
    if res.status_code == 409:
        res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code in (200, 201)
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _create_profile(client, headers, name="Baja 16S Triage Pack"):
    res = client.post(
        "/api/batteries",
        json={
            "name": name,
            "chemistry": "LiFePO4",
            "series_count": 16,
            "parallel_count": 1,
            "nominal_cell_voltage": 3.2,
            "max_cell_voltage": 3.65,
            "min_cell_voltage": 2.5,
            "nominal_voltage": 51.2,
            "max_pack_voltage": 58.4,
            "nominal_capacity": 100.0,
            "total_energy_kwh": 5.12,
            "electrical_limits": {
                "max_continuous_discharge_a": 100.0,
                "max_peak_discharge_a": 160.0,
                "max_charge_current_a": 50.0,
                "max_discharge_power_kw": 8.0,
            },
            "thermal_limits": {
                "max_cell_temp_c": 60.0,
                "warning_temp_c": 45.0,
                "critical_temp_c": 55.0,
                "max_sensor_delta_c": 6.0,
                "sensor_count": 2,
                "sensor_locations": ["front", "rear"],
                "ambient_sensor_available": True,
            },
            "cooling_configuration": {"cooling_type": "forced_air"},
        },
        headers=headers,
    )
    assert res.status_code == 201
    return res.json()


def test_triage_electrical_heating_and_hitl_approval(client, db_session):
    headers = _auth_headers(client, email="triage_heat@test.dev")
    profile = _create_profile(client, headers)

    # Trigger high current & high temp via live simulator endpoint (creates predictive/immediate alert + auto-triage)
    sim = client.post(
        "/api/mqtt/test",
        json={
            "simulate_messages": True,
            "battery_profile_id": profile["id"],
            "include_battery_temp": True,
            "voltage": 50.2,
            "current": 112.0,
            "battery_temp": 47.0,
            "motor_temp": 65.0,
            "ctrl_temp": 52.0,
            "soc": 64.0,
            "speed": 35.0,
            "rpm": 2600.0,
        },
        headers=headers,
    )
    assert sim.status_code == 200

    runs_res = client.get(f"/api/agent/runs?battery_profile_id={profile['id']}", headers=headers)
    assert runs_res.status_code == 200
    items = runs_res.json()["items"]
    assert len(items) >= 1
    run = items[0]
    assert run["status"] == "awaiting_approval"
    assert run["root_cause"] == "electrical_heating"
    assert len(run["tool_trace_json"]) == 6
    assert len(run["what_if_matrix_json"]) >= 2
    assert run["proposed_action_json"]["requires_human_approval"] is True

    # Approve via HITL checkpoint and verify linked alerts become acknowledged
    approve_res = client.post(
        f"/api/agent/runs/{run['id']}/approve",
        json={"note": "Verified on pit wall; derating to safe cap.", "acknowledge_linked_alerts": True},
        headers=headers,
    )
    assert approve_res.status_code == 200
    approved = approve_res.json()
    assert approved["status"] == "approved"
    assert approved["reviewed_by"] == "triage_heat@test.dev"
    assert len(approved["tool_trace_json"]) == 7

    alerts_res = client.get(f"/api/alerts?battery_profile_id={profile['id']}&unacknowledged_only=true", headers=headers)
    assert alerts_res.status_code == 200
    assert alerts_res.json()["unacknowledged"] == 0


def test_triage_sensor_fault_detection_and_rejection(client, db_session):
    headers = _auth_headers(client, email="triage_sensor@test.dev")
    profile = _create_profile(client, headers)

    now = datetime.now(timezone.utc)
    db_session.add(
        BatteryTelemetry(
            battery_profile_id=profile["id"],
            timestamp=now - timedelta(seconds=10),
            voltage=51.8,
            current=28.0,
            power=1.45,
            soc=82.0,
            battery_temperatures={"battery_temp_1": 31.5, "battery_temp_2": 46.2},
            ambient_temperature=26.0,
            speed=28.0,
            source="mqtt",
        )
    )
    alert = ThermalAlert(
        battery_profile_id=profile["id"],
        timestamp=now,
        severity="warning",
        alert_type="excessive_sensor_delta",
        trigger_condition="Battery sensor spread 14.7°C exceeds 6.0°C limit.",
        actual_temperature=46.2,
        recommendation="Inspect sensor wiring and cooling airflow.",
        acknowledged=False,
    )
    db_session.add(alert)
    db_session.commit()
    db_session.refresh(alert)

    trig = client.post(
        "/api/agent/triage",
        json={"battery_profile_id": profile["id"], "alert_id": alert.id, "window_minutes": 15},
        headers=headers,
    )
    assert trig.status_code == 201
    run = trig.json()
    assert run["root_cause"] == "sensor_fault"
    assert run["status"] == "awaiting_approval"
    assert alert.id in run["alert_ids_json"]

    # Rejecting must leave linked alert unacknowledged
    rej = client.post(
        f"/api/agent/runs/{run['id']}/reject",
        json={"note": "Keeping alert active until pit inspection."},
        headers=headers,
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "rejected"

    alerts_res = client.get(f"/api/alerts?battery_profile_id={profile['id']}&unacknowledged_only=true", headers=headers)
    assert alerts_res.json()["unacknowledged"] == 1
