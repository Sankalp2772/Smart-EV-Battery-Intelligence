# MQTT Real-Time Telemetry Ingestion Guide

This document details the MQTT ingestion architecture, topic structure, payload schema, local development environment, and validation procedures for Smart EV Battery Intelligence.

---

## 1. Architecture & Unified Pipeline

All telemetry entering the platform converges into a single, unified pipeline regardless of ingestion origin:

```
+-----------------------------------+
|  MQTT Telemetry Ingestion Source  | (ESP32, BMS Gateway, Mosquitto)
+-----------------------------------+
                  | (JSON payload over smart-ev/telemetry/{vehicle_id})
                  v
+-----------------------------------+
|       MQTT Ingestion Adapter      | (backend/app/services/mqtt_service.py)
|  - Topic-to-vehicle mapping       |
|  - Alias normalization            |
|  - Provenance tagging (data_source="mqtt")
+-----------------------------------+
                  |
                  v
+-----------------------------------+
|     TelemetryCreate Validator     | (backend/app/schemas/telemetry.py)
|  - Physical bounds checking       |
|  - Derived power computation      |
|  - Strict UTC timestamp semantics |
+-----------------------------------+
                  |
                  v
+-----------------------------------+
|        TelemetryService           | (backend/app/services/telemetry_service.py)
|  - Profile auto-registration      |
|  - Deduplication handling         |
|  - Atomic PostgreSQL persistence  |
+-----------------------------------+
                  |
                  v
+-----------------------------------+
|        PostgreSQL Database        | (telemetry_records & vehicle_profiles)
+-----------------------------------+
```

---

## 2. Topic Convention

By default, the backend subscribes to wildcard topic:
```text
smart-ev/telemetry/+
```
where `+` is the vehicle ID segment:
```text
smart-ev/telemetry/{vehicle_id}
```
*If `vehicle_id` is omitted in the JSON body, the adapter extracts the vehicle identifier directly from the third topic segment.*

---

## 3. Message Contract

### Standard JSON Payload Schema
```json
{
  "vehicle_id": "EV-HARDWARE-001",
  "timestamp": "2026-11-20T09:30:00Z",
  "voltage": 52.4,
  "current": 12.5,
  "battery_temperature": 31.2,
  "soc": 78.0,
  "speed": 35.0,
  "odometer": 1250.5,
  "ambient_temperature": 28.0
}
```

### Supported Aliases
The adapter automatically normalizes legacy or alternative BMS keys:
- `temp`, `battery_temp`, `pack_temp` $\rightarrow$ `battery_temperature`
- `pack_voltage` $\rightarrow$ `voltage`
- `pack_current` $\rightarrow$ `current`
- `ambient_temp` $\rightarrow$ `ambient_temperature`

For physical ESP32 wiring, ADC voltage divider ratios, and firmware details, refer to the [ESP32 Hardware Guide](../hardware/esp32/README.md).

---

## 4. Configuration (.env)

The following environment variables configure the MQTT adapter:

| Variable | Default | Description |
|---|---|---|
| `MQTT_ENABLED` | `False` | Enables background MQTT listener during FastAPI startup |
| `MQTT_BROKER_HOST` | `localhost` | MQTT broker hostname or IP |
| `MQTT_BROKER_PORT` | `1883` | MQTT broker port |
| `MQTT_USERNAME` | `""` | Optional username for authenticated brokers |
| `MQTT_PASSWORD` | `""` | Optional password for authenticated brokers |
| `MQTT_CLIENT_ID` | `smart_ev_backend` | Unique MQTT client identifier |
| `MQTT_TOPIC` | `smart-ev/telemetry/+` | Topic subscription pattern |
| `MQTT_QOS` | `1` | Quality of Service level (0, 1, or 2) |
| `MQTT_KEEPALIVE` | `60` | Heartbeat keepalive in seconds |

---

## 5. Local Mosquitto Setup (Docker)

To run the local Mosquitto MQTT broker for development testing:

```bash
docker run -d --name smart-ev-mosquitto -p 1883:1883 eclipse-mosquitto:2.0 mosquitto -c /mosquitto-no-auth.conf
```

---

## 6. Publishing Telemetry Messages

### Using Python (`paho-mqtt`)
```python
import paho.mqtt.publish as publish
import json

payload = {
    "vehicle_id": "EV-HW-001",
    "timestamp": "2026-11-20T10:00:00Z",
    "voltage": 52.8,
    "current": 15.2,
    "battery_temperature": 30.5,
    "soc": 84.0,
    "speed": 40.0,
    "odometer": 1500.0,
    "ambient_temperature": 25.0
}

publish.single(
    topic="smart-ev/telemetry/EV-HW-001",
    payload=json.dumps(payload),
    hostname="localhost",
    port=1883
)
```

---

## 7. Verification & Telemetry API Retrieval

After publishing, retrieve the persisted record via FastAPI:
```bash
# Query latest telemetry
curl http://localhost:8000/api/v1/telemetry/latest?vehicle_id=EV-HW-001

# Query historical telemetry with provenance
curl http://localhost:8000/api/v1/telemetry?vehicle_id=EV-HW-001&page_size=10

# Check MQTT health status
curl http://localhost:8000/health
```

---

## 8. Controlled Device Enrollment & Hardening (Phase 3A.1)

In production IoT deployments, accepting telemetry from arbitrary unauthenticated sources creates rogue telemetry risks. The system implements:

### 1. Controlled Device Enrollment
- **Policy**: When `MQTT_REQUIRE_ENROLLMENT=True` (default), incoming telemetry is only persisted if the `vehicle_id` corresponds to an explicitly registered profile created via `POST /api/v1/profiles`.
- **Rogue / Unknown Devices**: If a device publishes to a topic without an enrolled profile, the frame is rejected, logged, and quarantined (`messages_failed` counter increments). No profile is auto-fabricated.
- **48V Profile Constraints**: Enrolled 48V profiles strictly enforce `min: 42.0V`, `max: 58.8V`, and `cutoff: 60.0°C` without being globally assumed across other vehicle architectures.

### 2. Topic & Payload Integrity
- **Topic Convention**: `smart-ev/telemetry/{vehicle_id}`
- **Mismatch Protection**: If the JSON payload contains `vehicle_id` and it conflicts with the topic's vehicle identifier, the frame is rejected.
- **Hierarchy Validation**: Topics with malformed structures are dropped prior to JSON parsing.

### 3. Timestamp Freshness & Replay Mitigation
Live MQTT telemetry enforces strict freshness guards to prevent clock drift and replay attacks:
- **Future Drift Tolerance**: Controlled by `MQTT_MAX_FUTURE_SECONDS` (default: `60.0`s). Telemetry stamped ahead of server time is rejected.
- **Stale / Replay Threshold**: Controlled by `MQTT_MAX_AGE_SECONDS` (default: `86400.0`s / 24h). Historical backlog frames sent via live MQTT channels are rejected. *(Note: CSV ingestion preserves legitimate historical imports).*
- **Duplicate Protection**: Database composite unique constraint `uq_vehicle_timestamp` guarantees deduplication idempotency.

### 4. Non-Blocking Bounded Queue
- The Paho MQTT network thread never touches the database directly. Incoming raw bytes are placed in a thread-safe `queue.Queue(maxsize=MQTT_QUEUE_MAXSIZE)`.
- A dedicated background consumer worker drains the queue and handles DB writes. If the queue overflows under extreme burst loads, excess frames are safely dropped without crashing or starving the network loop (`queue_dropped` tracked).

### 5. Mosquitto Broker Security Configuration
Authenticated Mosquitto configuration templates are provided in `docker/mosquitto/`:
- `mosquitto.conf`: Disables anonymous access (`allow_anonymous false`) and specifies password and ACL files.
- `aclfile`: Enforces topic-level permissions:
  ```text
  user backend_worker
  topic read smart-ev/telemetry/+

  pattern write smart-ev/telemetry/%u
  pattern read smart-ev/commands/%u
  ```

---

## 9. Current Scope & Future Hardware (Phase 3B)
- **Current Scope**: Modular backend MQTT adapter, schema normalization, bounded thread queue, controlled device enrollment, live freshness checking, topic integrity validation, and Mosquitto E2E tests.
- **Future Integration**: Physical ESP32 firmware, FreeRTOS background tasking, hardware cryptographic TLS certificates, and CAN bus transceiver hardware.
