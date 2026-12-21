#pragma once
#include <DHTesp.h>

struct RawSensorData {
    float temperature;   // °C
    float humidity;      // %
    float pressureHpa;   // гПа
    bool valid;
};

class SensorManager {
public:
    SensorManager(int dhtPin, int pressurePin);
    void begin();
    RawSensorData read();

private:
    int _dhtPin;
    int _pressurePin;
    DHTesp _dht;
};