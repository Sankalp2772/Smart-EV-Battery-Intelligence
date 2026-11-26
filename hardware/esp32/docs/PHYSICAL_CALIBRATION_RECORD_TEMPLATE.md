# Physical Hardware Calibration & Verification Record Template

This document provides the structured record format for documenting actual physical measurements taken with laboratory reference instruments.

> [!IMPORTANT]
> If a test has not been executed on physical hardware with a verified reference instrument, record the status strictly as **`NOT PERFORMED`**. Do not fabricate or simulate physical entries.

---

## 1. General Test Session Information

- **Date of Test**: `____________________`
- **Operator Name**: `____________________`
- **Test Location / Facility**: `____________________`
- **ESP32 Board Serial / MAC**: `____________________`
- **Firmware Version / Git Commit**: `____________________`
- **Ambient Room Temperature**: `______ °C`
- **Ambient Relative Humidity**: `______ %`

---

## 2. Reference Instruments Used

| Equipment | Manufacturer | Model Number | Serial Number | Calibration Expiry Date |
| :--- | :--- | :--- | :--- | :--- |
| **Bench DC Power Supply** | | | | |
| **Digital Multimeter (DMM)** | | | | |
| **Reference Thermometer** | | | | |
| **Current Dummy Load** | | | | |

---

## 3. Physical Voltage Measurement Log (Isolated Bench Supply)

*Test Range: $0\,\text{V}$ to $30\,\text{V}$ DC (Current limit set to $50\,\text{mA}$ max).*

| Nominal Test Point | DMM Terminal Reading ($V_{\text{ref}}$) | DMM GPIO 34 Pin Voltage ($V_{\text{pin}}$) | ESP32 Serial Reading ($V_{\text{ESP32}}$) | Absolute Error ($|V_{\text{ESP32}} - V_{\text{ref}}|$) | Percentage Error (%) | Pass / Fail Status | Operator Notes |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **10.00 V** | | | | | | `NOT PERFORMED` | |
| **15.00 V** | | | | | | `NOT PERFORMED` | |
| **20.00 V** | | | | | | `NOT PERFORMED` | |
| **25.00 V** | | | | | | `NOT PERFORMED` | |
| **30.00 V** | | | | | | `NOT PERFORMED` | |

---

## 4. Temperature Measurement Log (Dallas DS18B20)

| Test Condition | Reference Thermometer ($T_{\text{ref}}$) | ESP32 Serial Reading ($T_{\text{ESP32}}$) | Absolute Error ($|T_{\text{ESP32}} - T_{\text{ref}}|$) | Reported Fault Bitmask | Telemetry Publishing Status | Pass / Fail Status | Operator Notes |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Ambient Rest** | | | | `0x00` | Active | `NOT PERFORMED` | |
| **Heated / Chilled** | | | | `0x00` | Active | `NOT PERFORMED` | |
| **Probe Disconnected** | N/A | `-127.0 °C` | N/A | `0x08` (Fault) | **Suspended** | `NOT PERFORMED` | |
| **Probe Reconnected** | | | | `0x00` (Cleared)| Resumed | `NOT PERFORMED` | |

---

## 5. Current Transducer Zero-Offset & Polarity Log

| Test Condition | Known Current ($I_{\text{actual}}$) | DMM Transducer Output ($V_{\text{out}}$) | ESP32 Serial Reading ($I_{\text{ESP32}}$) | Offset Error ($|I_{\text{ESP32}} - I_{\text{actual}}|$) | Pass / Fail Status | Operator Notes |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Zero Current ($0\text{A}$)** | $0.00\,\text{A}$ | | | | `NOT PERFORMED` | |
| **Positive Current** | $+2.00\,\text{A}$ | | | | `NOT PERFORMED` | |
| **Negative Current** | $-2.00\,\text{A}$ | | | | `NOT PERFORMED` | |

---

## 6. End-to-End Pipeline Sign-off

- [ ] Vehicle Profile registered in PostgreSQL (`ESP32-EV-001`).
- [ ] ESP32 successfully connected to Wi-Fi.
- [ ] Mosquitto MQTT broker received telemetry frames on `smart-ev/telemetry/ESP32-EV-001`.
- [ ] Backend `TelemetryService` stored records in `telemetry_records` table without schema errors.
- [ ] React Dashboard at `http://localhost:5173` displayed live metrics with `hardware` badge.

**Operator Signature**: `____________________`  
**Date Signed**: `____________________`
