#pragma once

#include "sensor_interface.h"

/**
 * @brief Extensible BMS Interface for future UART / RS485 / CAN communication protocols
 * (e.g., Daly BMS, JBD/Overkill Solar, ANT BMS, or CAN 2.0B).
 * 
 * Provides parsing structure and hooks so physical digital BMS hardware
 * can be integrated without modifying the telemetry or MQTT pipelines.
 */
class BmsInterface : public ISensorInterface {
public:
    enum BmsProtocol {
        PROTOCOL_MOCK = 0,
        PROTOCOL_DALY_UART = 1,
        PROTOCOL_JBD_UART  = 2,
        PROTOCOL_CAN_BUS   = 3
    };

    BmsInterface(const char* vehicleId = DEVICE_VEHICLE_ID, BmsProtocol protocol = PROTOCOL_MOCK);
    virtual ~BmsInterface() = default;

    bool begin() override;
    bool read(BatteryTelemetry& telemetry) override;
    bool hasFault() const override;
    uint16_t getFaultFlags() const override;
    const char* getModeName() const override { return "BmsInterface (Digital)"; }

    // Protocol configuration
    void setProtocol(BmsProtocol proto);

private:
    char _vehicleId[32];
    BmsProtocol _protocol;
    uint16_t _faultFlags;
    float _voltage;
    float _current;
    float _temp;
    float _soc;

    bool parseDalyFrame(const uint8_t* buffer, size_t len);
    bool parseJbdFrame(const uint8_t* buffer, size_t len);
};
