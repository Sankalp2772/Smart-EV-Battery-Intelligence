#pragma once

#include "sensor_interface.h"
#include "config.h"

/**
 * @brief Analog Sensor Mode for physical hardware telemetry acquisition.
 * Acquires:
 * - Pack Voltage via calibrated resistor divider (R1=100k, R2=4.7k)
 * - Current via ACS712 / Hall Sensor with zero-offset calibration
 * - Battery Temperature via Dallas DS18B20 1-Wire Digital Sensor
 * 
 * Features oversampling, noise filtering (EMA), and hardware disconnection detection.
 */
class AnalogSensor : public ISensorInterface {
public:
    AnalogSensor(const char* vehicleId = DEVICE_VEHICLE_ID);
    virtual ~AnalogSensor() = default;

    bool begin() override;
    bool read(BatteryTelemetry& telemetry) override;
    bool hasFault() const override;
    uint16_t getFaultFlags() const override;
    const char* getModeName() const override { return "AnalogSensor (Hardware)"; }

    // Calibration setters
    void setVoltageCalibration(float voltageDividerRatio, float adcReferenceVoltage);
    void setCurrentCalibration(float zeroAmpsVoltage, float voltsPerAmpere);

private:
    char _vehicleId[32];
    uint16_t _faultFlags;
    
    // Filter states
    float _filteredAdcVoltage;
    float _filteredAdcCurrent;
    float _lastValidTemp;
    float _estimatedSoc;
    float _odometer;

    // Calibration constants
    float _voltageRatio;
    float _adcVref;
    float _currentZeroVoltage;
    float _currentSensitivity;

    float readAdcMultiSample(uint8_t pin, uint8_t samples);
    float estimateSocFromVoltage(float packVoltage);
};
