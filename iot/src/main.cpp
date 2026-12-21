#include <Arduino.h>
#include "BufferStorage.h"
#include "ConfigManager.h"
#include "DataProcessor.h"
#include "ApiClient.h"
#include "SensorManager.h"
#include "config.h"

SensorManager sensors(PIN_DHT, PIN_PRESSURE_POT);
DataProcessor processor;
BufferStorage buffer;
ApiClient network;
ConfigManager configMgr;

DeviceConfig deviceCfg;
unsigned long lastSampleTime = 0;
unsigned long sequenceNum = 1;

void setup() {
    Serial.begin(115200);
    delay(500);

    pinMode(PIN_ALERT_LED, OUTPUT);
    digitalWrite(PIN_ALERT_LED, LOW);

    Serial.println("\n[SYS] Запуск IoT-клієнта Weather Modules System...");

    configMgr.begin();
    deviceCfg = configMgr.load();
    configMgr.printConfig(deviceCfg);

    sensors.begin();

    if (network.connectWiFi(deviceCfg.wifiSsid, deviceCfg.wifiPass)) {
        network.syncTime();
    }
}

void loop() {
    bool shouldReboot = false;
    configMgr.handleSerialCommand(deviceCfg, shouldReboot);
    if (shouldReboot) {
        delay(300);
        ESP.restart();
    }

    unsigned long now = millis();
    if (now - lastSampleTime < deviceCfg.intervalMs) {
        return;
    }
    lastSampleTime = now;

    // Зчитування даних із датчиків
    RawSensorData raw = sensors.read();
    if (!raw.valid) {
        Serial.println("[SENSOR] Помилка зчитування DHT22, повтор у наступному циклі.");
        return;
    }

    // Математична обробка (ковзне середнє + точка роси + локальні аномалії)
    String ts = network.getIsoTimestamp();
    TelemetryPacket pkt = processor.process(raw, deviceCfg.deviceId, ts, sequenceNum++);

    digitalWrite(PIN_ALERT_LED, pkt.localAlert ? HIGH : LOW);

    Serial.printf(
        "[DATA] #%lu T=%.2f°C, RH=%.2f%%, P=%.2f гПа, Td=%.2f°C, Alert=%s\r\n",
        sequenceNum - 1,
        pkt.temperature,
        pkt.humidity,
        pkt.pressureHpa,
        pkt.dewPoint,
        pkt.localAlert ? "YES" : "NO"
    );

    // Збереження у кільцевий буфер перед відправкою
    buffer.push(pkt);

    // Спроба відправити увесь буфер на FastAPI
    if (!network.isConnected()) {
        Serial.printf("[NET] Немає Wi-Fi. У буфері: %u пакетів.\r\n", static_cast<unsigned>(buffer.size()));
        network.connectWiFi(deviceCfg.wifiSsid, deviceCfg.wifiPass, 5000);
    }

    if (network.isConnected() && !buffer.isEmpty()) {
        TelemetryPacket batch[MAX_BUFFER_SIZE];
        size_t count = buffer.copyAll(batch, MAX_BUFFER_SIZE);
        int httpCode = -1;

        if (network.sendBatch(deviceCfg.serverUrl, deviceCfg.apiKey, batch, count, httpCode)) {
            Serial.printf("[SYNC] Успішно доставлено %u пакет(ів). Буфер очищено.\r\n", static_cast<unsigned>(count));
            buffer.clear();
        } else {
            Serial.printf("[SYNC] Помилка доставки (код %d). У буфері залишається %u пакет(ів).\r\n",
                          httpCode, static_cast<unsigned>(buffer.size()));
        }
    }

    // Режим енергозбереження
    if (deviceCfg.lowPowerMode && buffer.isEmpty()) {
        Serial.printf("[PWR] Перехід у Deep Sleep на %lu мс...\r\n", deviceCfg.intervalMs);
        esp_sleep_enable_timer_wakeup(static_cast<uint64_t>(deviceCfg.intervalMs) * 1000ULL);
        esp_deep_sleep_start();
    }
}