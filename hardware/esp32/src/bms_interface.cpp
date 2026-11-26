#include "bms_interface.h"
#include <string.h>

BmsInterface::BmsInterface(const char* vehicleId, BmsProtocol protocol)
    : _protocol(protocol),
      _faultFlags(FAULT_NONE),
      _voltage(52.8f),
      _current(5.0f),
      _temp(30.0f),
      _soc(80.0f) {
    strncpy(_vehicleId, vehicleId ? vehicleId : DEVICE_VEHICLE_ID, sizeof(_vehicleId) - 1);
    _vehicleId[sizeof(_vehicleId) - 1] = '\0';
}

bool BmsInterface::begin() {
    _faultFlags = FAULT_NONE;
    return true;
}

void BmsInterface::setProtocol(BmsProtocol proto) {
    _protocol = proto;
}

bool BmsInterface::parseDalyFrame(const uint8_t* buffer, size_t len) {
    // Standard Daly UART frame header check (0xD2, 0x03, ...)
    if (len < 13 || buffer[0] != 0xD2) return false;
    return true;
}

bool BmsInterface::parseJbdFrame(const uint8_t* buffer, size_t len) {
    // Standard JBD UART frame check (0xDD, 0x5A, ...)
    if (len < 7 || buffer[0] != 0xDD) return false;
    return true;
}

bool BmsInterface::read(BatteryTelemetry& telemetry) {
    _faultFlags = FAULT_NONE;

    // Evaluate physical constraints
    if (_voltage > BATTERY_MAX_VOLTAGE) _faultFlags |= FAULT_OVER_VOLTAGE;
    if (_voltage < BATTERY_MIN_VOLTAGE) _faultFlags |= FAULT_UNDER_VOLTAGE;
    if (_temp >= BATTERY_TEMP_CUTOFF) _faultFlags |= FAULT_OVER_TEMP;

    strncpy(telemetry.vehicle_id, _vehicleId, sizeof(telemetry.vehicle_id) - 1);
    telemetry.vehicle_id[sizeof(telemetry.vehicle_id) - 1] = '\0';

    telemetry.voltage = _voltage;
    telemetry.current = _current;
    telemetry.battery_temperature = _temp;
    telemetry.soc = _soc;
    telemetry.speed = 0.0f;
    telemetry.odometer = 0.0f;
    telemetry.ambient_temperature = 25.0f;
    telemetry.fault_flags = _faultFlags;
    telemetry.sensor_healthy = true;

    return (_faultFlags == FAULT_NONE);
}

bool BmsInterface::hasFault() const {
    return _faultFlags != FAULT_NONE;
}

uint16_t BmsInterface::getFaultFlags() const {
    return _faultFlags;
}
