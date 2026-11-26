#include "mqtt_client.h"
#include <time.h>

MqttNetworkManager::MqttNetworkManager()
    : _mqttClient(_wifiClient),
      _brokerPort(MQTT_BROKER_PORT_DEFAULT),
      _lastReconnectAttempt(0),
      _reconnectIntervalMs(2000),
      _timeSynced(false) {
    snprintf(_clientId, sizeof(_clientId), "%s%08X", MQTT_CLIENT_ID_PREFIX, (uint32_t)ESP.getEfuseMac());
}

MqttNetworkManager::~MqttNetworkManager() {}

bool MqttNetworkManager::begin(const char* ssid, const char* password, const char* brokerHost, uint16_t brokerPort) {
    if (ssid) strncpy(_ssid, ssid, sizeof(_ssid) - 1);
    if (password) strncpy(_password, password, sizeof(_password) - 1);
    if (brokerHost) strncpy(_brokerHost, brokerHost, sizeof(_brokerHost) - 1);
    _brokerPort = brokerPort;

    _mqttClient.setServer(_brokerHost, _brokerPort);
    _mqttClient.setBufferSize(MQTT_BUFFER_SIZE);
    _mqttClient.setKeepAlive(MQTT_KEEPALIVE_SEC);

    Serial.printf("[NET] Connecting to Wi-Fi SSID: %s\n", _ssid);
    connectWifi();

    if (WiFi.status() == WL_CONNECTED) {
        syncNtpTime();
        connectMqtt();
    }
    return true;
}

bool MqttNetworkManager::connectWifi() {
    WiFi.mode(WIFI_STA);
    WiFi.begin(_ssid, _password);

    unsigned long start = millis();
    while (WiFi.status() != WL_CONNECTED && (millis() - start) < WIFI_CONNECT_TIMEOUT_MS) {
        delay(250);
        Serial.print(".");
    }
    Serial.println();

    if (WiFi.status() == WL_CONNECTED) {
        Serial.printf("[NET] Wi-Fi Connected. IP: %s\n", WiFi.localIP().toString().c_str());
        return true;
    } else {
        Serial.println("[NET] Wi-Fi connection timed out. Will retry non-blockingly.");
        return false;
    }
}

bool MqttNetworkManager::syncNtpTime() {
    // Configure NTP for UTC time
    configTime(0, 0, "pool.ntp.org", "time.nist.gov");
    Serial.println("[TIME] Synchronizing UTC time via NTP...");

    time_t now = time(nullptr);
    unsigned long start = millis();
    while (now < 100000 && (millis() - start) < 5000) {
        delay(200);
        now = time(nullptr);
    }

    if (now > 100000) {
        _timeSynced = true;
        char buf[32];
        formatIso8601Timestamp(now, buf, sizeof(buf));
        Serial.printf("[TIME] UTC Clock synced: %s\n", buf);
        return true;
    } else {
        Serial.println("[TIME] NTP sync timed out. Defaulting to local counter.");
        return false;
    }
}

bool MqttNetworkManager::isTimeSynced() const {
    return _timeSynced;
}

time_t MqttNetworkManager::getEpochTime() {
    if (_timeSynced) {
        return time(nullptr);
    }
    // Return 0 if not yet synced with NTP so the caller can handle un-synced state
    return 0;
}

bool MqttNetworkManager::connectMqtt() {
    if (_mqttClient.connected()) return true;

    Serial.printf("[MQTT] Connecting to broker %s:%d as '%s'...\n", _brokerHost, _brokerPort, _clientId);

    // LWT (Last Will and Testament) payload
    char willTopic[64];
    snprintf(willTopic, sizeof(willTopic), "smart-ev/status/%s", DEVICE_VEHICLE_ID);
    const char* willMsg = "{\"status\": \"offline\", \"reason\": \"connection_lost\"}";

    if (_mqttClient.connect(_clientId, willTopic, 1, true, willMsg)) {
        Serial.println("[MQTT] Connected to broker successfully.");
        _reconnectIntervalMs = 2000; // Reset backoff

        publishStatus("{\"status\": \"online\", \"firmware\": \"esp32-v1.0.0\"}");
        return true;
    } else {
        Serial.printf("[MQTT] Broker connection failed, state=%d. Retrying in %lu ms\n", 
                      _mqttClient.state(), _reconnectIntervalMs);
        return false;
    }
}

void MqttNetworkManager::loop() {
    if (WiFi.status() != WL_CONNECTED) {
        if (millis() - _lastReconnectAttempt > 10000) {
            _lastReconnectAttempt = millis();
            connectWifi();
        }
        return;
    }

    if (!_mqttClient.connected()) {
        if (millis() - _lastReconnectAttempt > _reconnectIntervalMs) {
            _lastReconnectAttempt = millis();
            if (connectMqtt()) {
                _reconnectIntervalMs = 2000;
            } else {
                // Exponential backoff up to 30 seconds
                _reconnectIntervalMs = min(_reconnectIntervalMs * 2, 30000UL);
            }
        }
    } else {
        _mqttClient.loop();
    }
}

bool MqttNetworkManager::isConnected() {
    return _mqttClient.connected();
}

bool MqttNetworkManager::publishTelemetry(const BatteryTelemetry& telemetry) {
    if (!_mqttClient.connected()) return false;

    char jsonBuffer[MQTT_BUFFER_SIZE];
    size_t len = serializeTelemetryJson(telemetry, jsonBuffer, sizeof(jsonBuffer));
    if (len == 0) {
        Serial.println("[MQTT] Failed to serialize telemetry JSON.");
        return false;
    }

    char topic[64];
    snprintf(topic, sizeof(topic), "smart-ev/telemetry/%s", telemetry.vehicle_id);

    bool pubOk = _mqttClient.publish(topic, jsonBuffer, false);
    if (pubOk) {
        Serial.printf("[MQTT] Published %u bytes to '%s': %s\n", len, topic, jsonBuffer);
    } else {
        Serial.printf("[MQTT] Publish failed on topic '%s'\n", topic);
    }
    return pubOk;
}

bool MqttNetworkManager::publishStatus(const char* statusMsg) {
    if (!_mqttClient.connected() || !statusMsg) return false;

    char topic[64];
    snprintf(topic, sizeof(topic), "smart-ev/status/%s", DEVICE_VEHICLE_ID);
    return _mqttClient.publish(topic, statusMsg, true);
}
