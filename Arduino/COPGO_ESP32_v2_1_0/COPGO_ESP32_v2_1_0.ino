// ============================================================
//  COPGO — FIRMWARE UNIVERSAL ESP32  v2.1.0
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
//
//  v2.1.0 — Correcciones de robustez en sensor de flujo YF-S201:
//    · Filtro antirruido por debounce temporal en ISR (micros()).
//    · Lectura atómica de pulseCount con noInterrupts/interrupts.
//    · Validación por umbral mínimo y máximo de pulsos/segundo.
//    · Protección de bomba basada en segundosSinFlujoReal (≥5 s),
//      ya no en litrosTotales (vulnerable a pulsos falsos).
//    · Logs extendidos: pulsos_raw, pulsos_validos, sin_flujo.
//    · Función diagnosticarRuidoFlujo() para calibración en campo.
//    · Verificación de ruido antes de cada ciclo de riego.
//    · Medición de caudal en loop() también filtrada y validada.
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

#define FIRMWARE_VERSION  "2.1.0"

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

const int   ADC_SECO       = 3760;   // ADC en aire / suelo completamente seco
const int   ADC_MOJADO     = 1020;   // ADC en agua / suelo saturado
const float HUMEDAD_MAX_MM = 130.0;  // Agua disponible máxima en mm
const int FLOW_STARTUP_IGNORE_SEG = 3;
// ============================================================
// CALIBRACIÓN — SENSOR DE FLUJO YF-S201
// ------------------------------------------------------------
//  Recomendaciones de hardware para reducir ruido eléctrico:
//
//    · Pull-up externo:
//        GPIO27 → resistencia 4.7 kΩ o 10 kΩ → 3.3 V
//
//    · Filtro paso-bajo RC (suprime transitorios):
//        GPIO27 → capacitor 100 nF → GND
//
//    · El sensor DEBE compartir GND con el ESP32.
//
//    ⚠️  NO conectar pull-up a 5 V: los GPIO del ESP32
//        son tolerantes únicamente a 3.3 V.
//
//  Unidades YF-S201:
//    caudal L/min       = pulsos_por_segundo / 7.5
//    litros en 1 segundo = pulsos_por_segundo / 450.0
// ------------------------------------------------------------

volatile int           pulseCount      = 0;     // Conteo acumulado desde ISR
volatile bool          blinkFlowLed    = false;  // Señal al loop para parpadear LED
volatile unsigned long lastPulseMicros = 0;      // Tiempo del último pulso válido (µs)

float  flowRate      = 0.0;   // Caudal último medido en el loop normal (L/min)
float  litrosTotales = 0.0;   // Volumen acumulado del evento de riego activo (L)

// Factor de calibración: pulsos por litro (YF-S201 típico)
const float FACTOR_CALIBRACION = 450.0;

// ---- Constantes antirruido ----------------------------------------
// Ajustar estos valores tras pruebas reales con el sensor y agua:
//
//   FLOW_DEBOUNCE_US      : Período mínimo entre dos pulsos aceptados
//                           por la ISR. 10 000 µs → máx. 100 pulsos/s
//                           aceptados, suficiente para el YF-S201 en
//                           la maqueta. Reducir si se usa un caudal
//                           muy alto; aumentar si persiste el ruido.
//
//   MIN_PULSOS_FLUJO_REAL : Pulsos/s por debajo de este valor se
//                           consideran ruido o flujo insuficiente.
//                           Con el YF-S201 el caudal mínimo medible
//                           es ~1 L/min → ~7.5 pulsos/s.
//                           Usar 30 como margen seguro de filtrado.
//
//   MAX_PULSOS_VALIDOS_SEG: Pulsos/s por encima de este valor se
//                           consideran señal anómala (cortocircuito,
//                           interferencia fuerte o sensor dañado).
//                           500 p/s equivale a ~66 L/min, imposible
//                           en la maqueta de prototipo.
// -----------------------------------------------------------------------

const unsigned long FLOW_DEBOUNCE_US       = 10000; // µs  (ajustable)
const int           MIN_PULSOS_FLUJO_REAL  = 10;    // pulsos/s mínimos válidos (ajustable)
const int           MAX_PULSOS_VALIDOS_SEG = 500;   // pulsos/s máximos válidos (ajustable)
const int MAX_SEGUNDOS_SIN_FLUJO = 5;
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

bool          modoConfiguracion = false;
unsigned long lastBlinkTime     = 0;
bool          blinkState        = false;

// ============================================================
// OBJETOS GLOBALES
// ============================================================

Preferences prefs;
WebServer   server(80);

// ============================================================
//  ISR — SENSOR DE FLUJO (con filtro antirruido por debounce)
// ------------------------------------------------------------
//  El filtro descarta pulsos que llegan en menos de
//  FLOW_DEBOUNCE_US microsegundos desde el pulso anterior.
//  Esto elimina rebotes mecánicos y transitorios eléctricos
//  inducidos por relés, bomba o electroválvula al conmutar.
//
//  Ejemplo de ruido observado SIN filtro (GPIO a 3.3 V con pull-up):
//    t=1s | pulsos=1   ← ruido residual
//    t=5s | pulsos=3
//    t=7s | pulsos=9
//    t=9s | pulsos=23  ← ráfaga por conmutación de relé
//
//  Con FLOW_DEBOUNCE_US = 10 000 µs el mismo ruido queda
//  reducido a 0–1 pulsos/s, muy por debajo de MIN_PULSOS_FLUJO_REAL.
// ============================================================

void IRAM_ATTR pulseCounter() {
  unsigned long now = micros();

  // Aceptar el pulso únicamente si ha transcurrido el tiempo
  // mínimo de debounce desde el último pulso válido.
  if (now - lastPulseMicros > FLOW_DEBOUNCE_US) {
    pulseCount++;
    blinkFlowLed    = true;
    lastPulseMicros = now;
  }
  // Pulso rechazado → llega antes del debounce → es ruido eléctrico
}

// ============================================================
//  LECTURA ATÓMICA Y RESET DE pulseCount
// ------------------------------------------------------------
//  Deshabilita las interrupciones durante la copia del contador
//  para evitar condición de carrera entre la ISR y el loop().
//  Siempre usar esta función en lugar de leer pulseCount directamente.
// ============================================================

int leerYResetearPulsosFlujo() {
  noInterrupts();
  int pulsos = pulseCount;
  pulseCount = 0;
  interrupts();
  return pulsos;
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
  prefs.begin("copgo", true);

  cfg_configured = prefs.getBool  ("configured", false);
  cfg_ssid       = prefs.getString("ssid",        "");
  cfg_password   = prefs.getString("password",    "");
  cfg_parcela_id = prefs.getString("parcela_id",  "");
  cfg_api_url    = prefs.getString("api_url",     "");
  cfg_lat        = prefs.getFloat ("lat",          0.0);
  cfg_lon        = prefs.getFloat ("lon",          0.0);
  cfg_device_id  = prefs.getString("device_id",   "");

  prefs.end();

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
  prefs.begin("copgo", false);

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

void handleRoot() {
  server.send(200, "text/html", generarHTMLConfig());
}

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

void handleConfig() {
  String bodyRaw = server.arg("plain");

  String rx_ssid, rx_password, rx_parcela_id, rx_api_url;
  float  rx_lat = 0.0, rx_lon = 0.0;
  bool   respuestaHTML = false;

  if (server.arg("ssid").length() > 0) {
    rx_ssid        = server.arg("ssid");
    rx_password    = server.arg("password");
    rx_parcela_id  = server.arg("parcela_id");
    rx_api_url     = server.arg("api_url");
    rx_lat         = server.arg("lat").toFloat();
    rx_lon         = server.arg("lon").toFloat();
    respuestaHTML  = true;
  } else {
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

  Serial.println("--- POST /config recibido ---");
  Serial.print("SSID recibido : "); Serial.println(rx_ssid);
  Serial.println("Password      : ********");
  Serial.print("Parcela ID    : "); Serial.println(rx_parcela_id);
  Serial.print("API URL       : "); Serial.println(rx_api_url);
  Serial.print("Lat / Lon     : ");
  Serial.print(rx_lat, 6); Serial.print(" / "); Serial.println(rx_lon, 6);

  guardarConfiguracion(rx_ssid, rx_password, rx_parcela_id, rx_api_url, rx_lat, rx_lon);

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

void handleNotFound() {
  server.send(404, "application/json", "{\"error\":\"endpoint no encontrado\"}");
}

// ============================================================
//  INICIAR MODO CONFIGURACIÓN (Access Point + WebServer)
// ============================================================

void iniciarModoConfiguracion() {
  modoConfiguracion = true;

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
// ============================================================

void reconectarWiFi() {
  if (WiFi.status() == WL_CONNECTED) return;

  Serial.println("WiFi perdido. Intentando reconectar...");
  WiFi.disconnect();
  delay(500);

  bool ok = conectarWiFi();
  if (!ok) {
    Serial.println("Reconexión fallida. Se reintentará en el próximo ciclo.");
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
//  DIAGNÓSTICO DE RUIDO EN SENSOR DE FLUJO
// ------------------------------------------------------------
//  Mide pulsos durante 'segundos' con bomba y válvula APAGADAS.
//  Imprime pulsos/s y clasifica si corresponden a ruido bajo,
//  ruido anómalo, o a flujo inesperado.
//
//  CÓMO USAR:
//    1. Descomentar la llamada diagnosticarRuidoFlujo(5) en setup().
//    2. Energizar el circuito completo (relés, bomba, cables).
//    3. No encender la bomba ni abrir la llave de agua.
//    4. Leer el monitor serial a 9600 bps.
//    5. Observar la columna "pulsos_raw". Si es consistentemente
//       inferior a MIN_PULSOS_FLUJO_REAL, el umbral está bien.
//       Si supera el umbral, aumentar MIN_PULSOS_FLUJO_REAL o
//       reducir FLOW_DEBOUNCE_US.
//    6. Comentar la llamada nuevamente antes de producción.
//
//  Esta función no activa bomba ni válvula.
// ============================================================

void diagnosticarRuidoFlujo(int segundos) {
  Serial.println("");
  Serial.println("============================================");
  Serial.println("   DIAGNÓSTICO DE RUIDO — SENSOR DE FLUJO  ");
  Serial.print  ("   Duración: "); Serial.print(segundos);
  Serial.println(" s  |  Bomba y válvula APAGADAS");
  Serial.println("============================================");
  Serial.println("t(s) | pulsos_raw | clasificación");
  Serial.println("-----|------------|-------------------------------");

  for (int s = 1; s <= segundos; s++) {
    leerYResetearPulsosFlujo();   // ventana limpia
    delay(1000);
    int p = leerYResetearPulsosFlujo();

    Serial.print(s < 10 ? "  " : " ");
    Serial.print(s);
    Serial.print("   |     ");
    Serial.print(p < 10 ? "  " : (p < 100 ? " " : ""));
    Serial.print(p);
    Serial.print("    | ");

    if (p == 0) {
      Serial.println("Sin actividad — OK");
    } else if (p < MIN_PULSOS_FLUJO_REAL) {
      Serial.println("Ruido bajo (filtrado por umbral MIN)");
    } else if (p > MAX_PULSOS_VALIDOS_SEG) {
      Serial.println("Ruido anomalo (supera umbral MAX) — revisar circuito");
    } else {
      Serial.print("*** FLUJO DETECTADO sin agua (");
      Serial.print(p);
      Serial.println(" p/s) — revisar circuito o aumentar MIN_PULSOS_FLUJO_REAL ***");
    }
  }

  Serial.println("--- Fin diagnóstico ---");
  Serial.println("");
}

// ============================================================
//  VERIFICACIÓN DE RUIDO PREVIO AL RIEGO
// ------------------------------------------------------------
//  Mide 2 segundos antes de activar la bomba.
//  No cancela el riego; solo emite advertencia informativa.
//  Útil para detectar si el ruido eléctrico varía en el tiempo.
// ============================================================

void verificarRuidoInicial() {
  Serial.println("Verificando ruido inicial en sensor de flujo...");

  leerYResetearPulsosFlujo();
  delay(1000);
  int p1 = leerYResetearPulsosFlujo();

  leerYResetearPulsosFlujo();
  delay(1000);
  int p2 = leerYResetearPulsosFlujo();

  int promedio = (p1 + p2) / 2;

  Serial.print("Pulsos/s sin bomba (media 2 s): ");
  Serial.println(promedio);

  if (promedio == 0) {
    Serial.println("OK: Sin pulsos detectados previo al riego.");
  } else if (promedio < MIN_PULSOS_FLUJO_REAL) {
    Serial.println("Advertencia: pulsos previos detectados (< umbral MIN).");
    Serial.println("             El filtro debería absorberlos durante el riego.");
  } else {
    Serial.println("Advertencia: pulsos previos >= MIN_PULSOS_FLUJO_REAL.");
    Serial.println("             Considerar aumentar MIN_PULSOS_FLUJO_REAL.");
    Serial.println("             Riego continúa, pero revisar el circuito.");
  }
}

// ============================================================
//  ACTIVAR CICLO DE RIEGO  (versión robusta v2.1.0)
// ------------------------------------------------------------
//  Cambios respecto a v2.0.0:
//
//  1. pulseCount se lee y resetea de forma atómica mediante
//     leerYResetearPulsosFlujo() al inicio y al final de cada
//     ventana de 1 segundo. Elimina la condición de carrera.
//
//  2. Cada segundo se validan los pulsosCrudos:
//       < MIN_PULSOS_FLUJO_REAL  → ruido / flujo insuficiente
//       > MAX_PULSOS_VALIDOS_SEG → señal anómala
//       dentro del rango         → flujo real confirmado
//
//  3. Solo se acumulan litros cuando pulsosValidos > 0.
//
//  4. Protección de bomba: se detiene cuando
//     segundosSinFlujoReal >= 5 (consecutivos), sin importar
//     cuántos litros falsos hayan acumulado pulsos de ruido.
//
//  5. Log extendido por segundo:
//     t | pulsos_raw | pulsos_validos | L/s | total L | sin_flujo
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

  // ---- Verificar ruido eléctrico antes de arrancar bomba ----
  verificarRuidoInicial();

  Serial.println("");
  Serial.print(">>> RIEGO ACTIVADO por ");
  Serial.print(duracion);
  Serial.println(" s");

  litrosTotales = 0.0f;
  int segundosSinFlujoReal = 0;

  // Limpiar contador antes de encender bomba
  leerYResetearPulsosFlujo();

  // ---- Encender bomba ----
  digitalWrite(RELAY_BOMBA, LOW);
  digitalWrite(LED_BOMBA, HIGH);
  delay(500);

  // ---- Abrir electroválvula ----
  digitalWrite(RELAY_VALVULA, LOW);
  digitalWrite(LED_VALVULA, HIGH);

  unsigned long inicio = millis();

  // ========== Bucle principal de riego ==========
  while (true) {

    // ---- Ventana limpia de medición de 1 segundo ----
    leerYResetearPulsosFlujo();
    unsigned long t0 = millis();

    while (millis() - t0 < 1000) {
      if (blinkFlowLed) {
        digitalWrite(LED_FLUJO, HIGH);
        delay(10);
        digitalWrite(LED_FLUJO, LOW);
        blinkFlowLed = false;
      }
    }

    // ---- Leer pulsos crudos del segundo ----
    int pulsosCrudos = leerYResetearPulsosFlujo();
    int pulsosValidos = 0;
    float litrosSegundo = 0.0f;

    int seg = (int)((millis() - inicio) / 1000);

    // ======================================================
    // FASE DE ESTABILIZACIÓN
    // Durante los primeros segundos NO se suman litros.
    // Esto evita que el ruido inicial de relés/bomba sea contado.
    // ======================================================
    bool enEstabilizacion = seg <= FLOW_STARTUP_IGNORE_SEG;

    if (enEstabilizacion) {
      Serial.print("t=");
      Serial.print(seg);
      Serial.print("s | pulsos_raw=");
      Serial.print(pulsosCrudos);
      Serial.print(" | pulsos_validos=0");
      Serial.print(" | L/s=0.0000");
      Serial.print(" | total=");
      Serial.print(litrosTotales, 3);
      Serial.println(" L | estabilizando relés/bomba");

      // Si por alguna razón la duración es muy corta, cortar correctamente
      if ((millis() - inicio) >= (unsigned long)(duracion * 1000UL)) {
        Serial.println("Tiempo de riego completado durante estabilización.");
        break;
      }

      continue;
    }

    // ======================================================
    // VALIDACIÓN DE FLUJO REAL
    // ======================================================

    if (pulsosCrudos < MIN_PULSOS_FLUJO_REAL) {
      // Pocos pulsos: ruido o flujo insuficiente
      pulsosValidos = 0;
      segundosSinFlujoReal++;

    } else if (pulsosCrudos > MAX_PULSOS_VALIDOS_SEG) {
      // Demasiados pulsos: lectura anómala
      pulsosValidos = 0;
      segundosSinFlujoReal++;

      Serial.print("Advertencia: pulsos anomalos (");
      Serial.print(pulsosCrudos);
      Serial.print(" p/s > MAX=");
      Serial.print(MAX_PULSOS_VALIDOS_SEG);
      Serial.println("). Segundo descartado.");

    } else {
      // Pulsos dentro del rango válido
      pulsosValidos = pulsosCrudos;
      segundosSinFlujoReal = 0;
    }

    // ======================================================
    // SOLO SUMAR LITROS SI HAY PULSOS VÁLIDOS
    // ======================================================

    litrosSegundo = (float)pulsosValidos / FACTOR_CALIBRACION;
    litrosTotales += litrosSegundo;

    // ---- Log detallado por segundo ----
    Serial.print("t=");
    Serial.print(seg);
    Serial.print("s | pulsos_raw=");
    Serial.print(pulsosCrudos);
    Serial.print(" | pulsos_validos=");
    Serial.print(pulsosValidos);
    Serial.print(" | L/s=");
    Serial.print(litrosSegundo, 4);
    Serial.print(" | total=");
    Serial.print(litrosTotales, 3);
    Serial.print(" L | sin_flujo=");
    Serial.println(segundosSinFlujoReal);

    // ======================================================
    // PROTECCIÓN: SIN FLUJO REAL
    // ======================================================

    if (segundosSinFlujoReal >= 5) {
      Serial.println("PROTECCION: No se detecto flujo real durante 5 segundos consecutivos.");
      Serial.println("            Deteniendo riego para proteger la bomba.");
      break;
    }

    // ======================================================
    // CORTE POR TIEMPO
    // ======================================================

    if ((millis() - inicio) >= (unsigned long)(duracion * 1000UL)) {
      Serial.println("Tiempo de riego completado.");
      break;
    }
  }

  // ========== Fin bucle de riego ==========

  // ---- Apagar actuadores (válvula primero, luego bomba) ----
  digitalWrite(RELAY_VALVULA, HIGH);
  digitalWrite(LED_VALVULA, LOW);
  delay(500);

  digitalWrite(RELAY_BOMBA, HIGH);
  digitalWrite(LED_BOMBA, LOW);
  digitalWrite(LED_FLUJO, LOW);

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
//  ENVIAR DATOS A LA API EN CLOUD RUN  (modo normal)
// ------------------------------------------------------------
//  El caudal que se envía a /iot/predict es el caudal validado:
//  0.0 si los pulsos no superan MIN o superan MAX; valor real
//  en L/min si los pulsos están dentro del rango aceptable.
//  La lógica de filtrado es idéntica a la de activarRiego().
// ============================================================

void enviarDatosAPI(float humedadPCT, float caudal) {
  String url = cfg_api_url + "/iot/predict";

  Serial.println("");
  Serial.println("--- Enviando datos a la API ---");
  Serial.print("URL : "); Serial.println(url);

  WiFiClientSecure client;

  // ⚠️  NOTA DE SEGURIDAD:
  // setInsecure() acepta cualquier certificado TLS.
  // Válido para prototipo académico. En producción usar:
  //   client.setCACert(ISRG_Root_X1_PEM);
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

  StaticJsonDocument<512> reqDoc;
  reqDoc["sensor_id"]      = cfg_device_id;
  reqDoc["parcela_id"]     = cfg_parcela_id;
  reqDoc["humedad_mm"]     = humedadPCT;       // Porcentaje de humedad
  reqDoc["caudal_l_min"]   = caudal;           // Caudal validado (0.0 si es ruido)
  reqDoc["bomba_activa"]   = (digitalRead(RELAY_BOMBA)   == LOW);
  reqDoc["valvula_activa"] = (digitalRead(RELAY_VALVULA) == LOW);
  reqDoc["timestamp"]      = (unsigned long)millis();
  reqDoc["lat"]            = cfg_lat;
  reqDoc["lon"]            = cfg_lon;

  String jsonString;
  serializeJson(reqDoc, jsonString);

  Serial.print("JSON enviado : ");
  Serial.println(jsonString);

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
  // Opción B: { "riego": { "activar": true, "duracion_min": 45 } }
  else if (!resDoc["riego"].isNull()) {
    activar  = resDoc["riego"]["activar"].as<bool>();
    duracion = resDoc["riego"]["duracion_min"].as<int>() * 60;
    Serial.println("Formato respuesta: B  (riego.activar / riego.duracion_min)");
  }
  else {
    Serial.println("Aviso: respuesta no contiene instrucción de riego reconocible.");
    return;
  }

  if (activar && duracion > 0) {
    activarRiego(duracion);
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
  Serial.println("  COPGO ESP32 FIRMWARE v2.1  ");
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
  // INPUT_PULLUP activa la resistencia interna (~45 kΩ) del ESP32.
  // Para mayor inmunidad al ruido se recomienda pull-up externo
  // de 4.7 kΩ–10 kΩ a 3.3 V y capacitor 100 nF a GND en GPIO27.
  pinMode(FLOW_PIN, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(FLOW_PIN), pulseCounter, FALLING);

  // ---- Botón de reset físico [RESET_BTN] ----
  // Comentar la siguiente línea si el pin 32 genera conflicto.
  pinMode(RESET_CONFIG_PIN, INPUT_PULLUP);

  // ---- ADC 12 bits ----
  analogReadResolution(12);

  // ---- WiFi STA temporal para leer la MAC ----
  WiFi.mode(WIFI_STA);
  cfg_device_id = generarDeviceID();
  Serial.print("Device ID : "); Serial.println(cfg_device_id);

  // ---- Cargar configuración desde NVS ----
  bool tieneConfig = cargarConfiguracion();

  // ---- Diagnóstico de ruido (descomenta para calibrar, comenta en producción) ----
  // diagnosticarRuidoFlujo(5);

  // ============================================================
  //  DECISIÓN: ¿Modo configuración o modo normal?
  // ============================================================

  if (!tieneConfig) {
    iniciarModoConfiguracion();

  } else {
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
      Serial.println("No se pudo conectar al WiFi guardado.");
      Serial.println("Entrando a modo configuración (config conservada).");
      iniciarModoConfiguracion();

    } else {
      modoConfiguracion = false;
      secuenciaInicio();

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
  // ============================================================

  if (modoConfiguracion) {
    parpadeoLentoSistema();
    server.handleClient();
    return;
  }

  // ============================================================
  //  RAMA B: MODO NORMAL — Ciclo de monitoreo y riego
  // ============================================================

  digitalWrite(LED_SISTEMA, HIGH);
  server.handleClient();
  reconectarWiFi();

  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("Sin WiFi. Esperando próximo ciclo (5 s).");
    delay(5000);
    return;
  }

  // ---- Leer humedad filtrada (20 muestras) ----
  float humedadPCT = leerHumedadFiltrada();

  // ---- Leer caudal durante 1 segundo con validación antirruido ----
  // Usar la misma lógica de filtrado que en activarRiego().
  leerYResetearPulsosFlujo();    // Ventana limpia antes de medir
  delay(1000);
  int   pulsosCrudos     = leerYResetearPulsosFlujo();
  float flowRateValidado = 0.0f;

  if (pulsosCrudos < MIN_PULSOS_FLUJO_REAL) {
    // Ruido o sin flujo — reportar 0 L/min a la API
    flowRateValidado = 0.0f;
    Serial.print("Caudal: pulsos_raw=");
    Serial.print(pulsosCrudos);
    Serial.println(" (< MIN → 0 L/min)");

  } else if (pulsosCrudos > MAX_PULSOS_VALIDOS_SEG) {
    // Señal anómala — reportar 0 L/min y advertir
    flowRateValidado = 0.0f;
    Serial.print("Caudal: pulsos_raw=");
    Serial.print(pulsosCrudos);
    Serial.println(" (> MAX → anomalo, 0 L/min)");

  } else {
    // Pulsos en rango válido — calcular caudal real
    // YF-S201: caudal (L/min) = pulsos_por_segundo / 7.5
    flowRateValidado = (float)pulsosCrudos / 7.5f;
    Serial.print("Caudal: pulsos_raw=");
    Serial.print(pulsosCrudos);
    Serial.print(" | ");
    Serial.print(flowRateValidado, 3);
    Serial.println(" L/min");
  }

  // ---- Log de sensores ----
  Serial.println("");
  Serial.println("===============");
  Serial.print("Humedad (%):    "); Serial.println(humedadPCT, 2);
  Serial.print("Caudal (L/min): "); Serial.println(flowRateValidado, 3);

  // ---- Enviar a Cloud Run y actuar según respuesta ----
  enviarDatosAPI(humedadPCT, flowRateValidado);

  // ---- Espera entre ciclos ----
  delay(5000);
}
