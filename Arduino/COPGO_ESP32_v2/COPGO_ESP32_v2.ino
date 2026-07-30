// ============================================================
//  COPGO — FIRMWARE UNIVERSAL ESP32  v2.0.0
//  Sistema Inteligente de Riego — Proyecto COPGO
//  Universidad Nacional Rosario Castellanos
// ------------------------------------------------------------
//  Arquitectura:
//    · Primer arranque  → Modo Configuración (AP WiFi)
//    · Arranque normal  → Modo Operación     (HTTPS + Riego)
//
//  Librerías requeridas (todas incluidas en Arduino ESP32 core):
//    WiFi.h, WiFiClientSecure.h, HTTPClient.h,
//    WebServer.h, ArduinoJson.h (^6.x), Preferences.h
// ============================================================

#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <WebServer.h>
#include <ArduinoJson.h>
#include <Preferences.h>

// ============================================================
// VERSIÓN
// ============================================================

#define FIRMWARE_VERSION  "2.0.0"

// ============================================================
// PINES — RELÉS (active LOW)
// ============================================================

#define RELAY_VALVULA     23    // Relay 1 → Electroválvula
#define RELAY_BOMBA       25    // Relay 2 → Bomba de agua

// ============================================================
// PINES — SENSORES
// ============================================================

#define HUMEDAD_PIN       34    // Sensor de humedad (ADC, solo lectura)
#define FLOW_PIN          27    // Sensor de flujo YF-S201 (interrupción)

// ============================================================
// PINES — LEDs DE ESTADO
// ============================================================

#define LED_SISTEMA       2     // Sistema: fijo=normal | parpadeo=configuración
#define LED_BOMBA         4     // Encendido cuando la bomba está activa
#define LED_VALVULA       5     // Encendido cuando la electroválvula está activa
#define LED_FLUJO         18    // Parpadea con cada pulso del sensor de caudal

// ============================================================
// PIN — BOTÓN FÍSICO DE RESET DE CONFIGURACIÓN (OPCIONAL)
// Mantener presionado 5 segundos para borrar Preferences y
// entrar a modo configuración.
// ⚠️  Si el pin 32 genera conflicto con otro componente de tu
//     circuito, cambia el número aquí o comenta las tres líneas
//     marcadas con [RESET_BTN] en setup() y verificarBotonReset().
// ============================================================

#define RESET_CONFIG_PIN  32    // [RESET_BTN] Cambiar si hay conflicto

// ============================================================
// CALIBRACIÓN — SENSOR DE HUMEDAD
// ============================================================

const int   ADC_SECO          = 3760;   // ADC en aire / suelo completamente seco
const int   ADC_MOJADO        = 1020;   // ADC en agua / suelo saturado
const float HUMEDAD_MAX_MM    = 130.0;  // Agua disponible máxima en mm

// ============================================================
// CALIBRACIÓN — SENSOR DE FLUJO YF-S201
// ============================================================

volatile int   pulseCount         = 0;
volatile bool  blinkFlowLed       = false;
float          flowRate           = 0.0;   // L/min
float          litrosTotales      = 0.0;   // Acumulado del evento de riego

const float    FACTOR_CALIBRACION = 450.0; // Pulsos / litro (YF-S201 típico)

// ============================================================
// SEGURIDAD — LÍMITE DE DURACIÓN DE RIEGO
// ============================================================

const int DURACION_MAX_SEG = 900;  // 15 minutos máximo en prototipo

// ============================================================
// PARÁMETROS ACCESS POINT (modo configuración)
// ============================================================

const char*      AP_PASSWORD    = "";              // Sin contraseña (red abierta)
const int        AP_CHANNEL     = 1;
const int        AP_MAX_CLIENTS = 4;
const IPAddress  AP_IP          (192, 168, 4, 1);
const IPAddress  AP_GATEWAY     (192, 168, 4, 1);
const IPAddress  AP_SUBNET      (255, 255, 255, 0);

// ============================================================
// TIMEOUTS DE CONEXIÓN WiFi
// ============================================================

const unsigned long WIFI_TIMEOUT_MS = 15000;  // 15 s por intento
const int           WIFI_MAX_RETRY  = 3;      // Reintentos antes de modo config

// ============================================================
// API KEY (token de autenticación hacia FastAPI)
// Mantener el mismo valor que el original del proyecto.
// ============================================================

const char* API_TOKEN = "agrotech_secret_2026";

// ============================================================
// VARIABLES DE CONFIGURACIÓN DINÁMICA
// Se cargan desde Preferences al arrancar.
// ============================================================

String  cfg_ssid        = "";
String  cfg_password    = "";
String  cfg_parcela_id  = "";
String  cfg_api_url     = "";
float   cfg_lat         = 0.0;
float   cfg_lon         = 0.0;
String  cfg_device_id   = "";
bool    cfg_configured  = false;

// ============================================================
// ESTADO GLOBAL DEL SISTEMA
// ============================================================

bool          modoConfiguracion = false;  // true = AP setup | false = normal
unsigned long lastBlinkTime     = 0;
bool          blinkState        = false;

// ============================================================
// OBJETOS GLOBALES
// ============================================================

Preferences prefs;
WebServer   server(80);

// ============================================================
//  INTERRUPCIÓN — SENSOR DE FLUJO
// ============================================================

void IRAM_ATTR pulseCounter() {
  pulseCount++;
  blinkFlowLed = true;
}

// ============================================================
//  GENERACIÓN DE DEVICE ID ÚNICO
//  Formato: COPGO-ESP32-XXXXXX (últimos 3 bytes de la MAC)
// ============================================================

String generarDeviceID() {
  uint8_t mac[6];
  WiFi.macAddress(mac);
  char buf[24];
  snprintf(buf, sizeof(buf), "COPGO-ESP32-%02X%02X%02X",
           mac[3], mac[4], mac[5]);
  return String(buf);
}

// ============================================================
//  CARGAR CONFIGURACIÓN DESDE PREFERENCES
//  Retorna true si la configuración está completa y válida.
// ============================================================

bool cargarConfiguracion() {
  prefs.begin("copgo", true);   // modo lectura (read-only)

  cfg_configured = prefs.getBool  ("configured", false);
  cfg_ssid       = prefs.getString("ssid",        "");
  cfg_password   = prefs.getString("password",    "");
  cfg_parcela_id = prefs.getString("parcela_id",  "");
  cfg_api_url    = prefs.getString("api_url",     "");
  cfg_lat        = prefs.getFloat ("lat",          0.0);
  cfg_lon        = prefs.getFloat ("lon",          0.0);
  cfg_device_id  = prefs.getString("device_id",   "");

  prefs.end();

  // Si no hay device_id guardado, generarlo y persistirlo ahora
  if (cfg_device_id.length() == 0) {
    cfg_device_id = generarDeviceID();
    prefs.begin("copgo", false);
    prefs.putString("device_id", cfg_device_id);
    prefs.end();
  }

  Serial.println("--- Configuración cargada ---");
  Serial.print("Configurado : "); Serial.println(cfg_configured ? "SÍ" : "NO");
  Serial.print("Device ID   : "); Serial.println(cfg_device_id);

  if (cfg_configured) {
    Serial.print("SSID        : "); Serial.println(cfg_ssid);
    Serial.println("Password    : ********");
    Serial.print("Parcela ID  : "); Serial.println(cfg_parcela_id);
    Serial.print("API URL     : "); Serial.println(cfg_api_url);
    Serial.print("Lat / Lon   : ");
    Serial.print(cfg_lat, 6); Serial.print(" / "); Serial.println(cfg_lon, 6);
  }

  return (cfg_configured          &&
          cfg_ssid.length()       > 0 &&
          cfg_password.length()   > 0 &&
          cfg_parcela_id.length() > 0 &&
          cfg_api_url.length()    > 0);
}

// ============================================================
//  GUARDAR CONFIGURACIÓN EN PREFERENCES
// ============================================================

void guardarConfiguracion(const String& ssid,
                          const String& password,
                          const String& parcela_id,
                          const String& api_url,
                          float lat, float lon) {
  prefs.begin("copgo", false);  // modo escritura

  prefs.putString("ssid",       ssid);
  prefs.putString("password",   password);
  prefs.putString("parcela_id", parcela_id);
  prefs.putString("api_url",    api_url);
  prefs.putFloat ("lat",        lat);
  prefs.putFloat ("lon",        lon);
  prefs.putString("device_id",  cfg_device_id);
  prefs.putBool  ("configured", true);

  prefs.end();

  Serial.println(">>> Configuración guardada en Preferences (NVS)");
}

// ============================================================
//  BORRAR CONFIGURACIÓN DE PREFERENCES
// ============================================================

void borrarConfiguracion() {
  prefs.begin("copgo", false);
  prefs.clear();
  prefs.end();
  Serial.println(">>> Preferences borradas. Entrando a modo configuración.");
}

// ============================================================
//  HTML — PÁGINA DE CONFIGURACIÓN (GET /)
//  Formulario de respaldo para configurar desde navegador.
// ============================================================

String generarHTMLConfig() {
  String h = "<!DOCTYPE html><html><head>"
    "<meta charset='UTF-8'>"
    "<meta name='viewport' content='width=device-width,initial-scale=1'>"
    "<title>COPGO Setup</title>"
    "<style>"
      "body{font-family:Arial,sans-serif;background:#0f172a;color:#e2e8f0;"
           "margin:0;padding:20px;}"
      "h1{color:#34d399;margin:0 0 4px}h2{color:#94a3b8;margin:0 0 16px}"
      ".card{background:#1e293b;padding:20px;border-radius:12px;margin:12px 0;"
            "border:1px solid #334155}"
      "label{font-size:13px;color:#94a3b8;display:block;margin-bottom:2px}"
      "input{width:100%;padding:9px 10px;margin-bottom:14px;"
            "box-sizing:border-box;background:#0f172a;color:#e2e8f0;"
            "border:1px solid #34d399;border-radius:6px;font-size:14px}"
      "button{background:#34d399;color:#0f172a;padding:11px;border:none;"
             "border-radius:6px;cursor:pointer;font-size:15px;width:100%;"
             "font-weight:bold}"
      "button:hover{background:#10b981}"
      ".badge{background:#ef4444;color:#fff;padding:3px 10px;"
             "border-radius:10px;font-size:12px;font-weight:bold}"
      ".info{font-size:13px;color:#64748b;margin:6px 0}"
    "</style></head><body>"
    "<h1>&#127807; COPGO</h1>"
    "<h2>Sistema Inteligente de Riego</h2>"
    "<div class='card'>"
      "<p><b>Dispositivo:</b> " + cfg_device_id + "</p>"
      "<p><b>Firmware:</b> v" FIRMWARE_VERSION "</p>"
      "<p><b>Estado:</b> <span class='badge'>MODO CONFIGURACIÓN</span></p>"
      "<p class='info'>Conecta la app COPGO a esta red y envía la configuración,"
        " o usa el formulario de abajo.</p>"
    "</div>"
    "<div class='card'>"
      "<h2>Configurar dispositivo</h2>"
      "<form action='/config' method='POST'>"
        "<label>Nombre WiFi (SSID)</label>"
        "<input type='text' name='ssid' placeholder='Mi_Red_WiFi' required>"
        "<label>Contraseña WiFi</label>"
        "<input type='password' name='password' placeholder='Contraseña' required>"
        "<label>ID de Parcela</label>"
        "<input type='text' name='parcela_id' placeholder='parcela_001' required>"
        "<label>URL de la API</label>"
        "<input type='text' name='api_url'"
               "placeholder='https://copgo-api-298029391170.us-central1.run.app' required>"
        "<label>Latitud</label>"
        "<input type='number' name='lat' step='0.0001' placeholder='29.0' required>"
        "<label>Longitud</label>"
        "<input type='number' name='lon' step='0.0001' placeholder='-106.0' required>"
        "<button type='submit'>Guardar y reiniciar</button>"
      "</form>"
    "</div>"
  "</body></html>";
  return h;
}

// ============================================================
//  HANDLERS HTTP — MODO CONFIGURACIÓN
// ============================================================

// GET /
void handleRoot() {
  server.send(200, "text/html", generarHTMLConfig());
}

// GET /status  — Estado del dispositivo (disponible en ambos modos)
void handleStatus() {
  StaticJsonDocument<256> doc;
  doc["device_id"]        = cfg_device_id;
  doc["mode"]             = modoConfiguracion ? "setup" : "normal";
  doc["configured"]       = !modoConfiguracion;
  doc["firmware_version"] = FIRMWARE_VERSION;

  String res;
  serializeJson(doc, res);
  server.send(200, "application/json", res);
}

// POST /config  — Recibe configuración desde la app o formulario HTML
void handleConfig() {
  String bodyRaw = server.arg("plain");

  String rx_ssid, rx_password, rx_parcela_id, rx_api_url;
  float  rx_lat = 0.0, rx_lon = 0.0;
  bool   respuestaHTML = false;

  // ---- Detectar si viene de formulario HTML o de JSON (app) ----
  // La librería WebServer parsea form-urlencoded automáticamente.
  // Para JSON, server.arg("ssid") devuelve vacío.
  if (server.arg("ssid").length() > 0) {
    // Origen: formulario HTML (application/x-www-form-urlencoded)
    rx_ssid        = server.arg("ssid");
    rx_password    = server.arg("password");
    rx_parcela_id  = server.arg("parcela_id");
    rx_api_url     = server.arg("api_url");
    rx_lat         = server.arg("lat").toFloat();
    rx_lon         = server.arg("lon").toFloat();
    respuestaHTML  = true;
  } else {
    // Origen: app Flutter (application/json)
    StaticJsonDocument<512> reqDoc;
    DeserializationError err = deserializeJson(reqDoc, bodyRaw);

    if (err) {
      StaticJsonDocument<128> e;
      e["success"] = false;
      e["message"] = "JSON inválido o Content-Type incorrecto";
      String r; serializeJson(e, r);
      server.send(400, "application/json", r);
      return;
    }

    rx_ssid       = reqDoc["ssid"]       | "";
    rx_password   = reqDoc["password"]   | "";
    rx_parcela_id = reqDoc["parcela_id"] | "";
    rx_api_url    = reqDoc["api_url"]    | "";
    rx_lat        = reqDoc["lat"]        | 0.0f;
    rx_lon        = reqDoc["lon"]        | 0.0f;
  }

  // ---- Validaciones ----
  auto sendError = [&](const char* msg) {
    StaticJsonDocument<128> e;
    e["success"] = false;
    e["message"] = msg;
    String r; serializeJson(e, r);
    server.send(400, "application/json", r);
  };

  if (rx_ssid.length()       == 0) { sendError("ssid no puede estar vacío");       return; }
  if (rx_password.length()   == 0) { sendError("password no puede estar vacío");   return; }
  if (rx_parcela_id.length() == 0) { sendError("parcela_id no puede estar vacío"); return; }
  if (rx_api_url.length()    == 0) { sendError("api_url no puede estar vacío");    return; }
  if (rx_lat == 0.0 && rx_lon == 0.0) {
    sendError("lat y lon no pueden ser ambos 0.0");
    return;
  }

  // ---- Log seguro (NO imprimir password completo) ----
  Serial.println("--- POST /config recibido ---");
  Serial.print("SSID recibido : "); Serial.println(rx_ssid);
  Serial.println("Password      : ********");
  Serial.print("Parcela ID    : "); Serial.println(rx_parcela_id);
  Serial.print("API URL       : "); Serial.println(rx_api_url);
  Serial.print("Lat / Lon     : ");
  Serial.print(rx_lat, 6); Serial.print(" / "); Serial.println(rx_lon, 6);

  // ---- Guardar en NVS ----
  guardarConfiguracion(rx_ssid, rx_password, rx_parcela_id, rx_api_url, rx_lat, rx_lon);

  // ---- Responder antes de reiniciar ----
  if (respuestaHTML) {
    server.send(200, "text/html",
      "<html><head><meta charset='UTF-8'>"
      "<style>body{font-family:Arial;background:#0f172a;color:#e2e8f0;padding:30px}"
      "h2{color:#34d399}</style></head>"
      "<body><h2>&#10003; Configuración guardada</h2>"
      "<p>Reiniciando en 2 segundos...</p></body></html>");
  } else {
    StaticJsonDocument<256> res;
    res["success"]   = true;
    res["device_id"] = cfg_device_id;
    res["message"]   = "Configuración guardada. Reiniciando dispositivo.";
    String r; serializeJson(res, r);
    server.send(200, "application/json", r);
  }

  delay(2000);
  ESP.restart();
}

// POST /reset  — Borra Preferences y reinicia al modo configuración
void handleReset() {
  Serial.println(">>> POST /reset: borrando config y reiniciando");
  borrarConfiguracion();

  StaticJsonDocument<128> res;
  res["success"] = true;
  res["message"] = "Configuración borrada. Dispositivo entrará a modo configuración.";
  String r; serializeJson(res, r);
  server.send(200, "application/json", r);

  delay(1500);
  ESP.restart();
}

// 404
void handleNotFound() {
  server.send(404, "application/json", "{\"error\":\"endpoint no encontrado\"}");
}

// ============================================================
//  INICIAR MODO CONFIGURACIÓN (Access Point + WebServer)
// ============================================================

void iniciarModoConfiguracion() {
  modoConfiguracion = true;

  // Nombre del AP con los últimos 6 caracteres del device_id (p.ej. A1B2C3)
  String apSSID = "COPGO-SETUP-" +
                  cfg_device_id.substring(cfg_device_id.length() - 6);

  Serial.println("==============================");
  Serial.println("  MODO CONFIGURACIÓN ACTIVO   ");
  Serial.println("==============================");
  Serial.print("Red WiFi AP   : "); Serial.println(apSSID);
  Serial.print("IP servidor   : "); Serial.println(AP_IP);
  Serial.println("Endpoints     : GET /  GET /status  POST /config  POST /reset");

  WiFi.mode(WIFI_AP);
  WiFi.softAPConfig(AP_IP, AP_GATEWAY, AP_SUBNET);
  WiFi.softAP(apSSID.c_str(), AP_PASSWORD, AP_CHANNEL, 0, AP_MAX_CLIENTS);

  // Montar rutas
  server.on("/",       HTTP_GET,  handleRoot);
  server.on("/status", HTTP_GET,  handleStatus);
  server.on("/config", HTTP_POST, handleConfig);
  server.on("/reset",  HTTP_POST, handleReset);
  server.onNotFound(handleNotFound);

  server.begin();
  Serial.println("Servidor HTTP iniciado en http://192.168.4.1");
}

// ============================================================
//  CONEXIÓN AL WIFI GUARDADO
//  Retorna true si conecta dentro del timeout.
// ============================================================

bool conectarWiFi() {
  WiFi.mode(WIFI_STA);
  WiFi.begin(cfg_ssid.c_str(), cfg_password.c_str());

  Serial.print("Conectando a WiFi '");
  Serial.print(cfg_ssid);
  Serial.print("' ");

  unsigned long t0 = millis();
  while (WiFi.status() != WL_CONNECTED) {
    if (millis() - t0 > WIFI_TIMEOUT_MS) {
      Serial.println("  [TIMEOUT]");
      return false;
    }
    delay(500);
    Serial.print(".");
  }

  Serial.println("");
  Serial.println("WiFi conectado");
  Serial.print("IP local : "); Serial.println(WiFi.localIP());
  return true;
}

// ============================================================
//  RECONEXIÓN WIFI DURANTE OPERACIÓN NORMAL
//  Si no logra reconectar, registra el fallo y continúa.
//  El siguiente ciclo del loop volverá a intentarlo.
// ============================================================

void reconectarWiFi() {
  if (WiFi.status() == WL_CONNECTED) return;

  Serial.println("WiFi perdido. Intentando reconectar...");
  WiFi.disconnect();
  delay(500);

  bool ok = conectarWiFi();

  if (!ok) {
    Serial.println("Reconexión fallida. Se reintentará en el próximo ciclo.");
    // No entramos en modo config automáticamente para evitar interrumpir
    // operaciones en curso; el usuario puede usar el botón de reset si necesita.
  }
}

// ============================================================
//  SECUENCIA DE LEDS AL INICIO (modo normal)
// ============================================================

void secuenciaInicio() {
  digitalWrite(LED_SISTEMA, HIGH); delay(150);
  digitalWrite(LED_BOMBA,   HIGH); delay(150);
  digitalWrite(LED_VALVULA, HIGH); delay(150);
  digitalWrite(LED_FLUJO,   HIGH); delay(150);

  digitalWrite(LED_BOMBA,   LOW);
  digitalWrite(LED_VALVULA, LOW);
  digitalWrite(LED_FLUJO,   LOW);
  // LED_SISTEMA queda HIGH (modo normal = fijo encendido)
}

// ============================================================
//  PARPADEO LENTO DEL LED SISTEMA (modo configuración: 800 ms)
//  Llamar desde el loop mientras se espera la configuración.
// ============================================================

void parpadeoLentoSistema() {
  unsigned long ahora = millis();
  if (ahora - lastBlinkTime >= 800) {
    blinkState = !blinkState;
    digitalWrite(LED_SISTEMA, blinkState ? HIGH : LOW);
    lastBlinkTime = ahora;
  }
}

// ============================================================
//  CONVERSIÓN ADC → PORCENTAJE DE HUMEDAD
// ============================================================

float convertirHumedadPCT(int adc) {
  adc = constrain(adc, ADC_MOJADO, ADC_SECO);
  float pct = (float)(ADC_SECO - adc) / (ADC_SECO - ADC_MOJADO) * 100.0f;
  return constrain(pct, 0.0f, 100.0f);
}

// ============================================================
//  CONVERSIÓN ADC → MILÍMETROS DE AGUA (para referencia)
// ============================================================

float convertirHumedadMM(int adc) {
  adc = constrain(adc, ADC_MOJADO, ADC_SECO);
  float pct = map(adc, ADC_SECO, ADC_MOJADO, 0, 100);
  pct = constrain(pct, 0.0f, 100.0f);
  return (pct / 100.0f) * HUMEDAD_MAX_MM;
}

// ============================================================
//  LECTURA HUMEDAD — PROMEDIO SIMPLE (10 muestras)
//  Retorna el valor ADC promedio.
// ============================================================

int leerHumedadPromedio() {
  long suma = 0;
  for (int i = 0; i < 10; i++) {
    suma += analogRead(HUMEDAD_PIN);
    delay(50);
  }
  return (int)(suma / 10);
}

// ============================================================
//  LECTURA HUMEDAD — PROMEDIO MÓVIL FILTRADO (20 muestras)
//  Retorna el porcentaje de humedad 0–100 %.
// ============================================================

float leerHumedadFiltrada() {
  long suma = 0;
  const int N = 20;
  for (int i = 0; i < N; i++) {
    suma += analogRead(HUMEDAD_PIN);
    delay(20);
  }
  int promedioADC = (int)(suma / N);
  return convertirHumedadPCT(promedioADC);
}

// ============================================================
//  ACTIVAR CICLO DE RIEGO
//  Enciende bomba + válvula, monitorea caudal segundo a segundo,
//  protege contra falta de agua y corta al tiempo máximo.
// ============================================================

void activarRiego(int duracion) {

  // ---- Seguridad: limitar duración ----
  if (duracion <= 0) {
    Serial.println("Duración inválida recibida. Riego cancelado.");
    return;
  }
  if (duracion > DURACION_MAX_SEG) {
    Serial.print("Duración limitada: ");
    Serial.print(duracion);
    Serial.print("s → ");
    Serial.print(DURACION_MAX_SEG);
    Serial.println("s (máx. prototipo)");
    duracion = DURACION_MAX_SEG;
  }

  Serial.println("");
  Serial.print(">>> RIEGO ACTIVADO por ");
  Serial.print(duracion);
  Serial.println(" s");

  litrosTotales = 0;

  // ---- Encender bomba ----
  digitalWrite(RELAY_BOMBA, LOW);
  digitalWrite(LED_BOMBA,   HIGH);
  delay(500);

  // ---- Abrir electroválvula ----
  digitalWrite(RELAY_VALVULA, LOW);
  digitalWrite(LED_VALVULA,   HIGH);

  unsigned long inicio = millis();

  // ---- Bucle de riego (monitoreo cada segundo) ----
  while (true) {
    pulseCount = 0;
    unsigned long t0 = millis();

    // Esperar 1 segundo midiendo pulsos y parpadeando LED de flujo
    while (millis() - t0 < 1000) {
      if (blinkFlowLed) {
        digitalWrite(LED_FLUJO, HIGH);
        delay(10);
        digitalWrite(LED_FLUJO, LOW);
        blinkFlowLed = false;
      }
    }

    float litrosSegundo = (float)pulseCount / FACTOR_CALIBRACION;
    litrosTotales += litrosSegundo;

    // Log de estado en tiempo real
    Serial.print("t=");
    Serial.print((millis() - inicio) / 1000);
    Serial.print("s | pulsos=");
    Serial.print(pulseCount);
    Serial.print(" | L/s=");
    Serial.print(litrosSegundo, 4);
    Serial.print(" | total=");
    Serial.print(litrosTotales, 3);
    Serial.println(" L");

    // ---- Protección: sin flujo de agua ----
    if (litrosTotales <= 0.01f && (millis() - inicio) > 5000) {
      Serial.println("⚠️  PROTECCIÓN: Sin flujo de agua. Deteniendo riego.");
      break;
    }

    // ---- Corte por tiempo máximo ----
    if ((millis() - inicio) >= (unsigned long)(duracion * 1000)) {
      Serial.println("Tiempo de riego completado.");
      break;
    }
  }

  // ---- Apagar actuadores (secuencia inversa: válvula antes que bomba) ----
  digitalWrite(RELAY_VALVULA, HIGH);
  digitalWrite(LED_VALVULA,   LOW);
  delay(500);

  digitalWrite(RELAY_BOMBA, HIGH);
  digitalWrite(LED_BOMBA,   LOW);
  digitalWrite(LED_FLUJO,   LOW);

  Serial.print(">>> RIEGO FINALIZADO | Volumen total: ");
  Serial.print(litrosTotales, 3);
  Serial.println(" L");
}

// ============================================================
//  BOTÓN FÍSICO DE RESET — Verificar si se mantiene 5 segundos
//  [RESET_BTN] Comentar este bloque si el pin genera conflicto.
// ============================================================

void verificarBotonReset() {
  if (digitalRead(RESET_CONFIG_PIN) == LOW) {
    Serial.println("Botón reset presionado. Mantener 5 s para borrar config...");
    unsigned long t0 = millis();

    while (digitalRead(RESET_CONFIG_PIN) == LOW) {
      if ((millis() - t0) >= 5000) {
        // Confirmar con parpadeo rápido
        for (int i = 0; i < 10; i++) {
          digitalWrite(LED_SISTEMA, HIGH); delay(80);
          digitalWrite(LED_SISTEMA, LOW);  delay(80);
        }
        Serial.println(">>> Reset forzado por botón físico");
        borrarConfiguracion();
        delay(500);
        ESP.restart();
      }
      delay(100);
    }
    Serial.println("Botón soltado antes de 5 s. Sin cambios.");
  }
}

// ============================================================
//  ENVIAR DATOS A LA API EN CLOUD RUN (modo normal)
//  Usa WiFiClientSecure + HTTPClient sobre HTTPS.
//  Parsea ambos formatos de respuesta: Opción A y Opción B.
// ============================================================

void enviarDatosAPI(float humedadPCT, float caudal) {
  String url = cfg_api_url + "/iot/predict";

  Serial.println("");
  Serial.println("--- Enviando datos a la API ---");
  Serial.print("URL : "); Serial.println(url);

  // ---- Cliente HTTPS ----
  WiFiClientSecure client;

  // ⚠️  NOTA DE SEGURIDAD:
  // setInsecure() acepta cualquier certificado TLS (válido para prototipo académico).
  // En producción, reemplazar por:
  //   client.setCACert(ISRG_Root_X1_PEM);  // Certificado raíz de Google Cloud
  client.setInsecure();

  HTTPClient http;
  http.setReuse(false);
  http.setTimeout(15000);

  if (!http.begin(client, url)) {
    Serial.println("Error: no se pudo iniciar HTTPClient. Verificar api_url.");
    return;
  }

  http.addHeader("Content-Type", "application/json");
  http.addHeader("x-api-key",    API_TOKEN);

  // ---- Construir JSON de solicitud ----
  StaticJsonDocument<512> reqDoc;
  reqDoc["sensor_id"]      = cfg_device_id;
  reqDoc["parcela_id"]     = cfg_parcela_id;
  reqDoc["humedad_mm"]     = humedadPCT;           // Enviamos porcentaje
  reqDoc["caudal_l_min"]   = caudal;
  reqDoc["bomba_activa"]   = (digitalRead(RELAY_BOMBA)   == LOW);
  reqDoc["valvula_activa"] = (digitalRead(RELAY_VALVULA) == LOW);
  reqDoc["timestamp"]      = (unsigned long)millis();
  reqDoc["lat"]            = cfg_lat;
  reqDoc["lon"]            = cfg_lon;

  String jsonString;
  serializeJson(reqDoc, jsonString);

  Serial.print("JSON enviado : ");
  Serial.println(jsonString);

  // ---- POST ----
  int httpCode = http.POST(jsonString);

  if (httpCode <= 0) {
    Serial.print("Error HTTP: ");
    Serial.println(httpCode);
    http.end();
    return;
  }

  String response = http.getString();
  http.end();

  Serial.print("Respuesta API (HTTP ");
  Serial.print(httpCode);
  Serial.print("): ");
  Serial.println(response);

  // ---- Parsear respuesta ----
  StaticJsonDocument<1024> resDoc;
  DeserializationError err = deserializeJson(resDoc, response);

  if (err) {
    Serial.print("Error parseando respuesta JSON: ");
    Serial.println(err.c_str());
    return;
  }

  bool activar  = false;
  int  duracion = 0;

  // Opción A: { "regar": true, "duracion_segundos": 15 }
  if (!resDoc["regar"].isNull()) {
    activar  = resDoc["regar"].as<bool>();
    duracion = resDoc["duracion_segundos"].as<int>();
    Serial.println("Formato respuesta: A  (regar / duracion_segundos)");
  }
  // Opción B: { "riego": { "activar": true, "duracion_min": 45, "litros_estimados": 380 } }
  else if (!resDoc["riego"].isNull()) {
    activar  = resDoc["riego"]["activar"].as<bool>();
    duracion = resDoc["riego"]["duracion_min"].as<int>() * 60;
    Serial.println("Formato respuesta: B  (riego.activar / riego.duracion_min)");
  }
  else {
    Serial.println("Aviso: respuesta no contiene instrucción de riego reconocible.");
    return;
  }

  // ---- Ejecutar decisión ----
  if (activar && duracion > 0) {
    activarRiego(duracion);  // La función interna limita a DURACION_MAX_SEG
  } else {
    Serial.println("Sin riego en este ciclo.");
  }
}

// ============================================================
//  SETUP
// ============================================================

void setup() {
  Serial.begin(9600);
  delay(300);

  Serial.println("");
  Serial.println("==============================");
  Serial.println("  COPGO ESP32 FIRMWARE v2.0  ");
  Serial.println("==============================");

  // ---- Relés: apagados por defecto (active LOW → HIGH = OFF) ----
  pinMode(RELAY_VALVULA, OUTPUT);
  pinMode(RELAY_BOMBA,   OUTPUT);
  digitalWrite(RELAY_VALVULA, HIGH);
  digitalWrite(RELAY_BOMBA,   HIGH);

  // ---- LEDs: todos apagados al inicio ----
  pinMode(LED_SISTEMA, OUTPUT);
  pinMode(LED_BOMBA,   OUTPUT);
  pinMode(LED_VALVULA, OUTPUT);
  pinMode(LED_FLUJO,   OUTPUT);
  digitalWrite(LED_SISTEMA, LOW);
  digitalWrite(LED_BOMBA,   LOW);
  digitalWrite(LED_VALVULA, LOW);
  digitalWrite(LED_FLUJO,   LOW);

  // ---- Sensor de flujo ----
  pinMode(FLOW_PIN, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(FLOW_PIN), pulseCounter, FALLING);

  // ---- Botón de reset físico [RESET_BTN] ----
  // Comentar la siguiente línea si el pin 32 genera conflicto de hardware.
  pinMode(RESET_CONFIG_PIN, INPUT_PULLUP);

  // ---- ADC 12 bits ----
  analogReadResolution(12);

  // ---- Inicializar WiFi en modo STA para poder leer la MAC ----
  WiFi.mode(WIFI_STA);
  cfg_device_id = generarDeviceID();
  Serial.print("Device ID : "); Serial.println(cfg_device_id);

  // ---- Cargar configuración desde NVS ----
  bool tieneConfig = cargarConfiguracion();

  // ============================================================
  //  DECISIÓN: ¿Modo configuración o modo normal?
  // ============================================================

  if (!tieneConfig) {
    // ---- Sin config guardada → modo configuración (AP) ----
    iniciarModoConfiguracion();

  } else {
    // ---- Config presente → intentar conectar al WiFi guardado ----
    bool conectado = false;

    for (int intento = 0; intento < WIFI_MAX_RETRY; intento++) {
      Serial.print("Intento WiFi ");
      Serial.print(intento + 1);
      Serial.print("/");
      Serial.println(WIFI_MAX_RETRY);

      conectado = conectarWiFi();
      if (conectado) break;

      Serial.println("Reintentando en 3 s...");
      delay(3000);
    }

    if (!conectado) {
      // WiFi no disponible → modo configuración SIN borrar datos
      // El usuario puede reconfigurar el SSID/password desde la app.
      Serial.println("⚠️  No se pudo conectar al WiFi guardado.");
      Serial.println("    Entrando a modo configuración (config conservada).");
      iniciarModoConfiguracion();

    } else {
      // ---- Modo normal ----
      modoConfiguracion = false;
      secuenciaInicio();

      // Exponer solo /status en modo normal
      server.on("/status", HTTP_GET, handleStatus);
      server.begin();

      Serial.println("==============================");
      Serial.println("  SISTEMA DE RIEGO INICIADO  ");
      Serial.println("==============================");
      Serial.print("Device ID  : "); Serial.println(cfg_device_id);
      Serial.print("Parcela    : "); Serial.println(cfg_parcela_id);
      Serial.print("API URL    : "); Serial.println(cfg_api_url);
      Serial.print("Lat / Lon  : ");
      Serial.print(cfg_lat, 6); Serial.print(" / "); Serial.println(cfg_lon, 6);
    }
  }
}

// ============================================================
//  LOOP
// ============================================================

void loop() {

  // ---- Botón de reset físico (siempre activo) ----
  // [RESET_BTN] Comentar la siguiente línea si se eliminó el pin.
  verificarBotonReset();

  // ============================================================
  //  RAMA A: MODO CONFIGURACIÓN
  //  Solo procesa peticiones HTTP del servidor AP.
  // ============================================================

  if (modoConfiguracion) {
    parpadeoLentoSistema();   // LED_SISTEMA parpadea lento
    server.handleClient();    // Atender peticiones de la app / navegador
    return;                   // No ejecutar lógica de sensores ni riego
  }

  // ============================================================
  //  RAMA B: MODO NORMAL — Ciclo de monitoreo y riego
  // ============================================================

  // LED sistema fijo = operación normal
  digitalWrite(LED_SISTEMA, HIGH);

  // Atender /status si alguien la consulta durante operación
  server.handleClient();

  // ---- Verificar / reconectar WiFi ----
  reconectarWiFi();

  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("Sin WiFi. Esperando próximo ciclo (5 s).");
    delay(5000);
    return;
  }

  // ---- Leer humedad (promedio filtrado, 20 muestras) ----
  float humedadPCT = leerHumedadFiltrada();

  // ---- Leer caudal durante 1 segundo ----
  pulseCount = 0;
  delay(1000);
  flowRate = (float)pulseCount / 7.5f;

  // ---- Log de sensores ----
  Serial.println("");
  Serial.println("===============");
  Serial.print("Humedad (%):    "); Serial.println(humedadPCT, 2);
  Serial.print("Caudal (L/min): "); Serial.println(flowRate, 3);

  // ---- Enviar a Cloud Run y actuar según respuesta ----
  enviarDatosAPI(humedadPCT, flowRate);

  // ---- Espera entre ciclos ----
  delay(5000);
}
