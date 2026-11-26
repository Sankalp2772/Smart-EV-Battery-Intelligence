#pragma once

#include <Arduino.h>
#include <WiFi.h>
#include <PubSubClient.h>
#include "config.h"
#include "telemetry.h"

/**
 * @brief Manages Wi-Fi connectivity and MQTT communications for ESP32.
 * Includes non-blocking reconnection, exponential backoff, and ISO-8601 UTC NTP syncing.
 */
class MqttNetworkManager {
public:
    MqttNetworkManager();
    ~MqttNetworkManager();

    bool begin(const char* ssid = WIFI_SSID_DEFAULT,
               const char* password = WIFI_PASS_DEFAULT,
               const char* brokerHost = MQTT_BROKER_HOST_DEFAULT,
               uint16_t brokerPort = MQTT_BROKER_PORT_DEFAULT);

    void loop();
    bool isConnected();
    bool publishTelemetry(const BatteryTelemetry& telemetry);
    bool publishStatus(const char* statusMsg);

    // Time management for ISO-8601 timestamps
    bool syncNtpTime();
    bool isTimeSynced() const;
    time_t getEpochTime();

private:
    WiFiClient _wifiClient;
    PubSubClient _mqttClient;
    char _ssid[64];
    char _password[64];
    char _brokerHost[64];
    uint16_t _brokerPort;
    char _clientId[48];

    unsigned long _lastReconnectAttempt;
    unsigned long _reconnectIntervalMs;
    bool _timeSynced;

    bool connectWifi();
    bool connectMqtt();
};
