"""CSV Telemetry Importer for Smart EV Battery Intelligence.

Parses field telemetry CSV logs, validates physical measurements, handles
missing values gracefully, maps sensor headers, and posts records to the
FastAPI backend ingestion pipeline.
"""

import argparse
import csv
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple
import httpx


def parse_float(val: Any) -> float | None:
    if val is None:
        return None
    s = str(val).strip()
    if not s or s.lower() == "nan" or s.lower() == "null":
        return None
    try:
        return float(s)
    except ValueError:
        return None


def parse_timestamp(val: Any) -> datetime | None:
    if val is None:
        return None
    s = str(val).strip()
    if not s:
        return None
    try:
        # Standardize ISO 8601 with trailing Z or +00:00
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def load_and_clean_csv(
    file_path: Path | str,
    vehicle_id: str = "EV-FIELD-001",
    invert_current: bool = True,
    data_source: str = "dataset",
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Parse CSV file and transform into validated telemetry payload format.

    Sign Convention Handling:
    - If invert_current is True: Negative current in raw logger (e.g., -78.4 A while driving)
      is inverted to +78.4 A to match platform convention (Discharge > 0 A, Charge < 0 A).
    """
    records: List[Dict[str, Any]] = []
    stats = {
        "total_rows": 0,
        "valid_records": 0,
        "skipped_missing_voltage": 0,
        "skipped_missing_current": 0,
        "skipped_missing_soc": 0,
        "skipped_missing_temp": 0,
        "skipped_other": 0,
    }

    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    with open(path, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row_idx, row in enumerate(reader, start=2):
            stats["total_rows"] += 1

            # Match header variations
            ts_raw = row.get("Timestamp (UTC)") or row.get("timestamp") or row.get("Timestamp")
            v_raw = row.get("Voltage (V)") or row.get("voltage") or row.get("Voltage")
            i_raw = row.get("Current (A)") or row.get("current") or row.get("Current")
            soc_raw = row.get("SOC (%)") or row.get("soc") or row.get("SOC")
            temp_raw = row.get("Temperature (C)") or row.get("temperature") or row.get("Temperature")
            spd_raw = row.get("Speed (km/h)") or row.get("speed") or row.get("Speed")
            cap_raw = row.get("Capacity (Ah)") or row.get("capacity")

            # Parse timestamp
            ts = parse_timestamp(ts_raw)
            if not ts:
                stats["skipped_other"] += 1
                continue

            # Parse voltage
            voltage = parse_float(v_raw)
            if voltage is None or voltage <= 0.0 or voltage > 1200.0:
                stats["skipped_missing_voltage"] += 1
                continue

            # Parse current
            current = parse_float(i_raw)
            if current is None:
                stats["skipped_missing_current"] += 1
                continue
            if invert_current:
                current = -current  # Invert so discharge is positive

            # Parse SoC
            soc = parse_float(soc_raw)
            if soc is None or soc < 0.0 or soc > 100.0:
                stats["skipped_missing_soc"] += 1
                continue

            # Parse temperature
            temp = parse_float(temp_raw)
            if temp is None or temp < -50.0 or temp > 120.0:
                stats["skipped_missing_temp"] += 1
                continue

            # Parse speed
            speed = parse_float(spd_raw)
            if speed is None or speed < 0.0:
                speed = 0.0

            records.append({
                "vehicle_id": vehicle_id,
                "timestamp": ts.isoformat(),
                "voltage": round(voltage, 3),
                "current": round(current, 3),
                "battery_temperature": round(temp, 2),
                "soc": round(soc, 2),
                "speed": round(speed, 2),
                "data_source": data_source,
            })
            stats["valid_records"] += 1

    return records, stats


def push_to_api(
    records: List[Dict[str, Any]],
    api_url: str = "http://127.0.0.1:8000/api/v1/telemetry/batch",
    batch_size: int = 50,
) -> bool:
    """Submit batches of telemetry records to backend API."""
    if not records:
        print("[WARNING] No valid records to ingest.")
        return False

    client = httpx.Client(timeout=15.0)
    total_inserted = 0
    total_duplicates = 0

    print(f"\nIngesting {len(records)} records to {api_url} in batches of {batch_size}...")
    for i in range(0, len(records), batch_size):
        chunk = records[i : i + batch_size]
        batch_num = (i // batch_size) + 1
        total_batches = (len(records) + batch_size - 1) // batch_size

        try:
            res = client.post(api_url, json={"records": chunk})
            res.raise_for_status()
            data = res.json()
            inserted = data.get("inserted_count", 0)
            duplicates = data.get("duplicate_count", 0)
            total_inserted += inserted
            total_duplicates += duplicates
            print(f"  [Batch {batch_num}/{total_batches}] Sent {len(chunk)} -> Inserted: {inserted}, Duplicates: {duplicates}")
        except Exception as exc:
            print(f"  [ERROR] Batch {batch_num} failed: {exc}")
            return False

    print(f"\n[SUCCESS] Ingestion Complete: {total_inserted} inserted, {total_duplicates} duplicates ignored.")
    return True


def main():
    parser = argparse.ArgumentParser(description="Import EV Telemetry CSV into Smart EV Battery Intelligence")
    parser.add_argument("--file", default="data/telemetry_input.csv", help="Path to input CSV file")
    parser.add_argument("--vehicle-id", default="EV-FIELD-001", help="Vehicle ID to assign")
    parser.add_argument(
        "--no-invert-current",
        action="store_true",
        help="Do NOT invert current sign (use if raw logger already uses Discharge > 0 A)",
    )
    parser.add_argument("--url", default="http://127.0.0.1:8000/api/v1/telemetry/batch", help="Target API URL")
    parser.add_argument("--dry-run", action="store_true", help="Parse and inspect without pushing to API")

    args = parser.parse_args()

    invert_current = not args.no_invert_current

    print("========================================================")
    print("  Smart EV Battery Intelligence - CSV Telemetry Importer")
    print("========================================================")
    print(f"File:             {args.file}")
    print(f"Vehicle ID:       {args.vehicle_id}")
    print(f"Invert Current:   {invert_current} (Discharge will be > 0 A)")
    print("========================================================")

    records, stats = load_and_clean_csv(
        file_path=args.file,
        vehicle_id=args.vehicle_id,
        invert_current=invert_current,
    )

    print(f"\nProcessing Summary:")
    print(f"  Total CSV Rows:          {stats['total_rows']}")
    print(f"  Valid Telemetry Points:  {stats['valid_records']}")
    print(f"  Skipped (Missing V):     {stats['skipped_missing_voltage']}")
    print(f"  Skipped (Missing I):     {stats['skipped_missing_current']}")
    print(f"  Skipped (Missing SoC):   {stats['skipped_missing_soc']}")
    print(f"  Skipped (Missing Temp):  {stats['skipped_missing_temp']}")
    print(f"  Skipped (Other/Invalid): {stats['skipped_other']}")

    if records:
        voltages = [r["voltage"] for r in records]
        currents = [r["current"] for r in records]
        socs = [r["soc"] for r in records]
        temps = [r["battery_temperature"] for r in records]
        speeds = [r["speed"] for r in records]

        print(f"\nTelemetry Profile (First: {records[0]['timestamp']} -> Last: {records[-1]['timestamp']}):")
        print(f"  Voltage Range:      {min(voltages)} V - {max(voltages)} V (Mean: {sum(voltages)/len(voltages):.2f} V)")
        print(f"  Current Range:      {min(currents)} A - {max(currents)} A (Max Discharge: {max(currents)} A)")
        print(f"  SOC Range:          {min(socs)}% - {max(socs)}%")
        print(f"  Temperature Range:  {min(temps)} °C - {max(temps)} °C")
        print(f"  Max Speed:          {max(speeds)} km/h")

    if args.dry_run:
        print("\n[INFO] Dry-run enabled; skipping API submission.")
        return

    push_to_api(records, api_url=args.url)


if __name__ == "__main__":
    main()
