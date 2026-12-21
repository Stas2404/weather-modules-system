#include "DataProcessor.h"
#include <cmath>

DataProcessor::DataProcessor() : _count(0), _index(0) {
    resetFilter();
}

void DataProcessor::resetFilter() {
    _count = 0;
    _index = 0;
    for (size_t i = 0; i < MOVING_AVG_WINDOW; ++i) {
        _tempHistory[i] = 0.0f;
        _humHistory[i] = 0.0f;
        _pressHistory[i] = 0.0f;
    }
}

float DataProcessor::computeAverage(const float* arr, size_t count) const {
    if (count == 0) return 0.0f;
    float sum = 0.0f;
    for (size_t i = 0; i < count; ++i) {
        sum += arr[i];
    }
    return sum / static_cast<float>(count);
}

float DataProcessor::calculateDewPoint(float tempC, float humidityPct) const {
    // Формула Магнуса-Тетенса
    if (humidityPct <= 0.0f) {
        return tempC - 50.0f;
    }
    constexpr float a = 17.27f;
    constexpr float b = 237.7f;
    float alpha = ((a * tempC) / (b + tempC)) + std::log(humidityPct / 100.0f);
    return (b * alpha) / (a - alpha);
}

TelemetryPacket DataProcessor::process(
    const RawSensorData& raw,
    const String& deviceId,
    const String& isoTimestamp,
    unsigned long sequenceNum
) {
    // Ковзне середнє для згладжування шумів датчика
    _tempHistory[_index] = raw.temperature;
    _humHistory[_index] = raw.humidity;
    _pressHistory[_index] = raw.pressureHpa;

    _index = (_index + 1) % MOVING_AVG_WINDOW;
    if (_count < MOVING_AVG_WINDOW) {
        _count++;
    }

    float avgTemp = roundf(computeAverage(_tempHistory, _count) * 100.0f) / 100.0f;
    float avgHum = roundf(computeAverage(_humHistory, _count) * 100.0f) / 100.0f;
    float avgPress = roundf(computeAverage(_pressHistory, _count) * 100.0f) / 100.0f;
    float dewPoint = roundf(calculateDewPoint(avgTemp, avgHum) * 100.0f) / 100.0f;

    bool condensationRisk = (avgHum >= HIGH_HUMIDITY_LIMIT) &&
                            ((avgTemp - dewPoint) <= DEW_POINT_DELTA_LIMIT);
    bool tempOutOfRange = (avgTemp > MAX_TEMP_ALERT) || (avgTemp < MIN_TEMP_ALERT);

    TelemetryPacket pkt;
    pkt.packetId = deviceId + "-" + String(sequenceNum) + "-" + String(millis());
    pkt.recordedAt = isoTimestamp;
    pkt.temperature = avgTemp;
    pkt.humidity = avgHum;
    pkt.pressureHpa = avgPress;
    pkt.dewPoint = dewPoint;
    pkt.localAlert = condensationRisk || tempOutOfRange;

    return pkt;
}