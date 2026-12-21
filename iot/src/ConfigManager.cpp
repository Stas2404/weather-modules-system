#include "ConfigManager.h"
#include "config.h"

void ConfigManager::begin() {
    _prefs.begin(_namespace, false);
}

DeviceConfig ConfigManager::load() {
    DeviceConfig cfg;
    cfg.wifiSsid = _prefs.getString("ssid", DEFAULT_WIFI_SSID);
    cfg.wifiPass = _prefs.getString("pass", DEFAULT_WIFI_PASS);
    cfg.serverUrl = _prefs.getString("url", DEFAULT_SERVER_URL);
    cfg.apiKey = _prefs.getString("apikey", DEFAULT_API_KEY);
    cfg.deviceId = _prefs.getString("devid", DEFAULT_DEVICE_ID);
    cfg.intervalMs = _prefs.getULong("interval", DEFAULT_INTERVAL_MS);
    cfg.lowPowerMode = _prefs.getBool("lowpwr", DEFAULT_LOW_POWER_MODE);
    return cfg;
}

void ConfigManager::save(const DeviceConfig& cfg) {
    _prefs.putString("ssid", cfg.wifiSsid);
    _prefs.putString("pass", cfg.wifiPass);
    _prefs.putString("url", cfg.serverUrl);
    _prefs.putString("apikey", cfg.apiKey);
    _prefs.putString("devid", cfg.deviceId);
    _prefs.putULong("interval", cfg.intervalMs);
    _prefs.putBool("lowpwr", cfg.lowPowerMode);
    Serial.println("[CFG] Конфігурацію збережено в NVS.");
}

void ConfigManager::resetDefaults() {
    _prefs.clear();
    Serial.println("[CFG] Параметри скинуто до заводських значень.");
}

void ConfigManager::printConfig(const DeviceConfig& cfg) const {
    Serial.println("Поточна конфігурація IoT-клієнта");
    Serial.println("Device ID   : " + cfg.deviceId);
    Serial.println("Wi-Fi SSID  : " + cfg.wifiSsid);
    Serial.println("Server URL  : " + cfg.serverUrl);
    Serial.println("API Key     : " + (cfg.apiKey.length() > 8 ? cfg.apiKey.substring(0, 8) + "..." : cfg.apiKey));
    Serial.printf("Interval    : %lu ms\r\n", cfg.intervalMs);
    Serial.printf("Low Power   : %s\r\n", cfg.lowPowerMode ? "ON" : "OFF");
    Serial.println("Команди: SHOW | SET_URL <url> | SET_KEY <key> | SET_WIFI <ssid> | SET_PASS <pass> | SET_INT <ms> | LOWPWR <0|1> | RESET | REBOOT");
}

bool ConfigManager::handleSerialCommand(DeviceConfig& cfg, bool& triggerReboot) {
    if (!Serial.available()) {
        return false;
    }

    String line = Serial.readStringUntil('\n');
    line.trim();
    if (line.isEmpty()) {
        return false;
    }

    triggerReboot = false;

    if (line.equalsIgnoreCase("SHOW")) {
        printConfig(cfg);
        return true;
    }
    if (line.startsWith("SET_URL ")) {
        cfg.serverUrl = line.substring(8);
        cfg.serverUrl.trim();
        save(cfg);
        return true;
    }
    if (line.startsWith("SET_KEY ")) {
        cfg.apiKey = line.substring(8);
        cfg.apiKey.trim();
        save(cfg);
        return true;
    }
    if (line.startsWith("SET_WIFI ")) {
        cfg.wifiSsid = line.substring(9);
        cfg.wifiSsid.trim();
        save(cfg);
        return true;
    }
    if (line.startsWith("SET_PASS ")) {
        cfg.wifiPass = line.substring(9);
        cfg.wifiPass.trim();
        save(cfg);
        return true;
    }
    if (line.startsWith("SET_INT ")) {
        unsigned long val = strtoul(line.substring(8).c_str(), nullptr, 10);
        if (val >= 2000) {
            cfg.intervalMs = val;
            save(cfg);
        } else {
            Serial.println("[CFG] Мінімальний інтервал — 2000 мс.");
        }
        return true;
    }
    if (line.startsWith("LOWPWR ")) {
        cfg.lowPowerMode = (line.substring(7).toInt() == 1);
        save(cfg);
        return true;
    }
    if (line.equalsIgnoreCase("RESET")) {
        resetDefaults();
        cfg = load();
        printConfig(cfg);
        return true;
    }
    if (line.equalsIgnoreCase("REBOOT")) {
        Serial.println("[SYS] Перезавантаження ESP32...");
        triggerReboot = true;
        return true;
    }

    Serial.println("[CFG] Невідома команда. Введіть SHOW для довідки.");
    return true;
}