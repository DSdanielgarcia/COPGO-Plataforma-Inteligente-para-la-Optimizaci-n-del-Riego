from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes import parcelas

from api.schemas import (
    IoTPredictionRequest,
    IoTPredictionResponse,
    PredictionRequest,
    PredictionResponse
)

from api.predictor import generar_prediccion

from api.firebase_config import db, firestore
from api.services.firestore_service import (
    guardar_lectura,
    guardar_prediccion,
    actualizar_dashboard
)

from datetime import datetime

# =========================================================
# APP
# =========================================================

app = FastAPI(
    title="copgo AI API",
    version="1.0.0"
)

# =========================================================
# CORS — DEBE IR ANTES DE LOS ROUTERS
# =========================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,   # True + "*" es invalido en browsers
    allow_methods=["*"],
    allow_headers=["*"],
)

# =========================================================
# ROUTERS — DESPUES DEL MIDDLEWARE
# =========================================================

app.include_router(parcelas.router)

# =========================================================
# ROOT
# =========================================================

@app.get("/")
def root():
    return {"status": "online"}

# =========================================================
# PREDICT NORMAL
# =========================================================

@app.post(
    "/predict",
    response_model=PredictionResponse
)
def predict(request: PredictionRequest):

    resultado = generar_prediccion(
        humedad_actual_mm=request.humedad_actual_mm,
        caudal_l_min=0,
        sensor_id="flutter_app",
        parcela_id=request.parcela_id,
        lat=request.lat,
        lon=request.lon,
    )

    return resultado

# =========================================================
# WEATHER ENDPOINT (DIRECT)
# =========================================================

@app.get("/weather/{lat}/{lon}")
def get_weather(lat: float, lon: float):
    from api.services.weather_services import obtener_clima
    return obtener_clima(lat, lon)

# =========================================================
# IOT PREDICT
# =========================================================

@app.post(
    "/iot/predict",
    response_model=IoTPredictionResponse
)
def iot_predict(request: IoTPredictionRequest):

    humedad_mm   = request.humedad_mm
    caudal_l_min = request.caudal_l_min
    sensor_id    = request.sensor_id
    lat          = request.lat
    lon          = request.lon
    parcela_id   = request.parcela_id

    print("\n========== DATOS ESP32 ==========")
    print(f"Sensor:     {sensor_id}")
    print(f"Humedad mm: {humedad_mm}")
    print(f"Caudal L/min: {caudal_l_min}")

    # =====================================================
    # PROTECCION SENSOR
    # =====================================================

    humedad_mm = max(0, min(humedad_mm, 130))

    # =====================================================
    # GUARDAR LECTURA FIRESTORE
    # =====================================================

    lectura_data = {
        "timestamp":      datetime.utcnow(),
        "sensor_id":      sensor_id,
        "humedad_mm":     humedad_mm,
        "caudal_l_min":   caudal_l_min,
        "bomba_activa":   request.bomba_activa,
        "valvula_activa": request.valvula_activa
    }

    guardar_lectura(parcela_id, lectura_data)

    # =====================================================
    # OBTENER CLIMA (SIEMPRE NECESARIO)
    # =====================================================

    # Obtenemos clima mediante IA pero sin disparar lógica de riego pesada aún
    resultado_base = generar_prediccion(
        humedad_actual_mm=humedad_mm,
        caudal_l_min=caudal_l_min,
        sensor_id=sensor_id,
        parcela_id=parcela_id,
        lat=lat,
        lon=lon,
        square_meters=100.0
    )
    clima_data = resultado_base.get("clima", {})

    # =====================================================
    # SUELO YA MUY HUMEDO (BLOQUEO DE SEGURIDAD)
    # =====================================================

    if humedad_mm >= 100:
        print("Suelo suficientemente humedo")

        dashboard_data = {
            "ultima_actualizacion": datetime.utcnow(),
            "humedad_actual":       humedad_mm,
            "estado_actual":        "adecuado",
            "riego_activo":         False,
            "temperatura":          clima_data.get("temp", 0),
            "humedad_aire":         clima_data.get("humidity", 0),
            "viento":               clima_data.get("ws", 0),
            "precipitacion":        clima_data.get("precip", 0),
            "condicion_clima":      clima_data.get("condition", "Despejado"),
            "pronostico_extendido": clima_data.get("forecast", []),
            "sensor_online":        True,
        }
        actualizar_dashboard(parcela_id, dashboard_data)

        return {
            "regar": False,
            "duracion_segundos": 0,
            "litros_objetivo": 0,
            "current_humidity": humedad_mm,
            "predictions": {},
            "states": {},
            "irrigation": {"activate": False, "priority": "baja", "recommendation": "Humedad óptima", "duration_min": 0, "estimated_liters": 0},
            "clima": clima_data,
            "riesgo_sequia": [],
            "historico": [],
            "prediccion_curve": []
        }

    # =====================================================
    # LÓGICA DE CONTROL (AUTO vs MANUAL PERSISTENTE)
    # =====================================================

    parcel_doc = db.collection("parcels").document(parcela_id).get()
    p_data = {}

    if parcel_doc.exists:
        p_data = parcel_doc.to_dict()
        # Verificar si la parcela está eliminada
        if p_data.get("deleted") == True:
            print(f"AVISO: Petición para parcela eliminada '{parcela_id}'")
            return {
                "regar": False,
                "duracion_segundos": 0,
                "litros_objetivo": 0,
                "current_humidity": humedad_mm,
                "predictions": {},
                "states": {},
                "irrigation": {"activate": False, "priority": "baja", "recommendation": "Parcela eliminada", "duration_min": 0, "estimated_liters": 0},
                "clima": clima_data,
                "riesgo_sequia": [],
                "historico": [],
                "prediccion_curve": []
            }
        # Valores por defecto
        irrigation_mode = p_data.get("irrigation_mode", "auto")
        manual_state = p_data.get("manual_irrigation_state", False)

    if irrigation_mode == "manual":
        print(f">>> MODO MANUAL PERSISTENTE ACTIVO: {'FORZAR RIEGO' if manual_state else 'BLOQUEAR RIEGO'}")

        activar = manual_state
        litros_objetivo = 10 if activar else 0
        duracion_segundos = 30 if activar else 0

        resultado = {
            "sensor_id": sensor_id,
            "humedad_actual": humedad_mm,
            "estados": {"3d": p_data.get("estado_actual", "normal")},
            "predicciones": p_data.get("predictions", {}),
            "historico": p_data.get("historico", []),
            "prediccion_curve": p_data.get("prediccion_curve", []),
            "riesgo_sequia": p_data.get("riesgo_sequia", []),
            "clima": clima_data,
            "riego": {
                "prioridad": "manual (override)",
                "recomendacion": "Control manual activo" if activar else "Riego bloqueado manualmente",
                "duration_min": duracion_segundos // 60,
                "litros_estimados": litros_objetivo
            }
        }
    else:
        # =====================================================
        # MODO AUTOMÁTICO -> EJECUTAR MODELO IA
        # =====================================================

        # Obtenemos m2 de la parcela (default 100 si no existe)
        square_meters = p_data.get("square_meters", 100.0)

        # Usamos el resultado de generar_prediccion completo
        resultado = resultado_base
        if square_meters != 100.0:
             # Recalculamos recomendación con m2 reales si es necesario
             # (generar_prediccion ya se llamó arriba, pero podemos optimizar esto)
             resultado = generar_prediccion(
                humedad_actual_mm=humedad_mm,
                caudal_l_min=caudal_l_min,
                sensor_id=sensor_id,
                parcela_id=parcela_id,
                lat=lat,
                lon=lon,
                square_meters=square_meters
            )

        activar         = resultado["riego"]["activar"]
        litros_objetivo = resultado["riego"]["litros_estimados"]

        if caudal_l_min <= 0:
            duracion_segundos = 15
        else:
            duracion_segundos = int((litros_objetivo / caudal_l_min) * 60)

        duracion_segundos = min(duracion_segundos, 600) # Max 10 min

    # =====================================================
    # GUARDAR PREDICCION FIRESTORE
    # =====================================================

    prediccion_data = {
        "timestamp":        datetime.utcnow(),
        "predicciones":     resultado["predicciones"],
        "estados":          resultado["estados"],
        "historico":        resultado["historico"],
        "prediccion_curve": resultado["prediccion_curve"],
        "riesgo_sequia":    resultado["riesgo_sequia"],
        "riego":            resultado["riego"],
        "clima":            resultado["clima"]
    }

    guardar_prediccion(parcela_id, prediccion_data)

    # =====================================================
    # ACTUALIZAR DASHBOARD COMPLETO (Para Flutter Streams)
    # =====================================================

    dashboard_data = {
        "ultima_actualizacion": datetime.utcnow(),
        "humedad_actual":       resultado["humedad_actual"],
        "estado_actual":        resultado["estados"]["3d"],
        "riego_activo":         activar,
        "irrigation_mode":      irrigation_mode,
        "temperatura":          resultado["clima"].get("temp", 0),
        "humedad_aire":         resultado["clima"].get("humidity", 0),
        "viento":               resultado["clima"].get("ws", 0),
        "precipitacion":        resultado["clima"].get("precip", 0),
        "condicion_clima":      resultado["clima"].get("condition", "Despejado"),
        "pronostico_extendido": resultado["clima"].get("forecast", []),
        "sensor_online":        True,

        # Datos para Gráficas y Pronósticos
        "predictions":          resultado["predicciones"],
        "historico":            resultado["historico"],
        "prediccion_curve":     resultado["prediccion_curve"],
        "riesgo_sequia":        resultado["riesgo_sequia"],

        # Datos de Riego para la UI
        "riego": {
            "activate":         activar,
            "priority":         resultado["riego"].get("prioridad", "normal"),
            "recommendation":   resultado["riego"].get("recomendacion", ""),
            "duration_min":     resultado["riego"].get("duration_min", 0),
            "estimated_liters": resultado["riego"].get("litros_estimados", 0),
        }
    }

    actualizar_dashboard(parcela_id, dashboard_data)

    # =====================================================
    # LOGS
    # =====================================================

    print("========== DECISION ==========")
    print(f"Activar:        {activar}")
    print(f"Litros objetivo:{litros_objetivo}")
    print(f"Duracion:       {duracion_segundos}s")

    # =====================================================
    # RESPUESTA ESP32 & FLUTTER
    # =====================================================

    return {
        "regar":            activar,
        "duracion_segundos": duracion_segundos,
        "litros_objetivo":  litros_objetivo,
        "current_humidity": resultado["humedad_actual"],
        "predictions":      resultado["predicciones"],
        "states":           resultado["estados"],
        "irrigation": {
            "activate":          activar,
            "priority":          resultado["riego"].get("prioridad", "normal"),
            "recommendation":    resultado["riego"].get("recomendacion", ""),
            "duration_min":      resultado["riego"].get("duration_min", 0),
            "estimated_liters":  resultado["riego"].get("litros_estimados", 0),
        },
        "clima":            resultado["clima"],
        "riesgo_sequia":    resultado["riesgo_sequia"],
        "historico":        resultado["historico"],
        "prediccion_curve": resultado["prediccion_curve"]
    }
