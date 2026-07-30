from pydantic import BaseModel

# =========================================================
# REQUEST
# =========================================================

class PredictionRequest(BaseModel):
    humedad_actual_mm: float
    lat: float
    lon: float
    parcela_id: str = "default_parcel"


# =========================================================
# RESPONSE
# =========================================================

class PredictionResponse(BaseModel):

    humedad_actual: float

    predicciones: dict

    estados: dict

    historico: list[float]

    prediccion_curve: list[float]

    riesgo_sequia: list[int]

    riego: dict

    clima: dict

from pydantic import BaseModel


# =========================================================
# REQUEST
# =========================================================

from pydantic import BaseModel


class IoTPredictionRequest(BaseModel):
    sensor_id: str
    parcela_id: str

    humedad_mm: float
    caudal_l_min: float

    bomba_activa: bool
    valvula_activa: bool

    timestamp: int

    # NUEVO
    lat: float
    lon: float

# =========================================================
# RESPONSE
# =========================================================

class IoTPredictionResponse(BaseModel):

    regar: bool
    duracion_segundos: int
    current_humidity: float
    predictions: dict
    states: dict
    irrigation: dict
    clima: dict
    riesgo_sequia: list[int]
    historico: list[float]
    prediccion_curve: list[float]