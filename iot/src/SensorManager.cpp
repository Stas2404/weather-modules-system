#include "SensorManager.h"
#include <Arduino.h>

SensorManager::SensorManager(int dhtPin, int pressurePin)
    : _dhtPin(dhtPin), _pressurePin(pressurePin) {}

void SensorManager::begin() {
    _dht.setup(_dhtPin, DHTesp::DHT22);
    pinMode(_pressurePin, INPUT);
}

RawSensorData SensorManager::read() {
    RawSensorData data{0.0f, 0.0f, 1013.25f, false};

    TempAndHumidity reading = _dht.getTempAndHumidity();
    if (_dht.getStatus() != DHTesp::ERROR_NONE ||
        isnan(reading.temperature) ||
        isnan(reading.humidity)) {
        return data;
    }

    // Емуляція атмосферного тиску потенціометром (АЦП 0..4095 -> 940..1060 гПа)
    int adcRaw = analogRead(_pressurePin);
    float pressure = 940.0f + (static_cast<float>(adcRaw) / 4095.0f) * 120.0f;

    data.temperature = reading.temperature;
    data.humidity = reading.humidity;
    data.pressureHpa = pressure;
    data.valid = true;
    return data;
}