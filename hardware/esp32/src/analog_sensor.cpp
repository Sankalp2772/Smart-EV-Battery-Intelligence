#include "analog_sensor.h"
#include <string.h>
#include <math.h>

#if defined(ARDUINO) && !defined(UNIT_TEST)
#include <OneWire.h>
#include <DallasTemperature.h>
static OneWire oneWire(PIN_ONEWIRE_TEMP);
static DallasTemperature ds18b20(&oneWire);
#endif

AnalogSensor::AnalogSensor(const char* vehicleId)
    : _faultFlags(FAULT_NONE),
      _filteredAdcVoltage(0.0f),
      _filteredAdcCurrent(0.0f),
      _lastValidTemp(25.0f),
      _estimatedSoc(100.0f),
      _odometer(0.0f),
      _voltageRatio(VOLTAGE_RATIO),
      _adcVref(3.3f),
      _currentZeroVoltage(CURRENT_SENSOR_ZERO_V),
      _currentSensitivity(CURRENT_SENSOR_SENSITIV) {
    strncpy(_vehicleId, vehicleId ? vehicleId : DEVICE_VEHICLE_ID, sizeof(_vehicleId) - 1);
    _vehicleId[sizeof(_vehicleId) - 1] = '\0';
}

void AnalogSensor::setVoltageCalibration(float voltageDividerRatio, float adcReferenceVoltage) {
    if (voltageDividerRatio > 1.0f) _voltageRatio = voltageDividerRatio;
    if (adcReferenceVoltage > 1.0f) _adcVref = adcReferenceVoltage;
}

void AnalogSensor::setCurrentCalibration(float zeroAmpsVoltage, float voltsPerAmpere) {
    _currentZeroVoltage = zeroAmpsVoltage;
    if (voltsPerAmpere > 0.001f) _currentSensitivity = voltsPerAmpere;
}

bool AnalogSensor::begin() {
    _faultFlags = FAULT_NONE;
    _filteredAdcVoltage = 0.0f;
    _filteredAdcCurrent = 0.0f;
    _lastValidTemp = 25.0f;

#if defined(ARDUINO) && !defined(UNIT_TEST)
    analogReadResolution(12); // ESP32 12-bit ADC (0 - 4095)
    analogSetAttenuation(ADC_11db); // Full range 0 - 3.3V / 3.6V
    pinMode(PIN_ADC_VOLTAGE, INPUT);
    pinMode(PIN_ADC_CURRENT, INPUT);

    ds18b20.begin();
    ds18b20.setResolution(11); // 0.125°C resolution, faster conversion
    ds18b20.setWaitForConversion(false);
#endif

    return true;
}

float AnalogSensor::readAdcMultiSample(uint8_t pin, uint8_t samples) {
#if defined(ARDUINO) && !defined(UNIT_TEST)
    uint32_t sum = 0;
    for (uint8_t i = 0; i < samples; i++) {
        sum += analogRead(pin);
        delayMicroseconds(50);
    }
    float avgRaw = (float)sum / (float)samples;
    // ESP32 ADC Transfer function: V = (raw / 4095) * Vref
    return (avgRaw / 4095.0f) * _adcVref;
#else
    (void)pin;
    (void)samples;
    // Mock simulation for non-target compilation
    return 2.45f;
#endif
}

float AnalogSensor::estimateSocFromVoltage(float packVoltage) {
    // 48V (14S) Linearized OCV-SOC mapping
    if (packVoltage >= BATTERY_MAX_VOLTAGE) return 100.0f;
    if (packVoltage <= BATTERY_MIN_VOLTAGE) return 0.0f;
    return ((packVoltage - BATTERY_MIN_VOLTAGE) / (BATTERY_MAX_VOLTAGE - BATTERY_MIN_VOLTAGE)) * 100.0f;
}

bool AnalogSensor::read(BatteryTelemetry& telemetry) {
    _faultFlags = FAULT_NONE;

    // 1. Voltage Acquisition
    float rawPinVolt = readAdcMultiSample(PIN_ADC_VOLTAGE, ADC_SAMPLE_COUNT);
    // Apply Exponential Moving Average (EMA) to suppress high frequency ripple
    if (_filteredAdcVoltage <= 0.01f) {
        _filteredAdcVoltage = rawPinVolt;
    } else {
        _filteredAdcVoltage = (ADC_EMA_ALPHA * rawPinVolt) + ((1.0f - ADC_EMA_ALPHA) * _filteredAdcVoltage);
    }
    float calculatedPackVoltage = _filteredAdcVoltage * _voltageRatio;

    // 2. Current Acquisition
    float rawPinCurrVolt = readAdcMultiSample(PIN_ADC_CURRENT, ADC_SAMPLE_COUNT);
    if (_filteredAdcCurrent <= 0.01f) {
        _filteredAdcCurrent = rawPinCurrVolt;
    } else {
        _filteredAdcCurrent = (ADC_EMA_ALPHA * rawPinCurrVolt) + ((1.0f - ADC_EMA_ALPHA) * _filteredAdcCurrent);
    }
    float calculatedCurrent = (_filteredAdcCurrent - _currentZeroVoltage) / _currentSensitivity;

    // 3. Temperature Acquisition (Dallas DS18B20)
    float measuredTemp = -127.0f;
#if defined(ARDUINO) && !defined(UNIT_TEST)
    ds18b20.requestTemperatures();
    float t = ds18b20.getTempCByIndex(0);
    if (t <= -127.0f || t >= 125.0f || isnan(t) || t == 85.0f) {
        // Disconnected sensor, 1-Wire bus error, or 85°C power-on-reset default
        // CRITICAL SAFETY FIX: Never silently mask hardware failure as valid temperature!
        _faultFlags |= FAULT_SENSOR_DISCONNECTED;
        measuredTemp = -127.0f; // Explicit invalid temperature indicator
    } else {
        measuredTemp = t;
        _lastValidTemp = t;
    }
#else
    measuredTemp = 28.5f;
#endif

    // 4. Threshold & Fault Evaluation
    if (calculatedPackVoltage > BATTERY_MAX_VOLTAGE) {
        _faultFlags |= FAULT_OVER_VOLTAGE;
    } else if (calculatedPackVoltage < BATTERY_MIN_VOLTAGE) {
        _faultFlags |= FAULT_UNDER_VOLTAGE;
    }

    if (measuredTemp >= BATTERY_TEMP_CUTOFF) {
        _faultFlags |= FAULT_OVER_TEMP;
    }

    // 5. Populate Telemetry Struct
    strncpy(telemetry.vehicle_id, _vehicleId, sizeof(telemetry.vehicle_id) - 1);
    telemetry.vehicle_id[sizeof(telemetry.vehicle_id) - 1] = '\0';

    telemetry.voltage = calculatedPackVoltage;
    telemetry.current = calculatedCurrent;
    telemetry.battery_temperature = measuredTemp;
    telemetry.soc = estimateSocFromVoltage(calculatedPackVoltage);
    telemetry.speed = 0.0f; // Analog mode without wheel encoder/GPS defaults to 0
    telemetry.odometer = _odometer;
    telemetry.ambient_temperature = 25.0f; // Default room ambient if without second sensor
    telemetry.fault_flags = _faultFlags;
    telemetry.sensor_healthy = !(_faultFlags & FAULT_SENSOR_DISCONNECTED);

    return (_faultFlags == FAULT_NONE);
}

bool AnalogSensor::hasFault() const {
    return _faultFlags != FAULT_NONE;
}

uint16_t AnalogSensor::getFaultFlags() const {
    return _faultFlags;
}
