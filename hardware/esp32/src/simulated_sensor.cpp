#include "simulated_sensor.h"
#include <string.h>
#include <math.h>

SimulatedSensor::SimulatedSensor(const char* vehicleId)
    : _voltage(54.6f),
      _current(10.0f),
      _batteryTemp(28.5f),
      _ambientTemp(25.0f),
      _soc(85.0f),
      _speed(25.0f),
      _odometer(142.5f),
      _stepCount(0),
      _faultFlags(FAULT_NONE),
      _injectAnomalyTemp(false),
      _injectAnomalyVolt(false) {
    strncpy(_vehicleId, vehicleId ? vehicleId : DEVICE_VEHICLE_ID, sizeof(_vehicleId) - 1);
    _vehicleId[sizeof(_vehicleId) - 1] = '\0';
}

bool SimulatedSensor::begin() {
    _stepCount = 0;
    _voltage = 54.6f; // Nominal ~85% SOC
    _soc = 85.0f;
    _batteryTemp = 28.5f;
    _faultFlags = FAULT_NONE;
    return true;
}

bool SimulatedSensor::read(BatteryTelemetry& telemetry) {
    _stepCount++;

    // 1. Vehicle driving dynamics: speed variation with sinusoidal acceleration
    float targetSpeed = 35.0f + 15.0f * sinf(_stepCount * 0.08f);
    if (targetSpeed < 0.0f) targetSpeed = 0.0f;
    _speed = targetSpeed;

    // 2. Battery Current based on motor load (positive = discharge)
    if (_speed < 2.0f) {
        _current = 0.5f; // Idle draw
    } else {
        _current = 4.0f + (_speed * 0.65f) + (sinf(_stepCount * 0.2f) * 3.0f);
    }

    // 3. Odometer accumulation (assuming 2 second update cadence)
    _odometer += (_speed * (2.0f / 3600.0f));

    // 4. Coulomb counting / SOC depletion
    // Assuming a 48V 30Ah pack = 108,000 Ampere-seconds
    float ampSeconds = _current * 2.0f;
    float deltaSoc = (ampSeconds / 108000.0f) * 100.0f;
    _soc -= deltaSoc;
    if (_soc < 5.0f) _soc = 5.0f; // Prevent negative

    // 5. Pack Voltage derived from SOC curve + IR drop (Internal Resistance ~ 0.08 Ohm)
    // 48V (14S): 42.0V (0%) to 58.8V (100%)
    float ocv = BATTERY_MIN_VOLTAGE + (_soc / 100.0f) * (BATTERY_MAX_VOLTAGE - BATTERY_MIN_VOLTAGE);
    float irDrop = _current * 0.08f;
    _voltage = ocv - irDrop;

    // Optional voltage sag anomaly injection
    if (_injectAnomalyVolt) {
        _voltage -= 12.0f; // Sag into under-voltage
    }

    // 6. Thermal dynamics: Ambient heat + I^2 * R heating
    float jouleHeating = (_current * _current * 0.08f) * 0.001f;
    float dissipation = (_batteryTemp - _ambientTemp) * 0.005f;
    _batteryTemp += (jouleHeating - dissipation);

    // Optional thermal anomaly injection (e.g. crossing cutoff of 60°C)
    if (_injectAnomalyTemp) {
        _batteryTemp += 0.8f;
    }

    // 7. Fault condition checks
    _faultFlags = FAULT_NONE;
    if (_voltage > BATTERY_MAX_VOLTAGE) _faultFlags |= FAULT_OVER_VOLTAGE;
    if (_voltage < BATTERY_MIN_VOLTAGE) _faultFlags |= FAULT_UNDER_VOLTAGE;
    if (_batteryTemp >= BATTERY_TEMP_CUTOFF) _faultFlags |= FAULT_OVER_TEMP;

    // 8. Populate telemetry output
    strncpy(telemetry.vehicle_id, _vehicleId, sizeof(telemetry.vehicle_id) - 1);
    telemetry.vehicle_id[sizeof(telemetry.vehicle_id) - 1] = '\0';

    telemetry.voltage = _voltage;
    telemetry.current = _current;
    telemetry.battery_temperature = _batteryTemp;
    telemetry.soc = _soc;
    telemetry.speed = _speed;
    telemetry.odometer = _odometer;
    telemetry.ambient_temperature = _ambientTemp;
    telemetry.fault_flags = _faultFlags;
    telemetry.sensor_healthy = true;

    return (_faultFlags == FAULT_NONE);
}

bool SimulatedSensor::hasFault() const {
    return _faultFlags != FAULT_NONE;
}

uint16_t SimulatedSensor::getFaultFlags() const {
    return _faultFlags;
}

void SimulatedSensor::injectThermalAnomaly(bool enable) {
    _injectAnomalyTemp = enable;
}

void SimulatedSensor::injectVoltageSag(bool enable) {
    _injectAnomalyVolt = enable;
}
