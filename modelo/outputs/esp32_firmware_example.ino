
// ============================================================
// EJEMPLO DE FIRMWARE ESP32 — CLIENTE DE RIEGO
// Compatible con Arduino IDE / PlatformIO
// Librerías: WiFi, HTTPClient, ArduinoJson, PubSubClient
// ============================================================

#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <PubSubClient.h>

// === CONFIGURACIÓN ===
const char* ssid           = "TU_WIFI_SSID";
const char* password       = "TU_WIFI_PASSWORD";
const char* server_url     = "http://192.168.1.X:8000/predict";
const char* mqtt_broker    = "192.168.1.X";
const int   mqtt_port      = 1883;
const char* mqtt_topic_cmd = "farm/irrigation/command";

// === PINES ===
const int VALVE_PIN        = 26;  // Pin del relé de la electroválvula
const int SOIL_SENSOR_PIN  = 34;  // Pin analógico del sensor de humedad (opcional)
const int RAIN_SENSOR_PIN  = 35;  // Pin del sensor de lluvia (opcional)

// === SENSORES (sustituir por tus valores reales o API meteorológica) ===
float readPrecip() { return 0.0; }       // mm — desde sensor o API
float readTemp()   { return 20.0; }      // °C — desde DHT22, BME280, etc.
float readRS()     { return 15.0; }      // MJ/m²/día — desde sensor solar
float readWS()     { return 5.0; }       // km/h — desde anemómetro

// === ELECTROVÁLVULA ===
void openValve(int duration_minutes) {
    digitalWrite(VALVE_PIN, HIGH);
    Serial.printf("Válvula ABIERTA por %d minutos\n", duration_minutes);
    delay(duration_minutes * 60 * 1000UL);
    digitalWrite(VALVE_PIN, LOW);
    Serial.println("Válvula CERRADA");
}

void closeValve() {
    digitalWrite(VALVE_PIN, LOW);
    Serial.println("Válvula CERRADA");
}

// === HTTP REQUEST AL SERVIDOR ===
void requestPrediction() {
    if (WiFi.status() != WL_CONNECTED) return;

    HTTPClient http;
    http.begin(server_url);
    http.addHeader("Content-Type", "application/json");

    // Construir payload del sensor
    char fecha[20];
    struct tm timeinfo;
    getLocalTime(&timeinfo);
    strftime(fecha, sizeof(fecha), "%Y-%m-%d", &timeinfo);

    StaticJsonDocument<256> payload;
    payload["FECHA"]  = fecha;
    payload["PRECIP"] = readPrecip();
    payload["TEMP"]   = readTemp();
    payload["RS"]     = readRS();
    payload["WS"]     = readWS();

    String body;
    serializeJson(payload, body);

    int httpCode = http.POST(body);

    if (httpCode == HTTP_CODE_OK) {
        String response = http.getString();

        // Parsear respuesta
        StaticJsonDocument<512> doc;
        DeserializationError err = deserializeJson(doc, response);

        if (!err) {
            // Extraer el payload compacto para ESP32
            JsonObject esp32 = doc["esp32_payload"];
            bool openValveFlag = esp32["valve"].as<bool>();
            int  duration      = esp32["time"].as<int>();
            const char* rec    = esp32["rec"];
            float risk         = esp32["risk"];
            float hum7d        = esp32["h7"];

            Serial.printf("Recomendación: %s | Riesgo sequía: %.1f%%\n", rec, risk);
            Serial.printf("Humedad 7d: %.1f mm | Abrir válvula: %s\n",
                          hum7d, openValveFlag ? "SÍ" : "NO");

            if (openValveFlag && duration > 0) {
                openValve(duration);
            }
        }
    } else {
        Serial.printf("HTTP error: %d\n", httpCode);
    }

    http.end();
}

// === SETUP ===
void setup() {
    Serial.begin(115200);
    pinMode(VALVE_PIN, OUTPUT);
    closeValve();

    WiFi.begin(ssid, password);
    Serial.print("Conectando WiFi");
    while (WiFi.status() != WL_CONNECTED) {
        delay(500);
        Serial.print(".");
    }
    Serial.printf("\nWiFi conectado: %s\n", WiFi.localIP().toString().c_str());

    // Sincronizar hora NTP
    configTime(0, 0, "pool.ntp.org");
}

// === LOOP ===
void loop() {
    requestPrediction();
    delay(3600000);  // Consultar cada hora
}
