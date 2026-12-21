#pragma once
#include <Arduino.h>
#include "DataProcessor.h"

class ApiClient {
public:
    bool connectWiFi(const String& ssid, const String& password, unsigned long timeoutMs = 15000);
    bool isConnected() const;
    void syncTime();
    String getIsoTimestamp() const;
    bool sendBatch(
        const String& serverUrl,
        const String& apiKey,
        const TelemetryPacket* packets,
        size_t count,
        int& outHttpCode
    );
};