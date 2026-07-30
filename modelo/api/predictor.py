from __future__ import annotations

import joblib
import pandas as pd

from datetime import datetime

from api.firebase_config import db

from api.services.weather_services import obtener_clima

from src.core.paths import DATASET_PATH, resolve_model_path

from src.feature_engineering.derived_features import (
    DerivedFeatureEngineer
)

from src.feature_engineering.temporal_features import (
    TemporalFeatureEngineer
)

# ============================================================
# MODELOS
# ============================================================

MODELS = {
    "3d": resolve_model_path("random_forest_h3_20260517_171821.pkl"),
    "7d": resolve_model_path("random_forest_h7_20260517_171821.pkl"),
    "14d": resolve_model_path("random_forest_h14_20260517_171821.pkl"),
    "30d": resolve_model_path("random_forest_h30_20260517_171821.pkl"),
}

CLEANER_PATH = resolve_model_path("cleaner_20260517_171821.pkl")

# ============================================================
# LOAD MODELS
# ============================================================

if not DATASET_PATH.exists():
    raise FileNotFoundError(f"No se encontro dataset.csv en: {DATASET_PATH}")

if not CLEANER_PATH.exists():
    raise FileNotFoundError(f"No se encontro el cleaner en: {CLEANER_PATH}")

for model_path in MODELS.values():
    if not model_path.exists():
        raise FileNotFoundError(f"No se encontro el modelo en: {model_path}")

cleaner = joblib.load(CLEANER_PATH)

models = {
    k: joblib.load(v)
    for k, v in MODELS.items()
}

# ============================================================
# HELPERS
# ============================================================

def estado_hidrico(valor):

    if valor < 55:
        return "estrés_hídrico"

    elif valor < 75:
        return "moderado"

    return "adecuado"


def recomendacion_riego(predicciones, square_meters, humedad_actual):

    min_pred = min(predicciones.values())

    # REGLA DE ORO: Si la humedad actual es > 70%, NO REGAR (o volumen insignificante)
    if humedad_actual >= 70.0:
        return {
            "activar": False,
            "prioridad": "baja",
            "recomendacion": "Humedad óptima (>70%). No se requiere riego.",
            "duracion_min": 0,
            "litros_estimados": 0,
        }

    # Objetivo de humedad: 75% (Estado Adecuado)
    target_humidity = 75.0
    deficit_pct = max(0, target_humidity - humedad_actual)

    # 1% de déficit en 1m2 -> Aprox 0.5 Litros (asumiendo profundidad de raíz estándar)
    # Ajustable según tipo de cultivo, pero para este sistema usaremos:
    # Litros = deficit_pct * m2 * factor (usaremos 0.4 como factor de seguridad)
    litros_necesarios = round(deficit_pct * square_meters * 0.4, 2)

    # Estimación de tiempo: asumiendo un caudal promedio de 2 L/min
    duracion_estimada = int(litros_necesarios / 2.0) if litros_necesarios > 0 else 0

    if humedad_actual < 25.0 or min_pred < 40:
        return {
            "activar": True,
            "prioridad": "alta",
            "recomendacion": f"Riego URGENTE: Suelo muy seco. Aplicar {litros_necesarios}L.",
            "duracion_min": max(15, duracion_estimada),
            "litros_estimados": litros_necesarios,
        }

    elif humedad_actual < 40.0:
        return {
            "activar": True,
            "prioridad": "media",
            "recomendacion": f"Riego normal sugerido: {litros_necesarios}L.",
            "duracion_min": max(10, duracion_estimada),
            "litros_estimados": litros_necesarios,
        }

    elif humedad_actual < 70.0:
        return {
            "activar": True,
            "prioridad": "media",
            "recomendacion": "Mantenimiento: Riego moderado sugerido.",
            "duracion_min": max(5, duracion_estimada // 2),
            "litros_estimados": litros_necesarios // 2,
        }

    return {
        "activar": False,
        "prioridad": "baja",
        "recomendacion": "Suelo en condiciones estables.",
        "duracion_min": 0,
        "litros_estimados": 0,
    }

# ============================================================
# MAIN
# ============================================================

def generar_prediccion(
    humedad_actual_mm: float,
    caudal_l_min: float,
    sensor_id: str,
    parcela_id: str,
    lat: float,
    lon: float,
    square_meters: float = 100.0,
):

    # ========================================================
    # OPEN METEO
    # ========================================================

    clima = obtener_clima(lat, lon)

    # ========================================================
    # INPUT ACTUAL
    # ========================================================

    datos_hoy = {

        "FECHA": pd.Timestamp.now(),

        "PRECIP": clima.get("precip", 0),

        "TEMP": clima.get("temp", 0),

        "RS": clima.get("rs", 0) * 0.0864,

        "WS": clima.get("ws", 0),
    }

    # ========================================================
    # GUARDAR LECTURA ESP32
    # ========================================================

    db.collection("lecturas_esp32").add({

        "sensor_id": sensor_id,

        "humedad_mm": humedad_actual_mm,

        "caudal_l_min": caudal_l_min,

        "lat": lat,

        "lon": lon,

        "temperatura": clima.get("temp", 0),

        "precipitacion": clima.get("precip", 0),

        "radiacion": clima.get("rs", 0),

        "viento": clima.get("ws", 0),

        "timestamp": datetime.utcnow().isoformat()
    })

    # ========================================================
    # HISTÓRICO DINÁMICO DESDE FIRESTORE
    # ========================================================
    try:
        # Intentamos obtener las últimas 10 lecturas reales de esta PARCELA
        docs = db.collection("parcels").document(parcela_id).collection("sensors")\
            .order_by("timestamp", direction="DESCENDING").limit(10).get()

        real_readings = []
        for doc in docs:
            d = doc.to_dict()
            real_readings.append({
                "FECHA": pd.to_datetime(d["timestamp"], utc=True),
                "Humedad_mm": d["humedad_mm"],
                "PRECIP": d.get("precipitacion", 0),
                "TEMP": d.get("temperatura", 0),
                "RS": d.get("radiacion", 0),
                "WS": d.get("viento", 0)
            })

        if len(real_readings) >= 3:
            df_real = pd.DataFrame(real_readings).sort_values("FECHA")
            # Combinamos con el CSV para tener contexto histórico largo pero priorizando lo nuevo
            df_hist_base = pd.read_csv(DATASET_PATH)
            df_hist_base["FECHA"] = pd.to_datetime(df_hist_base["FECHA"], utc=True)

            # Unimos y eliminamos duplicados por fecha si los hay
            df_hist = pd.concat([df_hist_base, df_real], ignore_index=True)
            df_hist = df_hist.drop_duplicates(subset=["FECHA"], keep="last")
        else:
            # Fallback al CSV si no hay suficientes datos reales
            df_hist = pd.read_csv(DATASET_PATH)
            df_hist["FECHA"] = pd.to_datetime(df_hist["FECHA"], utc=True)

    except Exception as e:
        print(f"Error cargando histórico real: {e}. Usando fallback CSV.")
        df_hist = pd.read_csv(DATASET_PATH)
        df_hist["FECHA"] = pd.to_datetime(df_hist["FECHA"], utc=True)

    columnas_necesarias = [
        "FECHA",
        "PRECIP",
        "TEMP",
        "RS",
        "WS",
        "Humedad_mm",
    ]

    df_hist = df_hist[columnas_necesarias].copy()

    # ========================================================
    # HISTÓRICO PARA FLUTTER
    # ========================================================

    historico = (
        df_hist["Humedad_mm"]
        .tail(7)
        .round(2)
        .tolist()
    )

    # ========================================================
    # AGREGAR FILA ACTUAL
    # ========================================================

    df_input = pd.concat([
        df_hist,
        pd.DataFrame([datos_hoy])
    ], ignore_index=True)

    # ========================================================
    # CLEANER
    # ========================================================

    df_input = cleaner.transform(df_input)

    # ========================================================
    # FEATURES DERIVADAS
    # ========================================================

    df_input = DerivedFeatureEngineer().transform(df_input)

    # ========================================================
    # FEATURES TEMPORALES
    # ========================================================

    df_input["FECHA"] = pd.to_datetime(
        df_input["FECHA"],
        utc=True
    )

    df_input = df_input.set_index("FECHA")

    fe = TemporalFeatureEngineer()

    df_input = fe.transform(df_input)

    # ========================================================
    # ÚLTIMA FILA
    # ========================================================

    ultima = df_input.iloc[-1:].copy()

    drop_cols = [
        c for c in ultima.columns
        if c.startswith("target_")
    ]

    X = ultima.drop(
        columns=drop_cols,
        errors="ignore"
    )

    # ========================================================
    # PREDICCIONES
    # ========================================================

    preds = {

        horizonte: round(
            float(model.predict(X)[0]),
            2
        )

        for horizonte, model in models.items()
    }

    pred_3d = preds["3d"]
    pred_7d = preds["7d"]
    pred_14d = preds["14d"]
    pred_30d = preds["30d"]

    # ========================================================
    # ESTADOS
    # ========================================================

    estados = {

        horizonte: estado_hidrico(valor)

        for horizonte, valor in preds.items()
    }

    estado_3d = estados["3d"]
    estado_7d = estados["7d"]
    estado_14d = estados["14d"]
    estado_30d = estados["30d"]

    # ========================================================
    # RECOMENDACIÓN DE RIEGO (Dinámica por m2)
    # ========================================================

    riego = recomendacion_riego(preds, square_meters, humedad_actual_mm)

    # ========================================================
    # CURVA FUTURA IA
    # ========================================================

    prediccion_curve = [

        round(pred_3d, 2),

        round(
            (pred_3d + pred_7d) / 2,
            2
        ),

        round(pred_7d, 2),

        round(pred_14d, 2),

        round(pred_30d, 2),
    ]

    # ========================================================
    # RIESGO DE SEQUÍA
    # ========================================================

    riesgo_sequia = [

        max(
            0,
            min(100, int(100 - x))
        )

        for x in prediccion_curve
    ]

    # ========================================================
    # RESULTADO FINAL
    # ========================================================

    resultado = {

        "sensor_id": sensor_id,

        "humedad_actual": humedad_actual_mm,

        "predicciones": {
            "3d": pred_3d,
            "7d": pred_7d,
            "14d": pred_14d,
            "30d": pred_30d,
        },

        "estados": {
            "3d": estado_3d,
            "7d": estado_7d,
            "14d": estado_14d,
            "30d": estado_30d,
        },

        "historico": historico,

        "prediccion_curve": prediccion_curve,

        "riesgo_sequia": riesgo_sequia,

        "riego": riego,

        "clima": clima # Incluimos TODO el dict (temp, humidity, ws, rs, condition, forecast)
    }

    # ========================================================
    # GUARDAR PREDICCIÓN FIRESTORE
    # ========================================================

    db.collection("predicciones").add({

        "modelo_version": "v1",

        "sensor_id": sensor_id,

        "timestamp": datetime.utcnow().isoformat(),

        "humedad_actual": humedad_actual_mm,

        "predicciones": resultado["predicciones"],

        "estados": resultado["estados"],

        "riego": resultado["riego"],

        "clima": resultado["clima"],

        "riesgo_sequia": resultado["riesgo_sequia"],

        "historico": resultado["historico"],

        "prediccion_curve": resultado["prediccion_curve"]
    })

    return resultado
