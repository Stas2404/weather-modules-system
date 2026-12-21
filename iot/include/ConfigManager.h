#pragma once
#include <Arduino.h>
#include <Preferences.h>

struct DeviceConfig {
    String wifiSsid;
    String wifiPass;
    String serverUrl;
    String apiKey;
    String deviceId;
    unsigned long intervalMs;
    bool lowPowerMode;
};

class ConfigManager {
public:
    void begin();
    DeviceConfig load();
    void save(const DeviceConfig& cfg);
    void resetDefaults();
    void printConfig(const DeviceConfig& cfg) const;
    bool handleSerialCommand(DeviceConfig& cfg, bool& triggerReboot);

private:
    Preferences _prefs;
    const char* _namespace = "iot_cfg";
};