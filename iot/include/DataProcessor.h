#pragma once
#include <Arduino.h>
#include "SensorManager.h"
#include "config.h"

struct TelemetryPacket {
    String packetId;
    String recordedAt;   // ISO-8601 UTC, наприклад "2026-12-20T14:20:00Z"
    float temperature;
    float humidity;
    float pressureHpa;
    float dewPoint;
    bool localAlert;
};

class DataProcessor {
public:
    DataProcessor();
    float calculateDewPoint(float tempC, float humidityPct) const;
    TelemetryPacket process(
        const RawSensorData& raw,
        const String& deviceId,
        const String& isoTimestamp,
        unsigned long sequenceNum
    );
    void resetFilter();

private:
    float _tempHistory[MOVING_AVG_WINDOW];
    float _humHistory[MOVING_AVG_WINDOW];
    float _pressHistory[MOVING_AVG_WINDOW];
    size_t _count;
    size_t _index;

    float computeAverage(const float* arr, size_t count) const;
};