from datetime import datetime

from api.firebase_config import db, firestore

# =========================
# CREAR PARCELA
# =========================

parcela_ref = db.collection("parcelas").document()

parcela_data = {
    "nombre": "Parcela Norte",
    "metros_cuadrados": 1200,
    "ubicacion": {
        "lat": 25.6866,
        "lon": -100.3161
    },
    "foto_url": "https://mi-storage/parcela.jpg",
    "sensor_id": "ESP32_001",
    "creado_en": firestore.SERVER_TIMESTAMP,
    "ultima_actualizacion": firestore.SERVER_TIMESTAMP,
    "activo": True
}

parcela_ref.set(parcela_data)

print("Parcela creada")

# =========================
# SENSOR DATA
# =========================

sensor_data = {
    "fecha": datetime.utcnow().isoformat(),
    "humedad_mm": 52.3,
    "flujo_caudal": 11.2
}

parcela_ref.collection("sensores").add(sensor_data)

print("Sensor data creada")

# =========================
# CLIMA
# =========================

clima_data = {
    "fecha": "2026-05-23",
    "precip": 0.0,
    "temp": 27.5,
    "rs": 0.09,
    "ws": 25.8
}

parcela_ref.collection("clima").add(clima_data)

print("Clima creado")

# =========================
# PREDICCION ML
# =========================

prediccion_data = {
    "humedad_actual": 52.3,

    "predicciones": {
        "3d": 51.62,
        "7d": 53.77,
        "14d": 54.88,
        "30d": 54.77
    },

    "estados": {
        "3d": "estres_hidrico",
        "7d": "estres_hidrico",
        "14d": "estres_hidrico",
        "30d": "estres_hidrico"
    },

    "historico": [
        52.43,
        53.84,
        53.24
    ],

    "prediccion_curve": [
        51.62,
        52.7,
        53.77
    ],

    "riesgo_sequia": [
        48,
        47,
        46
    ],

    "riego": {
        "activar": True,
        "prioridad": "alta",
        "recomendacion": "Aplicar riego",
        "duracion_min": 45,
        "litros_estimados": 380
    },

    "clima": {
        "temperatura": 27.5,
        "viento": 25.8,
        "radiacion": 0.09,
        "precipitacion": 0
    },

    "created_at": firestore.SERVER_TIMESTAMP
}

parcela_ref.collection("predicciones").add(prediccion_data)

print("Prediccion creada")

# =========================
# RIEGO
# =========================

riego_data = {
    "fecha_inicio": firestore.SERVER_TIMESTAMP,
    "duracion_min": 45,
    "litros": 380,
    "automatico": True,
    "estado": "completado"
}

parcela_ref.collection("riegos").add(riego_data)

print("Riego creado")
