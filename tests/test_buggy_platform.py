"""Comprehensive automated test suite for Electric Buggy Battery Thermal Intelligence (Section 17)."""

from datetime import datetime, timedelta, timezone
import io
import pandas as pd

from backend.app.mqtt.hivemq_manager import HiveMQTelemetryManager
from backend.app.prediction.thermal_engine import XGBoostThermalForecaster
from backend.app.thermal.current_recommender import recommend_safe_discharge_current


def _auth_headers(client, email="buggy@test.dev", password="Password123!"):
    res = client.post(
        "/api/auth/register",
        json={"email": email, "password": password, "full_name": "Test Engineer"},
    )
    if res.status_code == 409:
        res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code in (200, 201)
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _create_battery_profile(client, headers, name="Baja 16S LFP"):
    payload = {
        "name": name,
        "chemistry": "LiFePO4",
        "cell_manufacturer": "CATL",
        "cell_model": "LFP-100",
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
            "max_continuous_discharge_a": 120.0,
            "max_peak_discharge_a": 180.0,
            "max_charge_current_a": 50.0,
            "max_discharge_power_kw": 8.0,
        },
        "thermal_limits": {
            "max_cell_temp_c": 60.0,
            "warning_temp_c": 45.0,
            "critical_temp_c": 55.0,
            "max_sensor_delta_c": 6.0,
            "sensor_count": 2,
            "sensor_locations": ["pack_front", "pack_rear"],
            "ambient_sensor_available": True,
        },
        "cooling_configuration": {"cooling_type": "forced_air"},
        "bms_configuration": {"manufacturer": "Daly", "model": "Smart-16S", "bms_temp_limit_c": 60.0},
    }
    res = client.post("/api/batteries", json=payload, headers=headers)
    assert res.status_code == 201
    return res.json()


def test_auth_lifecycle_and_route_protection(client):
    """Test registration, login, /me, forgot/reset password, and unauthorized guard."""
    unauth = client.get("/api/batteries")
    assert unauth.status_code == 401

    headers = _auth_headers(client, email="authflow@test.dev")
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "authflow@test.dev"

    fp = client.post("/api/auth/forgot-password", json={"email": "authflow@test.dev"})
    assert fp.status_code == 200
    token_preview = fp.json()["reset_token_preview"]

    rp = client.post(
        "/api/auth/reset-password",
        json={
            "email": "authflow@test.dev",
            "reset_token": token_preview,
            "new_password": "NewPassword456!",
        },
    )
    assert rp.status_code == 200

    relogin = client.post(
        "/api/auth/login",
        json={"email": "authflow@test.dev", "password": "NewPassword456!"},
    )
    assert relogin.status_code == 200


def test_battery_profile_crud_and_validation(client):
    """Test full battery configuration CRUD and invalid cell voltage rejection."""
    headers = _auth_headers(client, email="batt@test.dev")
    created = _create_battery_profile(client, headers)
    bid = created["id"]

    listed = client.get("/api/batteries", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    updated = client.put(f"/api/batteries/{bid}", json={"name": "Baja Updated"}, headers=headers)
    assert updated.status_code == 200
    assert updated.json()["name"] == "Baja Updated"

    bad = client.post(
        "/api/batteries",
        json={**created, "min_cell_voltage": 4.0, "nominal_cell_voltage": 3.2},
        headers=headers,
    )
    assert bad.status_code == 422

    deleted = client.delete(f"/api/batteries/{bid}", headers=headers)
    assert deleted.status_code == 204


def test_mqtt_bajacar_topic_parsing_and_missing_temp_guard():
    """Verify bajacar/motor/# parsing, invalid numeric rejection, unmapped topic logging, and sensor separation."""
    mgr = HiveMQTelemetryManager()
    assert mgr.process_message("bajacar/motor/voltage", "51.6", persist_immediately=False)["accepted"] is True
    assert mgr.process_message("bajacar/motor/current", "62.5", persist_immediately=False)["accepted"] is True
    assert mgr.process_message("bajacar/motor/motor_temp", "68.0", persist_immediately=False)["accepted"] is True
    assert mgr.process_message("bajacar/motor/status", "DRIVE", persist_immediately=False)["accepted"] is True

    # Invalid numeric must NOT overwrite valid voltage
    bad = mgr.process_message("bajacar/motor/voltage", "NaN_ERR", persist_immediately=False)
    assert bad["accepted"] is False
    assert mgr.get_status()["latest_data"]["voltage"] == 51.6

    # Unmapped topic logged
    unmapped = mgr.process_message("bajacar/motor/unknown_xyz", "123", persist_immediately=False)
    assert unmapped["accepted"] is False
    assert "bajacar/motor/unknown_xyz" in mgr.get_status()["unmapped_topics"]

    # motor_temp must NOT populate battery_temp_available
    assert mgr.get_status()["battery_temp_available"] is False

    # Configurable battery temperature mapping populates battery_temperatures
    res_temp = mgr.process_message("bajacar/motor/battery_temp_1", "36.4", persist_immediately=False)
    assert res_temp["accepted"] is True
    st = mgr.get_status()
    assert st["battery_temp_available"] is True
    assert st["latest_data"]["battery_temperatures"]["battery_temp_1"] == 36.4


def test_mqtt_e2e_simulated_stream_alerts_and_predictions(client):
    """End-to-end test: configure MQTT, inject simulated bajacar/motor/# frames, verify alerts & safe current."""
    headers = _auth_headers(client, email="mqtte2e@test.dev")
    prof = _create_battery_profile(client, headers)

    # First inject WITHOUT battery temp -> prediction unavailable + missing_temp_sensor alert
    res_no_temp = client.post(
        "/api/mqtt/test",
        json={
            "simulate_messages": True,
            "battery_profile_id": prof["id"],
            "include_battery_temp": False,
            "voltage": 51.0,
            "current": 95.0,
            "motor_temp": 65.0,
        },
        headers=headers,
    )
    assert res_no_temp.status_code == 200

    pred_unavail = client.get(f"/api/predictions/latest?battery_profile_id={prof['id']}", headers=headers)
    assert pred_unavail.status_code == 200
    assert pred_unavail.json()["prediction_available"] is False

    # Now inject WITH high battery temp near warning -> prediction available + recommended current + alerts
    res_with_temp = client.post(
        "/api/mqtt/test",
        json={
            "simulate_messages": True,
            "battery_profile_id": prof["id"],
            "include_battery_temp": True,
            "voltage": 50.5,
            "current": 115.0,
            "battery_temp": 44.5,
            "motor_temp": 60.0,
        },
        headers=headers,
    )
    assert res_with_temp.status_code == 200

    pred_ok = client.get(f"/api/predictions/latest?battery_profile_id={prof['id']}", headers=headers)
    assert pred_ok.status_code == 200
    p_data = pred_ok.json()
    assert p_data["prediction_available"] is True
    assert p_data["predicted_10m"] is not None
    assert p_data["predicted_20m"] is not None

    rec_curr = client.get(f"/api/thermal/recommended-current?battery_profile_id={prof['id']}", headers=headers)
    assert rec_curr.status_code == 200
    r_data = rec_curr.json()
    assert r_data["available"] is True
    assert r_data["recommended_max_current_a"] < 115.0

    alerts = client.get(f"/api/alerts?battery_profile_id={prof['id']}", headers=headers)
    assert alerts.status_code == 200
    assert alerts.json()["total"] >= 1
    first_alert_id = alerts.json()["items"][0]["id"]
    ack = client.post(f"/api/alerts/{first_alert_id}/acknowledge", headers=headers)
    assert ack.status_code == 200
    assert ack.json()["acknowledged"] is True


def test_historical_csv_and_excel_upload_and_xgboost_training(client, tmp_path):
    """Test CSV & XLSX upload, aggressiveness score, downloadable report, and XGBoost training."""
    headers = _auth_headers(client, email="hist@test.dev")
    prof = _create_battery_profile(client, headers)

    base = datetime(2026, 12, 10, 9, 0, 0, tzinfo=timezone.utc)
    rows = []
    for i in range(60):
        rows.append(
            {
                "Timestamp": (base + timedelta(seconds=i * 10)).isoformat(),
                "Pack_Voltage": 52.0 - i * 0.02,
                "Pack_Current": 30.0 + (i % 10) * 8.0,
                "Battery_Temp": 28.0 + i * 0.18,
                "SOC": 90.0 - i * 0.3,
                "Speed": 25.0 + (i % 6) * 4.0,
            }
        )
    df = pd.DataFrame(rows)

    # 1. Excel XLSX upload
    xlsx_buf = io.BytesIO()
    df.to_excel(xlsx_buf, index=False, engine="openpyxl")
    xlsx_buf.seek(0)

    up_xlsx = client.post(
        "/api/analysis/upload",
        files={"file": ("buggy_run.xlsx", xlsx_buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        data={"battery_profile_id": prof["id"]},
        headers=headers,
    )
    assert up_xlsx.status_code == 201
    sess_data = up_xlsx.json()
    assert sess_data["file_type"] == "xlsx"
    assert sess_data["row_count"] == 60
    assert 0.0 <= sess_data["aggressiveness_score"] <= 100.0
    assert sess_data["thermal_analysis"]["measured_max_temp_c"] is not None

    # Download markdown report
    rpt = client.get(f"/api/analysis/sessions/{sess_data['session_id']}/report?format=markdown", headers=headers)
    assert rpt.status_code == 200
    assert "Driving Aggressiveness" in rpt.text

    # 2. Train XGBoost on stored rows (chronological train/val/test evaluation)
    forecaster = XGBoostThermalForecaster(model_path=tmp_path / "test_xgb.joblib")
    records_for_train = [
        {
            "timestamp": r["Timestamp"],
            "voltage": r["Pack_Voltage"],
            "current": r["Pack_Current"],
            "battery_temperature": r["Battery_Temp"],
            "soc": r["SOC"],
        }
        for r in rows
    ]
    metrics = forecaster.train(records_for_train, min_rows=40)
    assert "5m" in metrics["horizons"]
    assert "20m" in metrics["horizons"]

    pred = forecaster.predict_horizons(records_for_train[-10:], warning_temp_c=45.0, critical_temp_c=55.0)
    assert pred.prediction_available is True
    assert pred.predicted_20m is not None


def test_safe_current_recommender_bounds():
    """Verify safe current recommendation enforces electrical limits and returns unavailable when temp missing."""
    unavail = recommend_safe_discharge_current(
        current_temp_c=None,
        latest_current_a=80.0,
        ambient_temp_c=25.0,
        latest_voltage_v=51.2,
        electrical_limits={"max_continuous_discharge_a": 100.0, "max_discharge_power_kw": 8.0},
        thermal_limits={"warning_temp_c": 45.0, "critical_temp_c": 55.0},
        thermal_model_params=None,
    )
    assert unavail.available is False

    hot = recommend_safe_discharge_current(
        current_temp_c=44.0,
        latest_current_a=110.0,
        ambient_temp_c=30.0,
        latest_voltage_v=51.2,
        electrical_limits={"max_continuous_discharge_a": 100.0, "max_discharge_power_kw": 8.0},
        thermal_limits={"warning_temp_c": 45.0, "critical_temp_c": 55.0},
        thermal_model_params=None,
        horizon_minutes=10,
    )
    assert hot.available is True
    assert hot.recommended_max_current_a <= 100.0
    assert hot.required_reduction_a > 0.0


def test_preview_and_upload_sparse_parenthetical_csv(client):
    """Regression test matching real CSV logs with unit headers like 'Voltage (V)' and early NaN rows."""
    headers = _auth_headers(client, email="sparse@test.dev")
    prof = _create_battery_profile(client, headers)

    csv_text = (
        "Timestamp,Voltage (V),SOC (%),Temperature (C),Capacity (Ah),Speed (km/h)\n"
        "2026-10-24 6:23:51 PM,,,,90,\n"
        "2026-10-24 6:23:52 PM,,78,,90,\n"
        "2026-10-24 6:23:53 PM,,78,,90,42.51\n"
        "2026-10-24 6:23:54 PM,54.14,78,,90,42.51\n"
        "2026-10-24 6:23:55 PM,54.14,78,33.7,90,42.51\n"
        "2026-10-24 6:23:58 PM,52.80,77,33.8,90,0\n"
    )
    prev = client.post(
        "/api/analysis/preview-columns",
        files={"file": ("concept-green.csv", csv_text.encode("utf-8"), "text/csv")},
        headers=headers,
    )
    assert prev.status_code == 200
    pdata = prev.json()
    assert pdata["detected_mapping"]["timestamp"] == "Timestamp"
    assert pdata["detected_mapping"]["voltage"] == "Voltage (V)"
    assert pdata["detected_mapping"]["soc"] == "SOC (%)"
    assert pdata["detected_mapping"]["battery_temp"] == "Temperature (C)"
    assert pdata["detected_mapping"]["speed"] == "Speed (km/h)"

    up = client.post(
        "/api/analysis/upload",
        files={"file": ("concept-green.csv", csv_text.encode("utf-8"), "text/csv")},
        data={"battery_profile_id": prof["id"]},
        headers=headers,
    )
    assert up.status_code == 201
    assert up.json()["thermal_analysis"]["measured_max_temp_c"] == 33.8

