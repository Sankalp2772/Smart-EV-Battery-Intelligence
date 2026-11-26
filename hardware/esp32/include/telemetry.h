#pragma once

#include <Arduino.h>
#include <ArduinoJson.h>

/**
 * @brief Telemetry data structure adhering to the backend's TelemetryCreate schema.
 */
struct BatteryTelemetry {
    char vehicle_id[32];
    char timestamp[32];          // ISO-8601 UTC formatted string (YYYY-MM-DDTHH:MM:SSZ)
    float voltage;               // Volts (e.g., 42.0V - 58.8V)
    float current;               // Amperes (positive=discharge, negative=charge/regen)
    float battery_temperature;   // Degrees Celsius
    float soc;                   // State of Charge (0.0% - 100.0%)
    float speed;                 // km/h
    float odometer;              // km
    float ambient_temperature;   // Degrees Celsius
    uint16_t fault_flags;        // Bitfield of fault conditions
    bool sensor_healthy;         // Diagnostic health state
};

/**
 * @brief Serializes a BatteryTelemetry struct into a JSON string formatted for MQTT.
 * 
 * Target Output Schema:
 * {
 *   "vehicle_id": "ESP32-EV-001",
 *   "timestamp": "2026-11-26T08:30:00Z",
 *   "voltage": 52.4,
 *   "current": 12.5,
 *   "battery_temperature": 31.2,
 *   "soc": 78.0,
 *   "speed": 35.0,
 *   "odometer": 120.4,
 *   "ambient_temperature": 28.0
 * }
 * 
 * @param telemetry Telemetry data reference.
 * @param outputBuffer Character buffer to store formatted JSON.
 * @param bufferSize Size of the output buffer.
 * @return size_t Length of serialized string, or 0 on failure.
 */
size_t serializeTelemetryJson(const BatteryTelemetry& telemetry, char* outputBuffer, size_t bufferSize);

/**
 * @brief Formats current epoch time or millis into ISO-8601 UTC timestamp string.
 * 
 * @param epochSeconds Epoch time in seconds (from NTP).
 * @param buffer Character array of at least 25 bytes.
 */
void formatIso8601Timestamp(time_t epochSeconds, char* buffer, size_t bufferSize);
