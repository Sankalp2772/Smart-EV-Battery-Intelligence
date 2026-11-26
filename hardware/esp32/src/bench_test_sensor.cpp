#include "bench_test_sensor.h"
#include <string.h>
#include <math.h>

BenchTestSensor::BenchTestSensor(const char* vehicleId)
    : _scenario(BENCH_SCENARIO_NOMINAL),
      _faultFlags(FAULT_NONE),
      _stepCount(0),
      _injectedVoltage(51.8f),
      _injectedCurrent(5.0f),
      _injectedTemp(28.0f),
      _disconnected(false),
      _voltageGain(1.0f),
      _voltageOffset(0.0f),
      _currentZeroOffset(0.0f),
      _currentSensitivity(1.0f) {
    strncpy(_vehicleId, vehicleId ? vehicleId : DEVICE_VEHICLE_ID, sizeof(_vehicleId) - 1);
    _vehicleId[sizeof(_vehicleId) - 1] = '\0';
}

bool BenchTestSensor::begin() {
    _stepCount = 0;
    _faultFlags = FAULT_NONE;
    _disconnected = false;
    return true;
}

void BenchTestSensor::setScenario(BenchScenario scenario) {
    _scenario = scenario;
    _stepCount = 0;
    _faultFlags = FAULT_NONE;
    _disconnected = false;

    switch (_scenario) {
        case BENCH_SCENARIO_NOMINAL:
            _injectedVoltage = 51.8f;
            _injectedCurrent = 5.0f;
            _injectedTemp = 28.0f;
            break;
        case BENCH_SCENARIO_VOLTAGE_CALIB:
            _injectedVoltage = 12.0f; // Baseline low-voltage test point
            _injectedCurrent = 0.0f;
            _injectedTemp = 25.0f;
            break;
        case BENCH_SCENARIO_CURRENT_ZERO:
            _injectedVoltage = 48.0f;
            _injectedCurrent = 0.0f; // Exactly at zero Amperes
            _injectedTemp = 25.0f;
            break;
        case BENCH_SCENARIO_CURRENT_BIDIR:
            _injectedVoltage = 48.0f;
            _injectedCurrent = -10.0f; // Charging/regen (negative current)
            _injectedTemp = 27.0f;
            break;
        case BENCH_SCENARIO_TEMP_FAULT:
            _injectedVoltage = 48.0f;
            _injectedCurrent = 2.0f;
            _injectedTemp = -127.0f; // Sensor disconnected indicator
            _disconnected = true;
            break;
        case BENCH_SCENARIO_OVER_VOLTAGE:
            _injectedVoltage = 62.0f; // Above 58.8V max
            _injectedCurrent = 0.0f;
            _injectedTemp = 26.0f;
            break;
        case BENCH_SCENARIO_UNDER_VOLTAGE:
            _injectedVoltage = 38.0f; // Below 42.0V cutoff
            _injectedCurrent = 0.0f;
            _injectedTemp = 26.0f;
            break;
        case BENCH_SCENARIO_OVER_TEMP:
            _injectedVoltage = 48.0f;
            _injectedCurrent = 15.0f;
            _injectedTemp = 65.0f; // Above 60.0°C cutoff
            break;
    }
}

void BenchTestSensor::injectTestInputs(float voltage, float current, float temperature, bool sensorDisconnected) {
    _injectedVoltage = voltage;
    _injectedCurrent = current;
    _injectedTemp = temperature;
    _disconnected = sensorDisconnected;
}

void BenchTestSensor::setVoltageCalibration(float offset, float gain) {
    _voltageOffset = offset;
    if (gain > 0.001f) _voltageGain = gain;
}

void BenchTestSensor::setCurrentCalibration(float zeroAmpsOffsetVolts, float sensitivityVoltsPerAmp) {
    _currentZeroOffset = zeroAmpsOffsetVolts;
    if (sensitivityVoltsPerAmp > 0.001f) _currentSensitivity = sensitivityVoltsPerAmp;
}

bool BenchTestSensor::read(BatteryTelemetry& telemetry) {
    _stepCount++;
    _faultFlags = FAULT_NONE;

    float measuredVoltage = _injectedVoltage;
    float measuredCurrent = _injectedCurrent;
    float measuredTemp = _injectedTemp;

    // In voltage calibration scenario, step through low-voltage reference points
    if (_scenario == BENCH_SCENARIO_VOLTAGE_CALIB) {
        // Deterministic progression across 12V, 24V, 36V, 48V
        uint32_t pointIndex = (_stepCount / 2) % 4;
        const float testPoints[4] = {12.0f, 24.0f, 36.0f, 48.0f};
        measuredVoltage = testPoints[pointIndex];
    } else if (_scenario == BENCH_SCENARIO_CURRENT_BIDIR) {
        // Toggle between -15A (charge) and +25A (discharge)
        measuredCurrent = (_stepCount % 2 == 0) ? -15.0f : 25.0f;
    }

    // Apply calibration coefficients
    float calibratedVoltage = (measuredVoltage * _voltageGain) + _voltageOffset;
    float calibratedCurrent = measuredCurrent; // Bidirectional current

    // Check sensor disconnection
    if (_disconnected || measuredTemp <= -127.0f || measuredTemp >= 125.0f || measuredTemp == 85.0f) {
        _faultFlags |= FAULT_SENSOR_DISCONNECTED;
        measuredTemp = -127.0f;
    }

    // Evaluate physical safety bounds
    if (calibratedVoltage > BATTERY_MAX_VOLTAGE) {
        _faultFlags |= FAULT_OVER_VOLTAGE;
    } else if (calibratedVoltage < BATTERY_MIN_VOLTAGE) {
        _faultFlags |= FAULT_UNDER_VOLTAGE;
    }

    if (measuredTemp >= BATTERY_TEMP_CUTOFF && !(_faultFlags & FAULT_SENSOR_DISCONNECTED)) {
        _faultFlags |= FAULT_OVER_TEMP;
    }

    // Populate telemetry struct
    strncpy(telemetry.vehicle_id, _vehicleId, sizeof(telemetry.vehicle_id) - 1);
    telemetry.vehicle_id[sizeof(telemetry.vehicle_id) - 1] = '\0';

    telemetry.voltage = roundf(calibratedVoltage * 100.0f) / 100.0f;
    telemetry.current = roundf(calibratedCurrent * 100.0f) / 100.0f;
    telemetry.battery_temperature = roundf(measuredTemp * 10.0f) / 10.0f;
    
    // Estimate SOC based on voltage range
    if (calibratedVoltage >= BATTERY_MAX_VOLTAGE) {
        telemetry.soc = 100.0f;
    } else if (calibratedVoltage <= BATTERY_MIN_VOLTAGE) {
        telemetry.soc = 0.0f;
    } else {
        telemetry.soc = ((calibratedVoltage - BATTERY_MIN_VOLTAGE) / (BATTERY_MAX_VOLTAGE - BATTERY_MIN_VOLTAGE)) * 100.0f;
    }

    telemetry.speed = 0.0f; // Bench stationary
    telemetry.odometer = 0.0f;
    telemetry.ambient_temperature = 25.0f;
    telemetry.fault_flags = _faultFlags;
    telemetry.sensor_healthy = !(_faultFlags & FAULT_SENSOR_DISCONNECTED);

    return (_faultFlags == FAULT_NONE);
}

bool BenchTestSensor::hasFault() const {
    return _faultFlags != FAULT_NONE;
}

uint16_t BenchTestSensor::getFaultFlags() const {
    return _faultFlags;
}
