"""Telemetry Simulator Runner CLI.

Pushes finite, configurable batches of synthetic EV battery telemetry
to the running FastAPI backend ingestion endpoints.
"""

import argparse
import sys
import time
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Optional
import httpx

from simulator.generator import TelemetryGenerator
from simulator.config import SimulationProfile


def generate_scenario_records(
    generator: TelemetryGenerator,
    count: int,
    interval_seconds: float = 1.0,
    mode: str = "mixed",
) -> List[Dict[str, Any]]:
    """
    Generate synthetic records according to the desired operating scenario.

    Modes:
    - 'driving': Vehicle is actively driving and discharging battery.
    - 'charging': Vehicle is stationary and plugged into a charger.
    - 'mixed': Realistic dynamic profile (discharge -> regen -> idle -> driving).
    """
    records: List[Dict[str, Any]] = []
    # Anchor timestamps so the most recent record is near current UTC time
    start_time = datetime.now(timezone.utc) - timedelta(seconds=count * interval_seconds)

    for i in range(count):
        current_ts = start_time + timedelta(seconds=i * interval_seconds)

        if mode == "driving":
            rec = generator.generate_record(timestamp=current_ts, is_charging=False)
        elif mode == "charging":
            rec = generator.generate_record(timestamp=current_ts, is_charging=True)
        else:
            # Mixed dynamic scenario
            # First 60% driving, then 15% regen / charging, then 10% idle, then 15% cruise
            fraction = i / max(1, count)
            if fraction < 0.60:
                speed = 45.0 + (i % 30) * 1.5
                rec = generator.generate_record(timestamp=current_ts, speed_kmh=speed, is_charging=False)
            elif fraction < 0.75:
                # Charging / regen
                rec = generator.generate_record(timestamp=current_ts, is_charging=True)
            elif fraction < 0.85:
                # Idle at rest
                rec = generator.generate_record(timestamp=current_ts, speed_kmh=0.0, is_charging=False)
            else:
                # Cruising
                speed = 65.0 + (i % 15) * 1.0
                rec = generator.generate_record(timestamp=current_ts, speed_kmh=speed, is_charging=False)

        records.append(rec)

    return records


def send_batch_to_backend(
    records: List[Dict[str, Any]],
    api_url: str,
    timeout_seconds: float = 10.0,
) -> Dict[str, Any]:
    """Submit a batch of telemetry records to the backend batch ingestion endpoint."""
    with httpx.Client(timeout=timeout_seconds) as client:
        payload = {"records": records}
        response = client.post(api_url, json=payload)
        response.raise_for_status()
        return response.json()


def send_single_to_backend(
    record: Dict[str, Any],
    api_url: str,
    timeout_seconds: float = 10.0,
) -> Dict[str, Any]:
    """Submit a single telemetry record to the single ingestion endpoint."""
    with httpx.Client(timeout=timeout_seconds) as client:
        response = client.post(api_url, json=record)
        response.raise_for_status()
        return response.json()


def run_simulator(
    api_url: str = "http://localhost:8000/api/v1/telemetry/batch",
    vehicle_id: str = "SIM-EV-001",
    count: int = 50,
    interval_seconds: float = 1.0,
    batch_size: int = 25,
    mode: str = "mixed",
    delay_between_batches: float = 0.0,
    single_endpoint: bool = False,
) -> bool:
    """
    Execute a finite simulation run and push records to the API.

    Returns True if all records were successfully ingested, False otherwise.
    """
    print(f"\n========================================================")
    print(f"  Smart EV Battery Intelligence - Telemetry Simulator   ")
    print(f"========================================================")
    print(f"Vehicle ID:          {vehicle_id}")
    print(f"Mode:                {mode}")
    print(f"Record Count:        {count}")
    print(f"Sample Interval:     {interval_seconds}s")
    print(f"Target Endpoint:     {api_url}")
    print(f"Transmission Mode:   {'Single Record' if single_endpoint else f'Batched ({batch_size}/batch)'}")
    print(f"========================================================\n")

    # Initialize generator
    generator = TelemetryGenerator(vehicle_id=vehicle_id, profile=SimulationProfile())
    records = generate_scenario_records(generator, count=count, interval_seconds=interval_seconds, mode=mode)
    print(f"[OK] Generated {len(records)} synthetic telemetry records.")

    total_submitted = 0
    total_accepted = 0
    total_duplicates = 0

    start_wall_time = time.time()

    try:
        if single_endpoint:
            for i, rec in enumerate(records, start=1):
                res = send_single_to_backend(rec, api_url)
                total_submitted += 1
                total_accepted += 1
                if i % 10 == 0 or i == len(records):
                    print(f"  [Single] Pushed record {i}/{len(records)}: {rec['timestamp']} | V={rec['voltage']}V, I={rec['current']}A, SOC={rec['soc']}%")
                if delay_between_batches > 0:
                    time.sleep(delay_between_batches)
        else:
            # Chunk records into batches
            for i in range(0, len(records), batch_size):
                chunk = records[i : i + batch_size]
                chunk_num = (i // batch_size) + 1
                total_chunks = (len(records) + batch_size - 1) // batch_size

                res = send_batch_to_backend(chunk, api_url)
                inserted = res.get("inserted_count", 0)
                duplicates = res.get("duplicate_count", 0)

                total_submitted += len(chunk)
                total_accepted += inserted
                total_duplicates += duplicates

                print(
                    f"  [Batch {chunk_num}/{total_chunks}] Sent {len(chunk)} records -> "
                    f"HTTP 201 Created | Inserted: {inserted}, Duplicates: {duplicates}"
                )

                if delay_between_batches > 0 and (i + batch_size) < len(records):
                    time.sleep(delay_between_batches)

    except httpx.ConnectError:
        print(f"\n[ERROR] Connection failed: Cannot connect to FastAPI backend at '{api_url}'.")
        print("  Please ensure the backend is running. You can start it with:")
        print("  .venv\\Scripts\\python.exe -m uvicorn backend.app.main:app --reload --port 8000\n")
        return False
    except httpx.HTTPStatusError as exc:
        print(f"\n[ERROR] HTTP error {exc.response.status_code} returned by backend:")
        try:
            print(f"  Detail: {exc.response.json()}")
        except Exception:
            print(f"  Response: {exc.response.text}")
        return False
    except Exception as exc:
        print(f"\n[ERROR] Unexpected error during ingestion: {exc}")
        return False

    elapsed = round(time.time() - start_wall_time, 2)
    print(f"\n========================================================")
    print(f"  Ingestion Run Completed in {elapsed}s")
    print(f"  Total Submitted:  {total_submitted}")
    print(f"  Total Accepted:   {total_accepted}")
    print(f"  Total Duplicates: {total_duplicates}")
    print(f"========================================================\n")
    return True


def main():
    """Command-line entry point for simulator runner."""
    parser = argparse.ArgumentParser(
        description="Smart EV Battery Telemetry Simulator Runner",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--url",
        default="http://localhost:8000/api/v1/telemetry/batch",
        help="Target API endpoint URL for telemetry ingestion",
    )
    parser.add_argument(
        "--vehicle-id",
        default="SIM-EV-001",
        help="Target vehicle identifier for synthetic records",
    )
    parser.add_argument(
        "--count",
        type=int,
        default=50,
        help="Total number of telemetry records to generate",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=1.0,
        help="Time delta in seconds between successive telemetry readings",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=25,
        help="Maximum records to send per HTTP batch POST",
    )
    parser.add_argument(
        "--mode",
        choices=["mixed", "driving", "charging"],
        default="mixed",
        help="Simulated vehicle operating mode",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.0,
        help="Optional artificial delay in seconds between batches for live stream simulation",
    )
    parser.add_argument(
        "--single",
        action="store_true",
        help="Submit records one by one to /api/v1/telemetry instead of batched to /batch",
    )

    args = parser.parse_args()

    # Adjust default URL if single mode is requested without explicit custom URL
    url = args.url
    if args.single and url.endswith("/batch"):
        url = url[:-6]  # strip '/batch' to point to '/telemetry'

    success = run_simulator(
        api_url=url,
        vehicle_id=args.vehicle_id,
        count=args.count,
        interval_seconds=args.interval,
        batch_size=args.batch_size,
        mode=args.mode,
        delay_between_batches=args.delay,
        single_endpoint=args.single,
    )

    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
