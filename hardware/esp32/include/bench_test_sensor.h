#pragma once

#include "sensor_interface.h"
#include "config.h"

/**
 * @brief Test scenarios available in BENCH_TEST mode.
 * Allows deterministic validation of normal acquisition, calibration,
 * and edge/fault conditions without an actual battery.
 */
enum BenchScenario {
    BENCH_SCENARIO_NOMINAL        = 0, // Safe mid-range values (51.8V, 5.0A, 28°C)
    BENCH_SCENARIO_VOLTAGE_CALIB  = 1, // Sweeps low-voltage test inputs (e.g., 10V, 20V, 30V, 48V)
    BENCH_SCENARIO_CURRENT_ZERO   = 2, // Validates zero-current offset & noise floor
    BENCH_SCENARIO_CURRENT_BIDIR  = 3, // Validates charge (regen negative) and discharge (positive)
    BENCH_SCENARIO_TEMP_FAULT     = 4, // Emulates DS18B20 disconnect (-127°C) & verifies rejection
    BENCH_SCENARIO_OVER_VOLTAGE   = 5, // Above max threshold (> 58.8V)
    BENCH_SCENARIO_UNDER_VOLTAGE  = 6, // Below cutoff (< 42.0V)
    BENCH_SCENARIO_OVER_TEMP      = 7  // At/above cutoff (>= 60.0°C)
};

/**
 * @brief Isolated Bench Test Sensor Driver.
 * 
 * Provides controlled, deterministic sensor inputs for bench calibration and testing.
 * Strictly flags data provenance as "bench_test" so simulated/bench telemetry can NEVER
 * be mistaken for physical road measurements.
 */
class BenchTestSensor : public ISensorInterface {
public:
    BenchTestSensor(const char* vehicleId = DEVICE_VEHICLE_ID);
    virtual ~BenchTestSensor() = default;

    bool begin() override;
    bool read(BatteryTelemetry& telemetry) override;
    bool hasFault() const override;
    uint16_t getFaultFlags() const override;
    const char* getModeName() const override { return "BenchTestSensor (Isolated)"; }

    // Bench control methods
    void setScenario(BenchScenario scenario);
    BenchScenario getScenario() const { return _scenario; }
    
    // Controlled manual input injection (for low-voltage power supply calibration)
    void injectTestInputs(float voltage, float current, float temperature, bool sensorDisconnected = false);

    // Dynamic calibration coefficients
    void setVoltageCalibration(float offset, float gain);
    void setCurrentCalibration(float zeroAmpsOffsetVolts, float sensitivityVoltsPerAmp);

    // Calibration getters
    float getVoltageGain() const { return _voltageGain; }
    float getVoltageOffset() const { return _voltageOffset; }
    float getCurrentZeroOffset() const { return _currentZeroOffset; }
    float getCurrentSensitivity() const { return _currentSensitivity; }

private:
    char _vehicleId[32];
    BenchScenario _scenario;
    uint16_t _faultFlags;
    uint32_t _stepCount;

    // Injected / target values
    float _injectedVoltage;
    float _injectedCurrent;
    float _injectedTemp;
    bool _disconnected;

    // Calibration parameters
    float _voltageGain;
    float _voltageOffset;
    float _currentZeroOffset;
    float _currentSensitivity;
};
