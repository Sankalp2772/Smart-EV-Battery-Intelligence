#include <Arduino.h>
#include "config.h"
#include "telemetry.h"
#include "simulated_sensor.h"
#include "analog_sensor.h"
#include "bench_test_sensor.h"
#include "bms_interface.h"
#include "mqtt_client.h"

// ==============================================================================
// APPLICATION GLOBALS
// ==============================================================================
static MqttNetworkManager networkManager;
static ISensorInterface* activeSensor = nullptr;

#if (ACTIVE_SENSOR_MODE == SENSOR_MODE_SIMULATED)
static SimulatedSensor simulatedSensor(DEVICE_VEHICLE_ID);
#elif (ACTIVE_SENSOR_MODE == SENSOR_MODE_ANALOG)
static AnalogSensor analogSensor(DEVICE_VEHICLE_ID);
#elif (ACTIVE_SENSOR_MODE == SENSOR_MODE_BENCH_TEST)
static BenchTestSensor benchSensor(DEVICE_VEHICLE_ID);
#else
static BmsInterface bmsInterface(DEVICE_VEHICLE_ID);
#endif

static unsigned long lastPublishTime = 0;
static uint32_t publishSequence = 0;

void setup() {
    Serial.begin(115200);
    delay(1000);

    Serial.println("\n========================================================");
    Serial.println("  SMART EV BATTERY INTELLIGENCE - ESP32 FIRMWARE NODE   ");
    Serial.println("  Target Battery: 48V (Min: 42.0V, Max: 58.8V, Cutoff: 60C)");
    Serial.println("========================================================");

    pinMode(PIN_LED_STATUS, OUTPUT);
    digitalWrite(PIN_LED_STATUS, LOW);

    // Select Active Sensor Implementation
#if (ACTIVE_SENSOR_MODE == SENSOR_MODE_SIMULATED)
    activeSensor = &simulatedSensor;
    Serial.println("[MODE] Running in SIMULATED SENSOR MODE (Realistic 48V Dynamics)");
#elif (ACTIVE_SENSOR_MODE == SENSOR_MODE_ANALOG)
    activeSensor = &analogSensor;
    Serial.println("[MODE] Running in PHYSICAL ANALOG MODE (ADC Divider + ACS712 + DS18B20)");
#elif (ACTIVE_SENSOR_MODE == SENSOR_MODE_BENCH_TEST)
    activeSensor = &benchSensor;
    Serial.println("[MODE] Running in ISOLATED BENCH TEST MODE (Deterministic Test Scenarios)");
#else
    activeSensor = &bmsInterface;
    Serial.println("[MODE] Running in DIGITAL BMS COMMUNICATION MODE");
#endif

    if (!activeSensor->begin()) {
        Serial.println("[ERROR] Sensor interface initialization failed!");
    } else {
        Serial.printf("[INIT] Sensor initialized: %s\n", activeSensor->getModeName());
    }

    // Initialize Network and MQTT
    networkManager.begin(
        WIFI_SSID_DEFAULT,
        WIFI_PASS_DEFAULT,
        MQTT_BROKER_HOST_DEFAULT,
        MQTT_BROKER_PORT_DEFAULT
    );
}

void loop() {
    // Maintain Wi-Fi and MQTT connectivity loops
    networkManager.loop();

    unsigned long now = millis();
    if (now - lastPublishTime >= MQTT_PUBLISH_INTERVAL_MS) {
        lastPublishTime = now;
        publishSequence++;

        BatteryTelemetry telemetry;
        memset(&telemetry, 0, sizeof(BatteryTelemetry));

        // Format ISO-8601 UTC timestamp
        time_t currentTime = networkManager.getEpochTime();
        if (currentTime > 0) {
            formatIso8601Timestamp(currentTime, telemetry.timestamp, sizeof(telemetry.timestamp));
        } else {
            // Unsynchronized time: leave empty so backend assigns fresh server UTC
            // or mark clearly so stale checks don't accept pseudo-hardcoded drift
            telemetry.timestamp[0] = '\0';
        }

        // Read sensor values
        bool healthy = activeSensor->read(telemetry);

        // Visual LED toggle
        digitalWrite(PIN_LED_STATUS, (publishSequence % 2 == 0) ? HIGH : LOW);

        if (!healthy) {
            Serial.printf("[WARN] Fault detected in battery frame: Flags=0x%02X\n", activeSensor->getFaultFlags());
        }

        // If sensor is in fault condition (disconnected/out of bounds), do NOT publish false plausible data
        if (activeSensor->getFaultFlags() & FAULT_SENSOR_DISCONNECTED) {
            Serial.println("[ERROR] Physical sensor disconnected! Refusing to publish plausible telemetry.");
            networkManager.publishStatus("{\"status\": \"sensor_fault\", \"reason\": \"sensor_disconnected\"}");
            return;
        }

        // Publish over MQTT
        if (networkManager.isConnected()) {
            networkManager.publishTelemetry(telemetry);
        } else {
            Serial.println("[INFO] MQTT disconnected; frame logged locally.");
        }
    }
}
