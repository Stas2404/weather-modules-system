#include "ApiClient.h"
#include "config.h"
#include <ArduinoJson.h>
#include <HTTPClient.h>
#include <WiFi.h>
#include <time.h>

bool ApiClient::connectWiFi(const String& ssid, const String& password, unsigned long timeoutMs) {
    if (WiFi.status() == WL_CONNECTED) {
        return true;
    }

    WiFi.mode(WIFI_STA);
    WiFi.begin(ssid.c_str(), password.c_str());

    Serial.print("[WiFi] Підключення до ");
    Serial.print(ssid);

    unsigned long start = millis();
    while (WiFi.status() != WL_CONNECTED && (millis() - start) < timeoutMs) {
        delay(500);
        Serial.print(".");
    }
    Serial.println();

    if (WiFi.status() == WL_CONNECTED) {
        Serial.print("[WiFi] Підключено! IP: ");
        Serial.println(WiFi.localIP());
        return true;
    }

    Serial.println("[WiFi] Не вдалося підключитися.");
    return false;
}

bool ApiClient::isConnected() const {
    return WiFi.status() == WL_CONNECTED;
}

void ApiClient::syncTime() {
    configTime(0, 0, NTP_SERVER);
    Serial.print("[NTP] Синхронізація часу");
    struct tm timeinfo;
    int attempts = 0;
    while (!getLocalTime(&timeinfo, 1000) && attempts < 10) {
        Serial.print(".");
        attempts++;
    }
    Serial.println();
    if (attempts < 10) {
        Serial.println("[NTP] Час синхронізовано: " + getIsoTimestamp());
    } else {
        Serial.println("[NTP] Таймаут синхронізації, використано резервний час.");
    }
}

String ApiClient::getIsoTimestamp() const {
    struct tm timeinfo;
    if (getLocalTime(&timeinfo, 50)) {
        char buf[25];
        strftime(buf, sizeof(buf), "%Y-%m-%dT%H:%M:%SZ", &timeinfo);
        return String(buf);
    }
    return "2026-12-20T12:00:00Z";
}

bool ApiClient::sendBatch(
    const String& serverUrl,
    const String& apiKey,
    const TelemetryPacket* packets,
    size_t count,
    int& outHttpCode
) {
    outHttpCode = -1;
    if (!isConnected() || count == 0) {
        return false;
    }

    JsonDocument doc;
    JsonArray arr = doc["packets"].to<JsonArray>();

    for (size_t i = 0; i < count; ++i) {
        JsonObject obj = arr.add<JsonObject>();
        obj["packet_id"] = packets[i].packetId;
        obj["recorded_at"] = packets[i].recordedAt;
        obj["temperature"] = packets[i].temperature;
        obj["humidity"] = packets[i].humidity;
        obj["pressure_hpa"] = packets[i].pressureHpa;
    }

    String payload;
    serializeJson(doc, payload);

    HTTPClient http;
    http.begin(serverUrl);
    http.setTimeout(10000);
    http.addHeader("Content-Type", "application/json");
    http.addHeader("X-API-Key", apiKey);

    outHttpCode = http.POST(payload);
    String responseBody = http.getString();
    http.end();

    Serial.printf("[HTTP] POST %s -> код %d\r\n", serverUrl.c_str(), outHttpCode);
    if (outHttpCode >= 200 && outHttpCode < 300) {
        return true;
    }

    if (responseBody.length() > 0) {
        Serial.println("[HTTP] Відповідь сервера: " + responseBody);
    }
    return false;
}