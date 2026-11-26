# Physical Low-Voltage Hardware Validation & Calibration Plan (Phase 3B.3)

> [!CAUTION]
> **MANDATORY ELECTRICAL SAFETY DIRECTIVE**:
> - **DO NOT CONNECT AN ACTUAL EV BATTERY, PACK, OR TRACTION MOTOR CIRCUIT.**
> - All tests detailed in this plan are restricted strictly to **isolated, current-limited laboratory DC power supplies ($0\,\text{V} - 30\,\text{V}$, current limit set to $\le 50\,\text{mA}$)**.
> - No test may be conducted with unverified floating grounds, high-current battery cells, or un-clamped inputs.

---

## 1. Scope & Test Environment Boundaries

This test plan defines the step-by-step physical verification procedures for the ESP32 hardware telemetry node before any field or high-voltage battery installation.

### Test Matrix Overview:
```text
+--------------------------------------------------------------------------------+
| Stage A: ESP32 Power, LDO Regulator & GPIO Pin Verification (Cold / Unpowered) |
+--------------------------------------------------------------------------------+
                                       |
                                       v
+--------------------------------------------------------------------------------+
| Stage B: Resistor Voltage Divider Low-Voltage Test (Bench DC Supply <= 30V)    |
+--------------------------------------------------------------------------------+
                                       |
                                       v
+--------------------------------------------------------------------------------+
| Stage C: Dallas DS18B20 1-Wire Digital Temperature Probe & Disconnect Test     |
+--------------------------------------------------------------------------------+
                                       |
                                       v
+--------------------------------------------------------------------------------+
| Stage D: Current Transducer Interface & Zero-Point Offset Verification         |
+--------------------------------------------------------------------------------+
                                       |
                                       v
+--------------------------------------------------------------------------------+
| Stage E: End-to-End Live Ingestion Pipeline (ESP32 -> Broker -> PostgreSQL)    |
+--------------------------------------------------------------------------------+
```

---

## 2. Stage A: ESP32 Power and GPIO Verification

### Objective:
Verify board power integrity, onboard 3.3V LDO regulator output, and GPIO baseline voltages without external sensors connected.

### Equipment Required:
- ESP32 Development Board (NodeMCU-32S / ESP32-WROOM-32).
- USB Cable (5V DC from regulated PC USB port).
- Calibrated Digital Multimeter (DMM) set to DC Volts.

### Procedure:
1. Connect ESP32 to PC via USB.
2. Measure voltage between `GND` and `3V3` pin:
   - **Acceptable Bound**: $3.25\,\text{V} \le V_{\text{3V3}} \le 3.35\,\text{V}$.
3. Measure voltage between `GND` and `VIN / 5V` pin:
   - **Acceptable Bound**: $4.75\,\text{V} \le V_{\text{5V}} \le 5.25\,\text{V}$.
4. Measure open-circuit voltage on `GPIO 34` (ADC Voltage Input) and `GPIO 35` (ADC Current Input):
   - Confirm pin is in high-impedance state ($0\,\text{V} \pm 0.05\,\text{V}$).
5. Verify onboard status LED on `GPIO 2` toggles periodically when firmware runs.

---

## 3. Stage B: Voltage Divider Low-Voltage Bench Verification

> [!WARNING]
> Verify the divider output with a multimeter **BEFORE** inserting the jumper wire into the ESP32 GPIO 34 pin.

### Circuit Schematic (Low-Voltage Bench Test Only):
```text
Laboratory Bench DC Supply (+) [0 - 30V, Current Limit = 50mA]
         |
      [ 100mA Fast Fuse ]
         |
         +-------------------------------------+
         |                                     |
    [ R1: 100kΩ ] (1% Metal Film)              |
         |                                     |
         +-----------------------------------+ |
         |                                   | |
    [ R2: 4.7kΩ ]                         [ TVS / 3.3V Zener ]
         |                                   | |
         +-------------------+---------------+ |
         |                   |                 |
         |              [ 0.1µF Ceramic ]      |
         |                   |                 |
Bench Supply (-) / GND ------+-----------------+
         |
         +------> DMM Probe (+) [Measure HERE before connecting to ESP32]
```

### Procedure:
1. Assemble the resistor divider on a breadboard or prototyping card:
   - $R_1 = 100\,\text{k}\Omega \pm 1\%$
   - $R_2 = 4.7\,\text{k}\Omega \pm 1\%$
   - Diode: 3.3V / 3.6V low-leakage Zener (MMSZ5226B or similar) across $R_2$.
   - Capacitor: $0.1\,\mu\text{F}$ ceramic across $R_2$.
2. **Step 1 (Pre-Check without ESP32 connected)**:
   - Set Bench Power Supply to **$10.00\,\text{V}$**, Current Limit **$30\,\text{mA}$**.
   - Measure voltage across $R_2$ with DMM:
     $$V_{\text{expected}} = \frac{10.00\,\text{V} \times 4.7\,\text{k}\Omega}{104.7\,\text{k}\Omega} \approx 0.4488\,\text{V}$$
   - Confirm DMM reading is within $0.44\,\text{V} - 0.46\,\text{V}$.
3. **Step 2 (Sweep Calibration with ESP32 GPIO 34 connected)**:
   - Connect divider output to `GPIO 34` through a $1\,\text{k}\Omega$ series current-limiting resistor.
   - Sweep supply across: **$10.00\,\text{V}$**, **$15.00\,\text{V}$**, **$20.00\,\text{V}$**, **$25.00\,\text{V}$**, **$30.00\,\text{V}$**.
   - At each point, record:
     - DMM reference voltage at power supply terminals ($V_{\text{ref}}$).
     - DMM reference voltage at GPIO 34 pin ($V_{\text{pin}}$).
     - Serial Monitor reported pack voltage ($V_{\text{ESP32}}$).
   - Compute error:
     $$\text{Absolute Error} = |V_{\text{ESP32}} - V_{\text{ref}}|$$
     $$\text{Percentage Error} = \frac{|V_{\text{ESP32}} - V_{\text{ref}}|}{V_{\text{ref}}} \times 100\%$$

---

## 4. Stage C: DS18B20 Temperature Probe & Fault Recovery

### Circuit Schematic:
```text
ESP32 3V3 ------------------------+---------------+
                                  |               |
                             [ 4.7kΩ Pullup ]    [ VDD (Pin 3 - Red) ]
                                  |               |
ESP32 GPIO 4 (1-Wire Data) -------+------------->[ DQ  (Pin 2 - Yellow) ]
                                                  |
ESP32 GND --------------------------------------->[ GND (Pin 1 - Black) ]
```

### Procedure:
1. Connect DS18B20 probe to 3.3V, GND, and GPIO 4 with a $4.7\,\text{k}\Omega$ pullup resistor.
2. Open Serial Monitor at 115200 baud.
3. Observe initial reading:
   - Confirm temperature reads plausible room ambient ($20.0\,^\circ\text{C} - 30.0\,^\circ\text{C}$).
   - Compare with laboratory reference thermometer ($T_{\text{ref}}$).
4. **Disconnection Fault Test**:
   - Physically unplug the DQ data line from GPIO 4.
   - Verify that within 2 update cycles (4 seconds):
     - Serial Monitor prints: `[WARN] Fault detected in battery frame: Flags=0x08`.
     - Serial Monitor prints: `[ERROR] Physical sensor disconnected! Refusing to publish plausible telemetry.`
     - MQTT topic receives status alert: `{"status": "sensor_fault", "reason": "sensor_disconnected"}`.
     - Telemetry publishing is suspended.
5. **Fault Recovery Test**:
   - Re-insert the DQ data line into GPIO 4.
   - Verify that valid temperature measurements resume automatically and fault flag clears to `0x00`.

---

## 5. Stage D: Current Transducer Interface & Zero-Point Offset

> [!WARNING]
> Do NOT conduct traction current tests. Stage D is restricted to zero-current bias verification and low-current bench testing ($< 5\,\text{A}$) using a resistive dummy load.

### Procedure:
1. Power the isolated current transducer from its rated supply (e.g., 5V for LEM / Allegro, with appropriate level shifting to 3.3V for ESP32 GPIO 35).
2. **Zero-Current Test**:
   - Leave primary conductor aperture empty ($I_{\text{actual}} = 0.00\,\text{A}$).
   - Measure voltage at sensor output pin with DMM ($V_{\text{zero}}$).
   - Read reported current on Serial Monitor.
   - Confirm reported current is $0.00\,\text{A} \pm 0.25\,\text{A}$.
3. **Small-Signal Current Test (Optional Bench Test)**:
   - Pass a known $1.00\,\text{A}$ or $2.00\,\text{A}$ current from bench DC supply through a $10\,\Omega / 50\text{W}$ power resistor.
   - Record reading in forward direction ($+1.00\,\text{A}$) and reverse direction ($-1.00\,\text{A}$).
   - Verify polarity matches sign convention (positive discharge, negative charge).

---

## 6. Stage E: End-to-End Live Ingestion Pipeline Verification

### Objective:
Confirm that live physical sensor readings from the ESP32 flow through the entire IoT stack into PostgreSQL and appear in the UI.

### Step-by-Step Execution:
1. **Device Enrollment**:
   - Ensure `ESP32-EV-001` vehicle profile is registered in backend database:
     ```bash
     curl -X POST http://localhost:8000/api/v1/profiles \
       -H "Content-Type: application/json" \
       -d '{"vehicle_id": "ESP32-EV-001", "display_name": "ESP32 Bench Test Node", "data_source_type": "hardware", "nominal_voltage_v": 51.8, "minimum_voltage_v": 42.0, "maximum_voltage_v": 58.8, "temperature_critical_c": 60.0}'
     ```
2. **Start Services**:
   - Mosquitto Broker running on port `1883`.
   - FastAPI Backend running with `MQTT_ENABLED=True`.
3. **Observe Ingestion**:
   - Check FastAPI backend console for:
     ```text
     INFO: Ingested telemetry for vehicle 'ESP32-EV-001' via MQTT from topic 'smart-ev/telemetry/ESP32-EV-001'
     ```
4. **Verify Database Persistence**:
   - Query backend API:
     ```bash
     curl http://localhost:8000/api/v1/telemetry/ESP32-EV-001/history?limit=5
     ```
   - Confirm returned records have `data_source: "hardware"`.
5. **Verify React Dashboard**:
   - Open browser dashboard at `http://localhost:5173`.
   - Select `ESP32-EV-001` from the vehicle selector dropdown.
   - Confirm live cards and charts update with real sensor telemetry without errors.
