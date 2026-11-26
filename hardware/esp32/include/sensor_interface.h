#pragma once

#include "telemetry.h"
#include "config.h"

/**
 * @brief Abstract Sensor Interface for modular telemetry acquisition.
 * Supports Simulated, Analog, and BMS implementations.
 */
class ISensorInterface {
public:
    virtual ~ISensorInterface() = default;

    /**
     * @brief Initializes physical or virtual sensor peripherals.
     * @return true if initialization succeeded, false otherwise.
     */
    virtual bool begin() = 0;

    /**
     * @brief Acquires a fresh snapshot of battery telemetry.
     * @param telemetry Output struct populated with validated readings.
     * @return true if readings are within physical validity bounds, false if fault detected.
     */
    virtual bool read(BatteryTelemetry& telemetry) = 0;

    /**
     * @brief Checks if the sensor subsystem is currently in a fault state.
     */
    virtual bool hasFault() const = 0;

    /**
     * @brief Returns active fault bitmask.
     */
    virtual uint16_t getFaultFlags() const = 0;

    /**
     * @brief Returns human-readable name of sensor mode.
     */
    virtual const char* getModeName() const = 0;
};
