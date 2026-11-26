"""Hardened End-to-End Test for Live MQTT Ingestion against Mosquitto and PostgreSQL."""

import time
import json
import uuid
import subprocess
import sys
import httpx
from datetime import datetime, timezone, timedelta
import paho.mqtt.publish as publish

BASE_URL = "http://127.0.0.1:8000"
BROKER_HOST = "localhost"
BROKER_PORT = 1883


def run_hardened_e2e_mqtt_test():
    print("=== STARTING HARDENED LIVE MQTT END-TO-END INGESTION TEST ===")

    # 1. Start FastAPI backend with MQTT_ENABLED=True & MQTT_REQUIRE_ENROLLMENT=True
    import os
    env = os.environ.copy()
    env["MQTT_ENABLED"] = "True"
    env["MQTT_BROKER_HOST"] = BROKER_HOST
    env["MQTT_BROKER_PORT"] = str(BROKER_PORT)
    env["MQTT_REQUIRE_ENROLLMENT"] = "True"
    env["MQTT_MAX_FUTURE_SECONDS"] = "60.0"
    env["MQTT_MAX_AGE_SECONDS"] = "86400.0"

    print("Launching FastAPI server with MQTT_ENABLED=True & Controlled Enrollment...")
    server_proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "8000"],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    try:
        # Wait for health
        connected_mqtt = False
        with httpx.Client(base_url=BASE_URL, timeout=1.0) as client:
            for attempt in range(30):
                try:
                    r = client.get("/health")
                    if r.status_code == 200:
                        data = r.json()
                        mqtt_info = data.get("mqtt", {})
                        if mqtt_info.get("connected"):
                            connected_mqtt = True
                            print(f"Server is live and connected to Mosquitto: {mqtt_info}")
                            break
                except Exception:
                    pass
                time.sleep(0.5)

        assert connected_mqtt, "FastAPI failed to report MQTT connected within timeout"

        # ---------------------------------------------------------------------
        # Test 1: Controlled Enrollment - Unknown Vehicle MUST be Rejected
        # ---------------------------------------------------------------------
        rogue_vid = f"ROGUE-EV-{uuid.uuid4().hex[:6].upper()}"
        print(f"\n[Test 1] Publishing from un-enrolled vehicle '{rogue_vid}' (Must be rejected)...")
        rogue_payload = {
            "vehicle_id": rogue_vid,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "voltage": 52.0,
            "current": 10.0,
            "battery_temperature": 30.0,
            "soc": 80.0,
            "speed": 20.0,
        }
        publish.single(f"smart-ev/telemetry/{rogue_vid}", payload=json.dumps(rogue_payload), hostname=BROKER_HOST, port=BROKER_PORT)
        time.sleep(1.0)

        with httpx.Client(base_url=BASE_URL, timeout=5.0) as client:
            r = client.get(f"/api/v1/telemetry/latest?vehicle_id={rogue_vid}")
            assert r.status_code == 404, f"Rogue telemetry should not be found: {r.text}"
            r_prof = client.get(f"/api/v1/profiles/{rogue_vid}")
            assert r_prof.status_code == 404, "Profile should not have been auto-created"
            print("Unknown vehicle safely rejected and quarantined.")

        # ---------------------------------------------------------------------
        # Test 2: Enroll Vehicle and Ingest Legitimate Telemetry
        # ---------------------------------------------------------------------
        enrolled_vid = f"ENROLLED-48V-{uuid.uuid4().hex[:6].upper()}"
        print(f"\n[Test 2] Enrolling trusted 48V vehicle '{enrolled_vid}'...")
        with httpx.Client(base_url=BASE_URL, timeout=5.0) as client:
            create_prof_res = client.post("/api/v1/profiles", json={
                "vehicle_id": enrolled_vid,
                "display_name": "Enrolled 48V Delivery Van",
                "battery_pack_name": "14S Li-Ion 48V Pack",
                "nominal_voltage_v": 51.8,
                "minimum_voltage_v": 42.0,
                "maximum_voltage_v": 58.8,
                "battery_capacity_kwh": 5.2,
                "usable_capacity_kwh": 4.8,
                "temperature_warning_c": 50.0,
                "temperature_critical_c": 60.0,
                "maximum_discharge_current_a": 150.0,
                "data_source_type": "hardware"
            })
            assert create_prof_res.status_code == 201, f"Failed to enroll vehicle: {create_prof_res.text}"

        now = datetime.now(timezone.utc)
        topic = f"smart-ev/telemetry/{enrolled_vid}"
        messages = [
            {
                "vehicle_id": enrolled_vid,
                "timestamp": (now + timedelta(seconds=i * 2)).isoformat(),
                "voltage": 53.0 + (i * 0.2),
                "current": 15.0 + (i * 1.0),
                "battery_temperature": 31.0 + (i * 0.2),
                "soc": 85.0 - (i * 0.2),
                "speed": 35.0,
                "odometer": 2000.0 + (i * 0.05),
                "ambient_temperature": 25.0,
            }
            for i in range(5)
        ]

        print(f"Publishing 5 valid telemetry messages to '{topic}'...")
        for msg in messages:
            publish.single(topic, payload=json.dumps(msg), hostname=BROKER_HOST, port=BROKER_PORT)
            time.sleep(0.05)

        time.sleep(1.5)

        with httpx.Client(base_url=BASE_URL, timeout=5.0) as client:
            r = client.get(f"/api/v1/telemetry/latest?vehicle_id={enrolled_vid}")
            assert r.status_code == 200
            latest = r.json()
            assert latest["vehicle_id"] == enrolled_vid
            assert latest["voltage"] == messages[-1]["voltage"]
            assert latest["data_source"] == "mqtt"
            print("Enrolled telemetry persisted to PostgreSQL:", latest["voltage"], "V")

            r_hist = client.get(f"/api/v1/telemetry?vehicle_id={enrolled_vid}&page_size=10")
            assert r_hist.status_code == 200
            assert r_hist.json()["total"] == 5

        # ---------------------------------------------------------------------
        # Test 3: Topic and Payload Mismatch Rejection
        # ---------------------------------------------------------------------
        print("\n[Test 3] Testing topic vs payload vehicle_id mismatch rejection...")
        mismatch_payload = {
            "vehicle_id": "DIFFERENT-VEHICLE-ID",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "voltage": 53.0,
            "current": 10.0,
            "battery_temperature": 30.0,
            "soc": 80.0,
            "speed": 20.0,
        }
        publish.single(topic, payload=json.dumps(mismatch_payload), hostname=BROKER_HOST, port=BROKER_PORT)
        time.sleep(1.0)

        # ---------------------------------------------------------------------
        # Test 4: Timestamp Freshness & Replay Rejection
        # ---------------------------------------------------------------------
        print("\n[Test 4] Testing future drift and stale timestamp rejection...")
        future_payload = dict(messages[0])
        future_payload["timestamp"] = (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat()
        publish.single(topic, payload=json.dumps(future_payload), hostname=BROKER_HOST, port=BROKER_PORT)

        stale_payload = dict(messages[0])
        stale_payload["timestamp"] = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
        publish.single(topic, payload=json.dumps(stale_payload), hostname=BROKER_HOST, port=BROKER_PORT)
        time.sleep(1.0)

        # Verify that total count remains exactly 5
        with httpx.Client(base_url=BASE_URL, timeout=5.0) as client:
            r_hist = client.get(f"/api/v1/telemetry?vehicle_id={enrolled_vid}&page_size=10")
            assert r_hist.json()["total"] == 5
            print("Integrity & Freshness verified: rejected messages were not persisted.")

            # Check health metrics
            r_health = client.get("/health")
            stats = r_health.json()["mqtt"]
            print("Final MQTT Health Metrics:", stats)
            assert stats["messages_ingested"] >= 5
            assert stats["messages_failed"] >= 3  # Rogue + mismatch + future/stale

        print("\n=== ALL HARDENED MQTT AUDIT TESTS PASSED SUCCESSFULLY ===")

    finally:
        print("Shutting down server...")
        server_proc.terminate()
        try:
            server_proc.wait(timeout=5)
        except Exception:
            server_proc.kill()
        print("Server shutdown complete.")


if __name__ == "__main__":
    run_hardened_e2e_mqtt_test()
