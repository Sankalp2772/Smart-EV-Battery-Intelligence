"""Automated tests for synthetic telemetry generator."""

from backend.app.schemas.telemetry import TelemetryCreate
from simulator.generator import TelemetryGenerator
from simulator.config import SimulationProfile
from simulator.runner import generate_scenario_records, run_simulator


def test_simulator_single_record_valid():
    """Verify single generated synthetic record conforms to Pydantic TelemetryCreate schema."""
    gen = TelemetryGenerator(vehicle_id="SIM-TEST-001", random_seed=42)
    record_dict = gen.generate_record()

    # Must parse without ValidationError
    validated = TelemetryCreate(**record_dict)
    assert validated.vehicle_id == "SIM-TEST-001"
    assert validated.data_source == "simulator"
    assert 280.0 <= validated.voltage <= 430.0
    assert 0.0 <= validated.soc <= 100.0
    assert validated.speed >= 0.0


def test_simulator_charging_mode():
    """Verify generator in charging mode produces negative current and zero speed."""
    gen = TelemetryGenerator(vehicle_id="SIM-CHARGE-001", random_seed=42)
    record = gen.generate_record(is_charging=True)

    assert record["speed"] == 0.0
    assert record["current"] < 0.0  # Power flowing into battery
    assert TelemetryCreate(**record)


def test_simulator_batch_generation():
    """Verify batch generator produces sequential ordered records."""
    gen = TelemetryGenerator(vehicle_id="SIM-BATCH-001", random_seed=123)
    batch = gen.generate_batch(count=10, interval_seconds=1.0)

    assert len(batch) == 10
    for i in range(len(batch)):
        assert TelemetryCreate(**batch[i])
        if i > 0:
            assert batch[i]["timestamp"] > batch[i - 1]["timestamp"]


def test_simulator_scenario_generation():
    """Verify generate_scenario_records produces valid driving, charging, and mixed records."""
    gen = TelemetryGenerator(vehicle_id="SIM-SCENARIO-001", random_seed=42)
    driving_records = generate_scenario_records(gen, count=10, mode="driving")
    assert len(driving_records) == 10
    assert all(r["data_source"] == "simulator" for r in driving_records)

    charging_records = generate_scenario_records(gen, count=10, mode="charging")
    assert len(charging_records) == 10
    assert all(r["current"] < 0 for r in charging_records)

    mixed_records = generate_scenario_records(gen, count=20, mode="mixed")
    assert len(mixed_records) == 20


def test_simulator_runner_connection_failure():
    """Verify run_simulator handles unreachable host gracefully without crashing."""
    success = run_simulator(
        api_url="http://127.0.0.1:59999/api/v1/telemetry/batch",
        vehicle_id="SIM-FAIL-001",
        count=5,
        batch_size=5,
    )
    assert success is False

