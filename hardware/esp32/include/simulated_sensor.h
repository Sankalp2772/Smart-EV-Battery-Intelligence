#pragma once

#include "sensor_interface.h"

/**
 * @brief Simulated Sensor Mode for reliable testing without physical 48V battery.
 * Generates realistic 48V Li-ion pack discharge curves, thermal rise, and driving speed variations.
 */
class SimulatedSensor : public ISensorInterface {
public:
    SimulatedSensor(const char* vehicleId = DEVICE_VEHICLE_ID);
    virtual ~SimulatedSensor() = default;

    bool begin() override;
    bool read(BatteryTelemetry& telemetry) override;
    bool hasFault() const override;
    uint16_t getFaultFlags() const override;
    const char* getModeName() const override { return "SimulatedSensor (48V)"; }

    // Simulation controls for testing anomalies
    void injectThermalAnomaly(bool enable);
    void injectVoltageSag(bool enable);

private:
    char _vehicleId[32];
    float _voltage;
    float _current;
    float _batteryTemp;
    float _ambientTemp;
    float _soc;
    float _speed;
    float _odometer;
    uint32_t _stepCount;
    uint16_t _faultFlags;
    bool _injectAnomalyTemp;
    bool _injectAnomalyVolt;
};
