#pragma once
#include <Arduino.h>

// Апаратні піни (відповідають diagram.json)
constexpr int PIN_DHT = 15;
constexpr int PIN_PRESSURE_POT = 34;
constexpr int PIN_ALERT_LED = 2;

// Значення конфігурації за замовчуванням (Wokwi-GUEST — відкрита Wi-Fi мережа симулятора)
constexpr const char* DEFAULT_WIFI_SSID = "Wokwi-GUEST";
constexpr const char* DEFAULT_WIFI_PASS = "";
constexpr const char* DEFAULT_SERVER_URL = "http://host.wokwi.internal:8000/api/v1/telemetry";
constexpr const char* DEFAULT_API_KEY = "REPLACE_WITH_YOUR_X_API_KEY";
constexpr const char* DEFAULT_DEVICE_ID = "ESP32-TEST-D557B2";

// Параметри опитування та енергозбереження
constexpr unsigned long DEFAULT_INTERVAL_MS = 10000; // 10 с
constexpr bool DEFAULT_LOW_POWER_MODE = false;

// Параметри буфера та математичної обробки
constexpr size_t MAX_BUFFER_SIZE = 32;
constexpr size_t MOVING_AVG_WINDOW = 3;
constexpr float DEW_POINT_DELTA_LIMIT = 2.0f;
constexpr float HIGH_HUMIDITY_LIMIT = 85.0f;
constexpr float MAX_TEMP_ALERT = 40.0f;
constexpr float MIN_TEMP_ALERT = -10.0f;

// NTP-сервер для формування ISO-8601 (UTC) міток часу
constexpr const char* NTP_SERVER = "pool.ntp.org";