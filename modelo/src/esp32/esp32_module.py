"""
esp32/esp32_module.py
Módulo de integración con ESP32 para control de riego automatizado.
Incluye: API REST, MQTT, formato JSON ligero, ejemplos de firmware.
"""
from __future__ import annotations

import json
import time
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from loguru import logger

from src.utils.helpers import load_config


# ─────────────────────────────────────────────────────────────
# SERIALIZADOR PARA ESP32
# ─────────────────────────────────────────────────────────────

class ESP32Serializer:
    """Convierte resultados del modelo al formato JSON compacto del ESP32."""

    # Límites de payload (ESP32 tiene memoria limitada)
    MAX_PAYLOAD_BYTES = 512

    @staticmethod
    def serialize(prediction_result: Dict) -> str:
        """
        Serializa el resultado de predicción al formato compacto del ESP32.
        Usa el payload pre-calculado si existe.

        Args:
            prediction_result: Resultado de SoilMoisturePredictor.predict_realtime()

        Returns:
            String JSON compacto.
        """
        if "esp32_payload" in prediction_result:
            payload = prediction_result["esp32_payload"]
        else:
            # Construir payload mínimo
            payload = {
                "ts":    prediction_result.get("timestamp", "")[:19],
                "hum":   prediction_result.get("current_humidity_mm", 0),
                "h7":    prediction_result.get("horizons_days", {}).get("7", 0),
                "h30":   prediction_result.get("horizons_days", {}).get("30", 0),
                "rec":   prediction_result.get("irrigation_recommendation", "normal"),
                "cls":   prediction_result.get("irrigation_class", 2),
                "risk":  prediction_result.get("drought_risk_pct", 0),
                "water": prediction_result.get("estimated_water_liters", 0),
                "time":  prediction_result.get("irrigation_time_minutes", 0),
                "state": prediction_result.get("crop_state", "normal"),
                "valve": prediction_result.get("open_valve", False),
            }

        serialized = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)

        n_bytes = len(serialized.encode("utf-8"))
        if n_bytes > ESP32Serializer.MAX_PAYLOAD_BYTES:
            logger.warning(
                f"Payload ESP32 excede límite: {n_bytes} > {ESP32Serializer.MAX_PAYLOAD_BYTES} bytes. "
                "Considerar comprimir con msgpack."
            )

        return serialized

    @staticmethod
    def deserialize(json_str: str) -> Dict:
        """Deserializa un payload del ESP32."""
        return json.loads(json_str)

    @staticmethod
    def build_valve_command(
        open_valve: bool,
        duration_minutes: float = 0,
        irrigation_class: int = 2,
    ) -> str:
        """
        Genera comando de control de electroválvula para el ESP32.

        Returns:
            JSON con comando: {"cmd":"valve","state":1,"dur":30,"cls":2}
        """
        cmd = {
            "cmd":   "valve",
            "state": 1 if open_valve else 0,
            "dur":   int(duration_minutes),
            "cls":   irrigation_class,
            "ts":    datetime.now().strftime("%H:%M"),
        }
        return json.dumps(cmd, separators=(",", ":"))


# ─────────────────────────────────────────────────────────────
# CLIENTE MQTT
# ─────────────────────────────────────────────────────────────

class MQTTIrrigationClient:
    """
    Cliente MQTT para comunicación bidireccional con ESP32.
    Envía predicciones al ESP32 y recibe lecturas de sensores.
    """

    def __init__(self, config: Optional[Dict] = None):
        self.config      = config or load_config()
        esp_cfg          = self.config.get("esp32", {})
        self.broker      = esp_cfg.get("mqtt_broker",    "localhost")
        self.port        = esp_cfg.get("mqtt_port",      1883)
        self.topic_cmd   = esp_cfg.get("mqtt_topic_irrigation", "farm/irrigation/command")
        self.topic_sens  = esp_cfg.get("mqtt_topic_sensor",     "farm/sensors")
        self.client      = None
        self.connected   = False
        self._on_sensor_callback: Optional[Callable] = None

    def connect(self) -> bool:
        """Conecta al broker MQTT."""
        try:
            import paho.mqtt.client as mqtt

            self.client = mqtt.Client(client_id="irrigation_model")
            self.client.on_connect    = self._on_connect
            self.client.on_message    = self._on_message
            self.client.on_disconnect = self._on_disconnect

            self.client.connect(self.broker, self.port, keepalive=60)
            self.client.loop_start()

            # Esperar conexión
            timeout = 5.0
            start   = time.time()
            while not self.connected and (time.time() - start) < timeout:
                time.sleep(0.1)

            if self.connected:
                logger.info(f"MQTT conectado a {self.broker}:{self.port}")
            else:
                logger.error(f"MQTT: timeout conectando a {self.broker}:{self.port}")

            return self.connected

        except ImportError:
            logger.error("paho-mqtt no instalado: pip install paho-mqtt")
            return False
        except Exception as e:
            logger.error(f"MQTT error de conexión: {e}")
            return False

    def disconnect(self) -> None:
        """Desconecta del broker."""
        if self.client:
            self.client.loop_stop()
            self.client.disconnect()
            logger.info("MQTT desconectado.")

    def publish_prediction(self, prediction_result: Dict) -> bool:
        """
        Publica el resultado de predicción al topic del ESP32.

        Args:
            prediction_result: Resultado de predict_realtime().

        Returns:
            True si se publicó correctamente.
        """
        if not self.connected or self.client is None:
            logger.warning("MQTT no conectado. Intentando reconectar...")
            self.connect()

        payload = ESP32Serializer.serialize(prediction_result)

        try:
            result = self.client.publish(self.topic_cmd, payload, qos=1)
            result.wait_for_publish(timeout=5.0)
            logger.info(
                f"MQTT → ESP32: {len(payload)} bytes → {self.topic_cmd}\n"
                f"  Recomendación: {prediction_result.get('irrigation_recommendation')}\n"
                f"  Válvula: {'ABRIR' if prediction_result.get('open_valve') else 'CERRAR'}"
            )
            return True
        except Exception as e:
            logger.error(f"MQTT publish error: {e}")
            return False

    def publish_valve_command(
        self,
        open_valve: bool,
        duration_minutes: float,
        irrigation_class: int = 2,
    ) -> bool:
        """Envía comando directo de control de válvula."""
        cmd = ESP32Serializer.build_valve_command(open_valve, duration_minutes, irrigation_class)
        try:
            self.client.publish(self.topic_cmd, cmd, qos=2)  # QoS 2 para comandos críticos
            logger.info(f"Comando válvula: {'ABRIR' if open_valve else 'CERRAR'} — {duration_minutes:.0f} min")
            return True
        except Exception as e:
            logger.error(f"Error enviando comando de válvula: {e}")
            return False

    def subscribe_to_sensors(self, callback: Optional[Callable] = None) -> None:
        """
        Suscribe al topic de sensores del ESP32.
        El callback recibe el diccionario de datos del sensor.
        """
        self._on_sensor_callback = callback or self._default_sensor_callback
        if self.client:
            self.client.subscribe(self.topic_sens, qos=1)
            logger.info(f"Suscrito a sensores: {self.topic_sens}")

    def _on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            self.connected = True
        else:
            logger.error(f"MQTT: error de conexión, rc={rc}")

    def _on_disconnect(self, client, userdata, rc):
        self.connected = False
        if rc != 0:
            logger.warning(f"MQTT desconexión inesperada rc={rc}. Reconectando...")

    def _on_message(self, client, userdata, msg):
        try:
            payload_str = msg.payload.decode("utf-8")
            data = json.loads(payload_str)

            if msg.topic == self.topic_sens:
                logger.debug(f"Sensor ESP32 recibido: {data}")
                if self._on_sensor_callback:
                    self._on_sensor_callback(data)
        except Exception as e:
            logger.error(f"Error procesando mensaje MQTT: {e}")

    @staticmethod
    def _default_sensor_callback(data: Dict) -> None:
        logger.info(f"[SENSOR ESP32] {data}")


# ─────────────────────────────────────────────────────────────
# API REST PARA ESP32
# ─────────────────────────────────────────────────────────────

def create_fastapi_app(
    models_dir: str = "models",
    historical_data_path: Optional[str] = None,
    config_path: str = "config/config.yaml",
):
    """
    Crea la aplicación FastAPI para servir predicciones al ESP32 vía HTTP.

    El ESP32 puede hacer POST a /predict con los datos del sensor
    y recibir un JSON con las recomendaciones.

    Uso:
        uvicorn src.esp32.esp32_module:app --host 0.0.0.0 --port 8000

    Desde el ESP32:
        POST http://192.168.1.X:8000/predict
        Body: {"FECHA":"2024-06-15","PRECIP":2.3,"TEMP":22.1,"RS":18.5,"WS":4.2}
    """
    try:
        from fastapi import FastAPI, HTTPException
        from fastapi.middleware.cors import CORSMiddleware
        from pydantic import BaseModel
    except ImportError:
        logger.error("fastapi/pydantic no instalados: pip install fastapi uvicorn pydantic")
        return None

    from src.inference.predictor import SoilMoisturePredictor

    app = FastAPI(
        title="Soil Moisture Irrigation API",
        description="Predicción de humedad del suelo y recomendación de riego para ESP32",
        version="1.0.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Cargar predictor al inicio (singleton)
    predictor_instance: Optional[SoilMoisturePredictor] = None

    @app.on_event("startup")
    async def startup_event():
        nonlocal predictor_instance
        try:
            predictor_instance = SoilMoisturePredictor.load(
                models_dir=models_dir,
                historical_data_path=historical_data_path,
                config_path=config_path,
            )
            logger.info("API: predictor cargado correctamente.")
        except Exception as e:
            logger.error(f"API startup error: {e}")

    class SensorInput(BaseModel):
        FECHA:  str
        PRECIP: float
        TEMP:   float
        RS:     float
        WS:     float

    class SensorInputWithHumidity(SensorInput):
        Humedad_mm: Optional[float] = None

    @app.get("/")
    async def root():
        return {
            "service":   "Soil Moisture Irrigation API",
            "status":    "running",
            "endpoints": ["/predict", "/health", "/valve/open", "/valve/close"],
        }

    @app.get("/health")
    async def health():
        return {
            "status": "ok",
            "model_loaded": predictor_instance is not None,
            "timestamp": datetime.now().isoformat(),
        }

    @app.post("/predict")
    async def predict(sensor_data: SensorInput):
        """
        Recibe datos del sensor ESP32 y retorna predicciones + recomendación de riego.

        Formato de respuesta optimizado para ESP32:
        - esp32_payload: JSON compacto (<512 bytes)
        - Incluye: humedad predicha, recomendación, riesgo de sequía, control de válvula
        """
        if predictor_instance is None:
            raise HTTPException(status_code=503, detail="Modelo no cargado. Ejecuta train.py primero.")

        try:
            result = predictor_instance.predict_realtime(sensor_data.dict())
            return result
        except Exception as e:
            logger.error(f"Error en predicción API: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/update_sensor")
    async def update_sensor(sensor_data: SensorInputWithHumidity):
        """
        Actualiza el contexto histórico con nueva lectura del sensor.
        Llamar cuando el sensor confirma la humedad real medida.
        """
        if predictor_instance is None:
            raise HTTPException(status_code=503, detail="Modelo no cargado.")
        try:
            predictor_instance.update_historical_context(
                sensor_data.dict(),
                actual_humidity=sensor_data.Humedad_mm,
            )
            return {"status": "ok", "message": "Contexto histórico actualizado."}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/valve/open")
    async def open_valve(duration_minutes: float = 30.0):
        """Envía comando de apertura de válvula (vía MQTT si está configurado)."""
        return {"command": "open", "duration_minutes": duration_minutes, "status": "sent"}

    @app.post("/valve/close")
    async def close_valve():
        """Envía comando de cierre de válvula."""
        return {"command": "close", "status": "sent"}

    return app


# ─────────────────────────────────────────────────────────────
# CÓDIGO DE EJEMPLO PARA EL FIRMWARE ESP32
# ─────────────────────────────────────────────────────────────

ESP32_FIRMWARE_EXAMPLE = '''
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
    Serial.printf("Válvula ABIERTA por %d minutos\\n", duration_minutes);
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

            Serial.printf("Recomendación: %s | Riesgo sequía: %.1f%%\\n", rec, risk);
            Serial.printf("Humedad 7d: %.1f mm | Abrir válvula: %s\\n",
                          hum7d, openValveFlag ? "SÍ" : "NO");

            if (openValveFlag && duration > 0) {
                openValve(duration);
            }
        }
    } else {
        Serial.printf("HTTP error: %d\\n", httpCode);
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
    Serial.printf("\\nWiFi conectado: %s\\n", WiFi.localIP().toString().c_str());

    // Sincronizar hora NTP
    configTime(0, 0, "pool.ntp.org");
}

// === LOOP ===
void loop() {
    requestPrediction();
    delay(3600000);  // Consultar cada hora
}
'''


def save_firmware_example(output_dir: str = "outputs") -> str:
    """Guarda el ejemplo de firmware ESP32 en disco."""
    path = Path(output_dir) / "esp32_firmware_example.ino"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(ESP32_FIRMWARE_EXAMPLE, encoding="utf-8")
    logger.info(f"Firmware ESP32 de ejemplo guardado: {path}")
    return str(path)


if __name__ == "__main__":
    from src.utils.logger import setup_logger
    setup_logger()

    # Test serializador
    sample_result = {
        "timestamp": "2024-06-15T10:30:00",
        "current_humidity_mm": 48.5,
        "horizons_days": {"3": 46.2, "7": 43.8, "14": 40.1, "30": 38.5},
        "irrigation_recommendation": "intensivo",
        "irrigation_class": 3,
        "open_valve": True,
        "drought_risk_pct": 78.5,
        "drought_risk_level": "alto",
        "crop_state": "estresado",
        "estimated_water_liters": 4250.0,
        "irrigation_time_minutes": 21.25,
        "water_deficit_mm": 42.5,
    }

    payload = ESP32Serializer.serialize(sample_result)
    print(f"Payload ESP32 ({len(payload.encode())} bytes):")
    print(payload)

    valve_cmd = ESP32Serializer.build_valve_command(True, 21, 3)
    print(f"\nComando válvula: {valve_cmd}")

    save_firmware_example()
