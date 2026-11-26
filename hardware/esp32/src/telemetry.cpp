#include "telemetry.h"
#include <time.h>
#include <stdio.h>

void formatIso8601Timestamp(time_t epochSeconds, char* buffer, size_t bufferSize) {
    if (buffer == nullptr || bufferSize < 21) {
        return;
    }
    struct tm timeinfo;
    gmtime_r(&epochSeconds, &timeinfo);
    strftime(buffer, bufferSize, "%Y-%m-%dT%H:%M:%SZ", &timeinfo);
}

size_t serializeTelemetryJson(const BatteryTelemetry& telemetry, char* outputBuffer, size_t bufferSize) {
    if (outputBuffer == nullptr || bufferSize == 0) {
        return 0;
    }

    // StaticJsonDocument / JsonDocument depending on ArduinoJson 7
    JsonDocument doc;

    doc["vehicle_id"] = telemetry.vehicle_id;
    doc["timestamp"] = telemetry.timestamp;
    
    // Round floats cleanly to 2 decimal places to avoid floating point jitter
    doc["voltage"] = roundf(telemetry.voltage * 100.0f) / 100.0f;
    doc["current"] = roundf(telemetry.current * 100.0f) / 100.0f;
    doc["battery_temperature"] = roundf(telemetry.battery_temperature * 100.0f) / 100.0f;
    doc["soc"] = roundf(telemetry.soc * 10.0f) / 10.0f;
    doc["speed"] = roundf(telemetry.speed * 10.0f) / 10.0f;
    doc["odometer"] = roundf(telemetry.odometer * 100.0f) / 100.0f;
    doc["ambient_temperature"] = roundf(telemetry.ambient_temperature * 10.0f) / 10.0f;

    // Optional diagnostic fields
    if (telemetry.fault_flags != 0) {
        doc["fault_flags"] = telemetry.fault_flags;
    }

    size_t written = serializeJson(doc, outputBuffer, bufferSize);
    return written;
}
