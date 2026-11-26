#pragma once

#include <Arduino.h>

// ==============================================================================
// SMART EV BATTERY INTELLIGENCE - FIRMWARE CONFIGURATION
// Target Architecture: ESP32-WROOM-32 / NodeMCU-32S
// Target Battery Profile: 48V (14S Li-ion / LiFePO4 pack)
// ==============================================================================

// ------------------------------------------------------------------------------
// OPERATIONAL SENSOR MODES
// ------------------------------------------------------------------------------
enum SensorMode {
    SENSOR_MODE_SIMULATED   = 0, // Generates realistic 48V battery dynamics without physical sensors
    SENSOR_MODE_ANALOG      = 1, // Voltage divider, Hall-effect current, DS18B20 1-Wire
    SENSOR_MODE_BMS         = 2, // Extensible BMS UART/RS485/CAN communication interface
    SENSOR_MODE_BENCH_TEST  = 3  // Dedicated isolated bench validation & calibration test mode
};

// Default mode selection (can be switched via compile-time flag or config)
#ifndef ACTIVE_SENSOR_MODE
#define ACTIVE_SENSOR_MODE SENSOR_MODE_SIMULATED
#endif

// ------------------------------------------------------------------------------
// DEVICE IDENTITY & MQTT TOPIC CONTRACT
// ------------------------------------------------------------------------------
#define DEVICE_VEHICLE_ID         "ESP32-EV-001"
#define MQTT_TOPIC_TELEMETRY      "smart-ev/telemetry/" DEVICE_VEHICLE_ID
#define MQTT_TOPIC_STATUS         "smart-ev/status/" DEVICE_VEHICLE_ID
#define MQTT_CLIENT_ID_PREFIX     "ESP32_BMS_NODE_"

// ------------------------------------------------------------------------------
// NETWORK & MQTT BROKER CONFIGURATION
// ------------------------------------------------------------------------------
#define WIFI_SSID_DEFAULT         "Your_WiFi_SSID"
#define WIFI_PASS_DEFAULT         "Your_WiFi_Password"
#define WIFI_CONNECT_TIMEOUT_MS   15000

#define MQTT_BROKER_HOST_DEFAULT  "192.168.1.100"  // Local Mosquitto IP or host
#define MQTT_BROKER_PORT_DEFAULT  1883
#define MQTT_BUFFER_SIZE          1024
#define MQTT_KEEPALIVE_SEC        30
#define MQTT_PUBLISH_INTERVAL_MS  2000   // 0.5 Hz / 2 sec cadence

// ------------------------------------------------------------------------------
// BATTERY CHEMISTRY PROFILES (14S Li-ion vs 16S LiFePO4)
// Keep voltage and thermal bounds chemistry-specific and profile-driven.
// ------------------------------------------------------------------------------
#define CHEMISTRY_14S_LIION       1   // 14S NMC/LCO/LMO (3.7V nom, 3.0V min, 4.2V max)
#define CHEMISTRY_16S_LIFEPO4     2   // 16S LFP (3.2V nom, 2.5V min, 3.65V max)

#ifndef TARGET_BATTERY_CHEMISTRY
#define TARGET_BATTERY_CHEMISTRY  CHEMISTRY_14S_LIION
#endif

#if (TARGET_BATTERY_CHEMISTRY == CHEMISTRY_14S_LIION)
// 14S Li-ion Configuration
#define BATTERY_CHEMISTRY_NAME    "14S Li-ion"
#define BATTERY_NOMINAL_VOLTAGE   51.8f  // 14 * 3.7V
#define BATTERY_MAX_VOLTAGE       58.8f  // 14 * 4.2V
#define BATTERY_MIN_VOLTAGE       42.0f  // 14 * 3.0V
#define BATTERY_TEMP_WARNING      50.0f  // 50°C Warning
#define BATTERY_TEMP_CUTOFF       60.0f  // 60°C Critical Thermal Cutoff
#elif (TARGET_BATTERY_CHEMISTRY == CHEMISTRY_16S_LIFEPO4)
// 16S LiFePO4 (LFP) Configuration
#define BATTERY_CHEMISTRY_NAME    "16S LiFePO4"
#define BATTERY_NOMINAL_VOLTAGE   51.2f  // 16 * 3.2V
#define BATTERY_MAX_VOLTAGE       58.4f  // 16 * 3.65V (Upper limit)
#define BATTERY_MIN_VOLTAGE       40.0f  // 16 * 2.5V (Lower cut-off)
#define BATTERY_TEMP_WARNING      55.0f  // 55°C Warning
#define BATTERY_TEMP_CUTOFF       65.0f  // 65°C Thermal Cutoff
#else
#error "Unsupported TARGET_BATTERY_CHEMISTRY configured!"
#endif

// ------------------------------------------------------------------------------
// ANALOG HARDWARE PINOUT & ELECTRICAL TRANSLATION
// IMPORTANT: NEVER CONNECT 48V DIRECTLY TO ESP32 GPIO.
// USE RESISTOR DIVIDER + BUFFER/ZENER CLAMP.
// ------------------------------------------------------------------------------
#define PIN_ADC_VOLTAGE           34     // ADC1 Channel 6 (Input only)
#define PIN_ADC_CURRENT           35     // ADC1 Channel 7 (Input only)
#define PIN_ONEWIRE_TEMP          4      // GPIO 4 (DS18B20 Data Line with 4.7k pullup)
#define PIN_LED_STATUS            2      // Onboard status LED

// Resistor Voltage Divider:
// R1 = 100k Ohm, R2 = 4.7k Ohm => Division Ratio = R2 / (R1 + R2) = 4.7 / 104.7 = 0.04489
// Max measurable input = 3.3V / 0.04489 = ~73.5V (Safe for 58.8V max pack)
#define VOLTAGE_DIVIDER_R1_OHMS   100000.0f
#define VOLTAGE_DIVIDER_R2_OHMS   4700.0f
#define VOLTAGE_RATIO             ((VOLTAGE_DIVIDER_R1_OHMS + VOLTAGE_DIVIDER_R2_OHMS) / VOLTAGE_DIVIDER_R2_OHMS)

// Current Sensor: ACS712-30A or Hall Sensor
// Sensitivity: 66 mV/A for ACS712-30A (or 40 mV/A for 50A variant)
// Quiescent output: Vcc/2 = 2.5V (or 1.65V if 3.3V powered/conditioned)
#define CURRENT_SENSOR_ZERO_V     1.65f  // Zero-current offset voltage (volts)
#define CURRENT_SENSOR_SENSITIV   0.040f // Volts per Ampere (e.g., 40mV/A for 50A)

// ESP32 ADC Multi-sampling and Moving Average
#define ADC_SAMPLE_COUNT          32     // Oversampling count
#define ADC_EMA_ALPHA             0.15f  // Exponential Moving Average filter smoothing factor

// ------------------------------------------------------------------------------
// FAULT & DIAGNOSTIC CODES
// ------------------------------------------------------------------------------
#define FAULT_NONE                0x00
#define FAULT_OVER_VOLTAGE        0x01
#define FAULT_UNDER_VOLTAGE       0x02
#define FAULT_OVER_TEMP           0x04
#define FAULT_SENSOR_DISCONNECTED 0x08
#define FAULT_ADC_OUT_OF_RANGE    0x10
