# Smart EV Battery Intelligence — ESP32 Hardware Integration Guide

## 1. Overview & Architecture

The **ESP32 IoT Node** serves as the physical hardware telemetry gateway for the Smart EV Battery Intelligence platform. It acquires battery voltage, current, and cell temperatures from a **48V Battery Pack (14S Li-ion or 16S LiFePO4)** and streams the telemetry in real-time over Wi-Fi via MQTT to the Eclipse Mosquitto broker.

The ingestion pipeline converges on the existing backend validation and persistence architecture:

```text
+-----------------------------+
| 48V Battery Pack & Sensors  |
+-----------------------------+
              |
              v (Analog Divider / ACS712 / DS18B20 1-Wire)
+-----------------------------+
| ESP32-WROOM-32 Firmware     |
| - Filtered ADC (EMA, N=32)  |
| - NTP ISO-8601 UTC Clock    |
| - ArduinoJson Serialization |
+-----------------------------+
              |
              | Wi-Fi (802.11 b/g/n) + MQTT (TCP:1883)
              v
+-----------------------------+
| Eclipse Mosquitto Broker    |
| Topic: smart-ev/telemetry/+ |
+-----------------------------+
              |
              v
+-----------------------------+
| FastAPI MQTT Ingestion      |
| - Topic integrity checks    |
| - Controlled enrollment     |
| - Timestamp freshness check |
+-----------------------------+
              |
              v
+-----------------------------+
| TelemetryService -> Postgre |
+-----------------------------+
              |
              v
+-----------------------------+
| ML Models & React Dashboard |
+-----------------------------+
```

---

## 2. 48V Battery Specifications & Chemistry Comparison

| Parameter | 14S Li-ion (NMC/LCO) | 16S LiFePO4 (LFP) | Notes & Protection Threshold |
| :--- | :--- | :--- | :--- |
| **Nominal Voltage** | 51.8V (14S @ 3.7V) | 51.2V (16S @ 3.2V) | Normal operating baseline |
| **Max Voltage (Full Charge)**| 58.8V (14S @ 4.2V) | 58.4V (16S @ 3.65V) | Over-voltage cut-off / stop charging |
| **Min Voltage (Cut-off)** | 42.0V (14S @ 3.0V) | 40.0V (16S @ 2.5V) | Under-voltage cut-off to prevent cell reversal |
| **Max Continuous Temperature** | 50.0°C | 55.0°C | Warning threshold |
| **Critical Cut-off Temp** | **60.0°C** | **65.0°C** | **CRITICAL CUTOFF** (Thermal runaway guard) |

---

## 3. Rigorous Electrical Safety Review & Circuit Analysis

### 3.1 Voltage Divider Exact Analysis & Calculations
To interface the 48V pack with the ESP32 ADC (max 3.3V, recommended linear range 0.1V–2.45V):
- $R_1 = 100\,\text{k}\Omega$ (1% metal film, 0.5W or 1W rated)
- $R_2 = 4.7\,\text{k}\Omega$ (1% metal film, 0.25W rated)
- Division Ratio:
  $$\text{Ratio} = \frac{R_1 + R_2}{R_2} = \frac{104.7\,\text{k}\Omega}{4.7\,\text{k}\Omega} \approx 22.2766$$

#### Output Voltages at Key Battery States:
1. **$V_{\text{batt}} = 42.0\,\text{V}$ (14S Cut-off)**:
   $$V_{\text{ADC}} = \frac{42.0\,\text{V}}{22.2766} \approx 1.885\,\text{V}$$
2. **$V_{\text{batt}} = 51.8\,\text{V}$ (14S Nominal)**:
   $$V_{\text{ADC}} = \frac{51.8\,\text{V}}{22.2766} \approx 2.325\,\text{V}$$
3. **$V_{\text{batt}} = 58.8\,\text{V}$ (14S Max Charge)**:
   $$V_{\text{ADC}} = \frac{58.8\,\text{V}}{22.2766} \approx 2.639\,\text{V}$$

#### Power Dissipation & Voltage Stress:
- At maximum pack voltage $V = 58.8\,\text{V}$:
  $$P_{R1} = \frac{(58.8\,\text{V} - 2.64\,\text{V})^2}{100{,}000\,\Omega} = \frac{3153.9}{100{,}000} \approx 31.5\,\text{mW}$$
  $$P_{R2} = \frac{(2.64\,\text{V})^2}{4{,}700\,\Omega} \approx 1.48\,\text{mW}$$
  *Total power dissipation is under 35 mW, well within standard 1/4W resistor thermal ratings.*
- **Voltage Rating**: Standard 0805 SMD resistors are rated for 150V; through-hole 1/4W are rated for 250V–300V. Use a high-voltage rated resistor or two $50\,\text{k}\Omega$ in series to prevent voltage arcing.

### 3.2 ADC Input Protection & Clamping
- ESP32 ADC pins have an absolute maximum rating of $V_{\text{DD}} + 0.3\,\text{V} \approx 3.6\,\text{V}$.
- **Protection Circuit Required**:
  1. **Zener Diode / TVS Clamp**: Place a 3.3V / 3.6V low-leakage Zener (e.g., MMSZ5226B) or bidirectional TVS diode across $R_2$ to clamp transients.
  2. **Series Current-Limiting Resistor**: $1\,\text{k}\Omega$ between divider tap and GPIO 34 to limit fault current into ESP32 internal ESD diodes to $< 2\,\text{mA}$.
  3. **Decoupling Capacitor**: $0.1\,\mu\text{F}$ ceramic capacitor in parallel with $R_2$ to form a low-pass filter ($f_c \approx 340\,\text{Hz}$) to eliminate high-frequency PWM motor inverter switching noise.

### 3.3 Current Sensing Safety & Limitations (ACS712 Audit)
> [!WARNING]
> **CRITICAL CURRENT SENSOR AUDIT FINDING**:
> - Hobbyist **ACS712-5A / 20A / 30A** modules are **NOT SUITABLE** for EV traction motor currents.
> - An EV traction system typically draws **40A to 120A continuous** with peaks exceeding **150A to 200A**.
> - ACS712-30A has a PCB trace width that overheats severely above 25A RMS and risks catching fire or burning open.
> - ACS712 operates on **5V $V_{\text{CC}}$**, producing a 2.5V zero-current offset and up to 4.5V output, which exceeds ESP32 3.3V GPIO tolerance without a level shifter or divider.
> - **Required Industrial Solution**:
>   - For actual vehicle testing, use an **isolated Hall-effect sensor** with an aperture for high-current cable (e.g., **LEM HASS 50-S, Melexis MLX91220, or Allegro ACS758 / ACS770 rated for 100A–200A** with galvanic isolation > 3kV).

### 3.4 Temperature Sensing (DS18B20)
- **Sensor**: Dallas DS18B20 in waterproof stainless steel probe package.
- **Supply**: 3.3V (avoids logic level mismatch with ESP32).
- **Pull-up Resistor**: $4.7\,\text{k}\Omega$ between DQ (GPIO 4) and 3.3V.
- **Fault Handling**:
  - The firmware detects open circuit / disconnected bus ($-127.0\,^\circ\text{C}$), shorted bus ($+125.0\,^\circ\text{C}$), and power-on reset state ($+85.0\,^\circ\text{C}$).
  - Detected faults trigger `FAULT_SENSOR_DISCONNECTED` and immediately halt plausible telemetry publishing to prevent masking hardware failures.

### 3.5 Grounding, Fusing, and Galvanic Isolation
1. **Fusing**:
   - Install a **100mA fast-acting fuse** on the voltage sense tap wire right at the battery positive terminal before it leaves the battery enclosure.
2. **Ground Loops**:
   - The ESP32 low-voltage ground must be referenced cleanly. In vehicle environments with inverter PWM switching, galvanic isolation (e.g., digital isolators or isolated DC-DC converters) is mandatory between traction high-voltage and logic ground.
3. **Connectors**:
   - Use polarized, latching, automotive-rated connectors (e.g., Molex Mini-Fit Jr or Amphenol automotive). Never use loose breadboard jumper wires.

---

## 4. Operational Sensor Modes

The firmware (`hardware/esp32/include/config.h`) provides 3 operational modes via `ACTIVE_SENSOR_MODE`:

1. **`SENSOR_MODE_SIMULATED` (Default)**:
   - Emulates realistic 48V battery load, Coulomb counting, thermal inertia, and speed variation.
   - Ideal for end-to-end cloud and broker validation without physical hardware.
2. **`SENSOR_MODE_BENCH_TEST` (Isolated Bench Calibration)**:
   - Dedicated bench-test driver (`BenchTestSensor`) for calibration and deterministic fault injection.
   - Sweeps controlled low-voltage test points (12V, 24V, 36V, 48V), validates bidirectional current, and simulates open-wire sensor disconnection.
   - Explicitly tags data provenance as `data_source="bench_test"` so bench records are never confused with vehicle road data.
3. **`SENSOR_MODE_ANALOG`**:
   - Enables physical ADC multi-sampling (32 samples), Exponential Moving Average (`\alpha = 0.15`), and Dallas DS18B20 1-Wire reading.
   - Automatically detects disconnected temperature sensors and reports fault flags.
4. **`SENSOR_MODE_BMS`**:
   - Extensible digital protocol parser supporting UART/RS485/CAN interfaces (Daly, JBD, or CAN 2.0B).

---

## 5. Controlled Device Enrollment

Before the ESP32 node can publish telemetry, its `vehicle_id` must be enrolled in the platform database to adhere to the Phase 3A.1 security contract:

```bash
curl -X POST http://localhost:8000/api/v1/profiles \
  -H "Content-Type: application/json" \
  -d '{
    "vehicle_id": "ESP32-EV-001",
    "model_name": "ESP32 Custom 48V Smart EV",
    "battery_type": "Li-ion",
    "nominal_voltage": 51.8,
    "max_voltage": 58.8,
    "min_voltage": 42.0,
    "capacity_kwh": 1.5,
    "max_temperature": 60.0,
    "data_source_type": "hardware"
  }'
```

---

## 6. Building and Flashing Firmware

### Using PlatformIO CLI
```bash
cd hardware/esp32
# Build firmware
pio run

# Flash to connected ESP32
pio run --target upload

# Open Serial Monitor
pio device monitor -b 115200
```
