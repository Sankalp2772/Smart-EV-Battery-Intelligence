"""Comprehensive End-to-End Live Workflow Verification Script.

Tests all ingestion, query, and analytics endpoints against the running
FastAPI backend and PostgreSQL database.
"""

import sys
from datetime import datetime, timezone
import httpx

BASE_URL = "http://127.0.0.1:8000"
API_V1 = f"{BASE_URL}/api/v1"
VEHICLE_ID = "SIM-EV-001"


def run_checks():
    client = httpx.Client(timeout=10.0)
    passed_checks = 0
    total_checks = 0

    def check(name, success, details=""):
        nonlocal passed_checks, total_checks
        total_checks += 1
        status_str = "[PASS]" if success else "[FAIL]"
        print(f"  {status_str} Check {total_checks}: {name}")
        if details:
            print(f"         Details: {details}")
        if success:
            passed_checks += 1
        return success

    print("\n========================================================")
    print("  STAGE 5: LIVE END-TO-END WORKFLOW VERIFICATION        ")
    print("========================================================")

    # 1. Root & Health Check
    r = client.get(f"{BASE_URL}/health")
    db_conn = r.json().get("database", {}).get("status") == "connected"
    db_type = r.json().get("database", {}).get("database_type")
    check("Health Check reports connected PostgreSQL", r.status_code == 200 and db_conn, f"Status={r.status_code}, DB={db_type}")

    # 2. Edge Case: Empty vehicle query
    r = client.get(f"{API_V1}/telemetry/latest?vehicle_id=NON-EXISTENT-EV-999")
    check("Latest telemetry on empty vehicle returns 404", r.status_code == 404, f"Status={r.status_code}")

    r = client.get(f"{API_V1}/analytics/remaining-range?vehicle_id=NON-EXISTENT-EV-999")
    check("Range estimation on empty vehicle returns is_available=False", r.status_code == 200 and r.json().get("is_available") is False, f"is_available={r.json().get('is_available')}")

    # 3. Edge Case: Reject invalid telemetry values
    invalid_soc_payload = {
        "vehicle_id": VEHICLE_ID,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "voltage": 395.0,
        "current": 25.0,
        "battery_temperature": 28.0,
        "soc": 105.0,  # Invalid: > 100
        "speed": 50.0,
        "data_source": "test",
    }
    r = client.post(f"{API_V1}/telemetry", json=invalid_soc_payload)
    check("Reject impossible SOC (> 100%) with HTTP 422", r.status_code == 422, f"Status={r.status_code}")

    invalid_speed_payload = dict(invalid_soc_payload, soc=80.0, speed=-15.0)
    r = client.post(f"{API_V1}/telemetry", json=invalid_speed_payload)
    check("Reject negative speed with HTTP 422", r.status_code == 422, f"Status={r.status_code}")

    # 4. Single-record ingestion
    fresh_ts = datetime.now(timezone.utc).isoformat()
    valid_record = {
        "vehicle_id": VEHICLE_ID,
        "timestamp": fresh_ts,
        "voltage": 395.0,
        "current": 40.0,
        "battery_temperature": 27.5,
        "soc": 85.0,
        "speed": 55.0,

        "odometer": 10500.0,
        "ambient_temperature": 22.0,
        "data_source": "simulator",
    }
    r = client.post(f"{API_V1}/telemetry", json=valid_record)
    power_kw = r.json().get("instantaneous_power_kw") if r.status_code == 201 else None
    check("Single telemetry record ingested successfully (HTTP 201)", r.status_code == 201 and power_kw == 15.8, f"Status={r.status_code}, Power={power_kw} kW")

    # 5. Duplicate record rejection (409 Conflict)
    r = client.post(f"{API_V1}/telemetry", json=valid_record)
    check("Duplicate record ingestion returns HTTP 409 Conflict", r.status_code == 409, f"Status={r.status_code}")

    # 6. Simulator Batch Ingestion
    from simulator.runner import run_simulator
    sim_ok = run_simulator(
        api_url=f"{API_V1}/telemetry/batch",
        vehicle_id=VEHICLE_ID,
        count=60,
        interval_seconds=1.0,
        batch_size=30,
        mode="mixed",
    )
    check("Simulator pushed 60 telemetry records across batches", sim_ok)

    # 7. Query Ingested Telemetry
    r = client.get(f"{API_V1}/telemetry/latest?vehicle_id={VEHICLE_ID}")
    rec = r.json()
    check("Query latest telemetry returns persisted record", r.status_code == 200 and rec.get("vehicle_id") == VEHICLE_ID, f"V={rec.get('voltage')}V, I={rec.get('current')}A, SOC={rec.get('soc')}%")

    r = client.get(f"{API_V1}/telemetry?vehicle_id={VEHICLE_ID}&page=1&page_size=10")
    page_data = r.json()
    total_records = page_data.get("total", 0)
    check("Query paginated telemetry returns records with pagination metadata", r.status_code == 200 and total_records >= 60, f"Total records in DB: {total_records}")

    # 8. Query Analytics: Temperature Forecast
    r = client.post(f"{API_V1}/analytics/temperature-forecast", json={"vehicle_id": VEHICLE_ID, "horizon_steps": 5})
    forecast = r.json()
    fc_temp = forecast.get("forecast_temperature")
    check("Analytics: Temperature forecast computed", r.status_code == 200 and fc_temp is not None, f"Current={forecast.get('current_temperature')}°C -> Forecast(+5s)={fc_temp}°C (Delta={forecast.get('predicted_delta_deg')}°C)")

    # 9. Query Analytics: Energy Summary
    r = client.get(f"{API_V1}/analytics/energy-summary?vehicle_id={VEHICLE_ID}")
    energy = r.json()
    check("Analytics: Energy summary integrated over time", r.status_code == 200 and energy.get("integrated_intervals", 0) > 0, f"Discharge={energy.get('discharge_kwh')} kWh, Charge={energy.get('charge_kwh')} kWh, Net={energy.get('net_energy_kwh')} kWh")

    # 10. Query Analytics: Remaining Range
    r = client.get(f"{API_V1}/analytics/remaining-range?vehicle_id={VEHICLE_ID}&pack_capacity_kwh=60.0")
    range_data = r.json()
    est_range = range_data.get("estimated_range_km")
    check("Analytics: Remaining range estimated", r.status_code == 200 and range_data.get("is_available") is True, f"Range={est_range} km [Min: {range_data.get('min_range_km')} km, Max: {range_data.get('max_range_km')} km], Rate={range_data.get('consumption_kwh_per_km')} kWh/km ({range_data.get('consumption_source')})")

    # 11. Query Analytics: Anomaly Detection
    r = client.post(f"{API_V1}/analytics/anomalies", json={"vehicle_id": VEHICLE_ID})
    anomalies = r.json()
    check("Analytics: Anomaly detection scan completed", r.status_code == 200 and "is_clean" in anomalies, f"Scanned={anomalies.get('total_records_scanned')} records, Anomalies={anomalies.get('anomaly_count')}, Faults={anomalies.get('fault_count')}, Clean={anomalies.get('is_clean')}")

    print("\n========================================================")
    print(f"  VERIFICATION RESULTS: {passed_checks}/{total_checks} PASSED")
    print("========================================================\n")

    return passed_checks == total_checks


if __name__ == "__main__":
    success = run_checks()
    sys.exit(0 if success else 1)
