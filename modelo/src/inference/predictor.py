"""
inference/predictor.py
Motor de inferencia en tiempo real.
Resuelve el puente temporal entre datos históricos y nuevos datos:
reconstituye lags, rolling windows y acumulados correctamente
sin look-ahead y con continuidad temporal.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd
from loguru import logger

from src.utils.helpers import load_config, load_model, load_json
from src.preprocessing.cleaner import DataCleaner
from src.feature_engineering.temporal_features import TemporalFeatureEngineer
from src.feature_engineering.derived_features import DerivedFeatureEngineer
from src.irrigation.irrigation_advisor import IrrigationAdvisor, IrrigationAdvice


# ─────────────────────────────────────────────────────────────
# PREDICTOR PRINCIPAL
# ─────────────────────────────────────────────────────────────

class SoilMoisturePredictor:
    """
    Predictor en tiempo real de humedad del suelo.

    Gestiona el puente temporal entre datos históricos entrenados
    y nuevas observaciones del sensor ESP32, garantizando que:
    - Los lags usen valores históricos correctos
    - Las rolling windows tengan el contexto histórico
    - Los acumulados sean continuos

    Uso típico:
        predictor = SoilMoisturePredictor.load("models/")
        result = predictor.predict_realtime({
            "FECHA": "2024-06-15",
            "PRECIP": 2.3,
            "TEMP": 22.1,
            "RS": 18.5,
            "WS": 4.2
        })
    """

    def __init__(
        self,
        models: Dict[int, Any],          # {horizonte: modelo}
        cleaner: DataCleaner,
        feature_engineer: TemporalFeatureEngineer,
        derived_engineer: DerivedFeatureEngineer,
        advisor: IrrigationAdvisor,
        feature_names: List[str],
        historical_tail: pd.DataFrame,   # últimas N observaciones históricas
        config: Optional[Dict] = None,
    ):
        self.models           = models
        self.cleaner          = cleaner
        self.feat_eng         = feature_engineer
        self.derived_eng      = derived_engineer
        self.advisor          = advisor
        self.feature_names    = feature_names
        self.historical_tail  = historical_tail.copy()
        self.config           = config or load_config()
        self.horizons         = self.config["forecasting"]["horizons"]
        self.target_col       = self.config["data"]["target_column"]
        self.feature_cols     = self.config["data"]["feature_columns"]
        # Ventana histórica necesaria para calcular lags y rolling
        max_lag    = max(self.config["features"].get("lags", [30]))
        max_window = max(self.config["features"].get("rolling_windows", [30]))
        self.context_window = max(max_lag, max_window) + 5

        logger.info(
            f"Predictor cargado — horizontes: {self.horizons}d, "
            f"ventana de contexto: {self.context_window} períodos"
        )

    # ─────────────────────────────────────────────────────
    # CARGA DESDE DISCO
    # ─────────────────────────────────────────────────────

    @classmethod
    def load(
        cls,
        models_dir: str = "models",
        historical_data_path: Optional[str] = None,
        config_path: str = "config/config.yaml",
    ) -> "SoilMoisturePredictor":
        """
        Carga el predictor desde modelos entrenados en disco.

        Args:
            models_dir: Directorio con los .pkl de modelos.
            historical_data_path: CSV con datos históricos para contexto temporal.
            config_path: Ruta a la configuración.

        Returns:
            SoilMoisturePredictor listo para inferencia.
        """
        config = load_config(config_path)
        models_path = Path(models_dir)

        if not models_path.exists():
            raise FileNotFoundError(f"Directorio de modelos no encontrado: {models_dir}")

        # ── Cargar modelos por horizonte ──
        models_dict = {}
        horizons = config["forecasting"]["horizons"]

        for horizon in horizons:
            # Buscar el modelo más reciente para este horizonte
            pattern = f"*_h{horizon}_*.pkl"
            # Primero intentar el mejor modelo guardado
            candidates = sorted(models_path.glob(pattern), reverse=True)

            if not candidates:
                # Intentar con cualquier modelo
                candidates = sorted(models_path.glob(f"*h{horizon}*.pkl"), reverse=True)

            if candidates:
                model_path = candidates[0]
                try:
                    models_dict[horizon] = load_model(str(model_path))
                    logger.info(f"Modelo h={horizon}d cargado: {model_path.name}")
                except Exception as e:
                    logger.error(f"Error cargando modelo h={horizon}d: {e}")
            else:
                logger.warning(f"No se encontró modelo para horizonte h={horizon}d")

        if not models_dict:
            raise RuntimeError(
                f"No se encontraron modelos en {models_dir}. "
                "Ejecuta train.py primero."
            )

        # ── Cargar cleaner ──
        cleaner_path = list(models_path.glob("cleaner_*.pkl"))
        if cleaner_path:
            cleaner = load_model(str(sorted(cleaner_path, reverse=True)[0]))
            logger.info("DataCleaner cargado.")
        else:
            logger.warning("DataCleaner no encontrado — usando uno nuevo.")
            cleaner = DataCleaner(config)

        # ── Cargar feature names ──
        feat_names_path = sorted(models_path.glob("feature_names_*.json"), reverse=True)
        if feat_names_path:
            feat_data = load_json(str(feat_names_path[0]))
            feature_names = feat_data.get("feature_names", [])
        else:
            feature_names = []
            logger.warning("feature_names.json no encontrado.")

        # ── Cargar datos históricos para contexto temporal ──
        max_ctx = max(config["features"].get("lags", [30])) + max(
            config["features"].get("rolling_windows", [30])
        ) + 10

        if historical_data_path and Path(historical_data_path).exists():
            from src.preprocessing.data_loader import DataLoader
            loader = DataLoader(config)
            df_hist = loader.load(historical_data_path)
            historical_tail = df_hist.tail(max_ctx)
            logger.info(f"Contexto histórico: {len(historical_tail)} observaciones")
        else:
            # Crear contexto vacío (predictor funcionará con menos precisión)
            logger.warning(
                "Sin datos históricos — los lags y rolling iniciales "
                "tendrán menor precisión."
            )
            historical_tail = pd.DataFrame()

        # ── Instanciar componentes ──
        feat_eng     = TemporalFeatureEngineer(config)
        derived_eng  = DerivedFeatureEngineer(config)
        advisor      = IrrigationAdvisor(config)

        return cls(
            models          = models_dict,
            cleaner         = cleaner,
            feature_engineer = feat_eng,
            derived_engineer = derived_eng,
            advisor          = advisor,
            feature_names    = feature_names,
            historical_tail  = historical_tail,
            config           = config,
        )

    # ─────────────────────────────────────────────────────
    # PREDICCIÓN EN TIEMPO REAL
    # ─────────────────────────────────────────────────────

    def predict_realtime(
        self,
        new_data: Union[Dict, pd.DataFrame],
        return_full: bool = False,
    ) -> Dict:
        """
        Genera predicción completa para datos nuevos del sensor.

        Resuelve el puente temporal:
        1. Concatena datos históricos + nuevos datos
        2. Recalcula features (lags, rolling, acumulados) sobre el conjunto completo
        3. Extrae solo la fila correspondiente a la nueva observación
        4. Predice con cada modelo de horizonte

        Args:
            new_data: Dict con keys {FECHA, PRECIP, TEMP, RS, WS}
                      o DataFrame con una o más filas.
            return_full: Si True, incluye features intermedias en el resultado.

        Returns:
            Diccionario JSON-serializable con predicciones y recomendaciones.
        """
        logger.info("=" * 50)
        logger.info("PREDICCIÓN EN TIEMPO REAL")

        # ── 1. Convertir input a DataFrame ──
        df_new = self._parse_input(new_data)
        logger.info(
            f"Nuevas observaciones: {len(df_new)} fila(s) | "
            f"Fechas: {df_new.index.min().date()} → {df_new.index.max().date()}"
        )

        # ── 2. Puente temporal: concatenar histórico + nuevos datos ──
        df_context = self._build_temporal_context(df_new)
        logger.debug(f"Contexto temporal total: {len(df_context)} observaciones")

        # ── 3. Pipeline de preprocesamiento sobre el contexto completo ──
        try:
            df_clean = self.cleaner.transform(df_context)
        except Exception as e:
            logger.warning(f"Error en limpieza: {e}. Usando datos sin transformar.")
            df_clean = df_context.copy()

        # ── 4. Features derivadas físicas ──
        df_derived = self.derived_eng.transform(df_clean)

        # ── 5. Features temporales (lags/rolling sobre contexto histórico) ──
        df_features = self.feat_eng.transform(df_derived, create_targets=False)

        # ── 6. Extraer solo las filas de los nuevos datos ──
        new_dates = df_new.index
        df_pred_rows = df_features.loc[df_features.index.isin(new_dates)]

        if df_pred_rows.empty:
            logger.error("No se pudieron encontrar las fechas nuevas tras el procesamiento.")
            df_pred_rows = df_features.iloc[-len(df_new):]

        # ── 7. Seleccionar y alinear features ──
        X_new = self._align_features(df_pred_rows)

        # ── 8. Predicción por horizonte ──
        forecasts = {}
        for horizon, model in self.models.items():
            try:
                pred = model.predict(X_new)
                pred_clipped = float(np.clip(np.nanmean(pred), 20.0, 120.0))
                forecasts[horizon] = pred_clipped
                logger.debug(f"h={horizon}d: {pred_clipped:.2f}mm")
            except Exception as e:
                logger.error(f"Error prediciendo horizonte {horizon}d: {e}")
                # Fallback: estimar por tendencia simple
                forecasts[horizon] = self._fallback_forecast(df_new, horizon)

        # ── 9. Humedad actual (última observación o estimada) ──
        current_humidity = self._get_current_humidity(df_new, df_features)

        # ── 10. Recomendación de riego ──
        advice = self.advisor.advise(current_humidity, forecasts)

        # ── 11. Construir respuesta JSON ──
        result = self._build_response(
            advice, forecasts, current_humidity,
            df_pred_rows if return_full else None,
        )

        logger.info(f"✅ Predicción completada | {advice.irrigation_recommendation.upper()} | "
                    f"Sequía: {advice.drought_risk_pct:.1f}%")
        return result

    # ─────────────────────────────────────────────────────
    # MÉTODOS AUXILIARES
    # ─────────────────────────────────────────────────────

    def _parse_input(self, new_data: Union[Dict, pd.DataFrame]) -> pd.DataFrame:
        """Parsea el input a DataFrame con DatetimeIndex."""
        date_col = self.config["data"]["date_column"]

        if isinstance(new_data, dict):
            df = pd.DataFrame([new_data])
        elif isinstance(new_data, pd.DataFrame):
            df = new_data.copy()
        else:
            raise TypeError(f"new_data debe ser Dict o DataFrame, no {type(new_data)}")

        # Configurar índice de fecha
        if date_col in df.columns:
            df[date_col] = pd.to_datetime(df[date_col])
            df = df.set_index(date_col)
        elif not isinstance(df.index, pd.DatetimeIndex):
            df.index = pd.to_datetime(df.index)

        df = df.sort_index()

        # Rellenar columnas faltantes con NaN
        for col in self.feature_cols:
            if col not in df.columns:
                logger.warning(f"Columna faltante en input: {col} → usando NaN")
                df[col] = np.nan

        # Columna de target (desconocida en tiempo real → NaN)
        if self.target_col not in df.columns:
            df[self.target_col] = np.nan

        return df

    def _build_temporal_context(self, df_new: pd.DataFrame) -> pd.DataFrame:
        """
        Construye el DataFrame de contexto temporal concatenando
        datos históricos con los nuevos datos.
        Garantiza continuidad para lags y rolling windows.
        """
        if self.historical_tail.empty:
            logger.warning("Sin datos históricos — features de lag serán NaN.")
            return df_new.copy()

        # Tomar las últimas N observaciones del histórico como contexto
        tail = self.historical_tail.tail(self.context_window).copy()

        # Asegurar que los nuevos datos no estén ya en el histórico
        new_dates_set = set(df_new.index)
        tail = tail[~tail.index.isin(new_dates_set)]

        # Concatenar y ordenar temporalmente
        df_context = pd.concat([tail, df_new]).sort_index()

        # Eliminar duplicados de fecha (quedarse con el más nuevo)
        df_context = df_context[~df_context.index.duplicated(keep="last")]

        return df_context

    def _align_features(self, df: pd.DataFrame) -> np.ndarray:
        """
        Alinea las columnas del DataFrame con los feature_names del modelo.
        Rellena columnas faltantes con 0 y elimina las sobrantes.
        """
        if not self.feature_names:
            # Si no hay lista de features guardada, usar todas las numéricas
            numeric_cols = df.select_dtypes(include=[np.number]).columns
            exclude = [c for c in numeric_cols if c.startswith("target_h")]
            return df[[c for c in numeric_cols if c not in exclude]].fillna(0).values

        # Construir DataFrame con exactamente las features del modelo
        X = pd.DataFrame(index=df.index)
        n_missing = 0
        for feat in self.feature_names:
            if feat in df.columns:
                X[feat] = df[feat]
            else:
                X[feat] = 0.0
                n_missing += 1

        if n_missing > 0:
            logger.debug(f"Features faltantes rellenas con 0: {n_missing}/{len(self.feature_names)}")

        return X.fillna(0).values

    def _get_current_humidity(
        self,
        df_new: pd.DataFrame,
        df_features: pd.DataFrame,
    ) -> float:
        """Extrae o estima la humedad actual."""
        # Si viene en los nuevos datos
        if self.target_col in df_new.columns and not df_new[self.target_col].isna().all():
            return float(df_new[self.target_col].dropna().iloc[-1])

        # Si está en el histórico
        if not self.historical_tail.empty and self.target_col in self.historical_tail.columns:
            last_val = self.historical_tail[self.target_col].dropna()
            if not last_val.empty:
                return float(last_val.iloc[-1])

        # Fallback: usar la media histórica
        if self.historical_tail.empty:
            return 60.0  # valor por defecto razonable
        if self.target_col in self.historical_tail.columns:
            return float(self.historical_tail[self.target_col].mean())
        return 60.0

    def _fallback_forecast(self, df_new: pd.DataFrame, horizon: int) -> float:
        """Fallback de predicción si el modelo falla: extrapolación lineal simple."""
        if not self.historical_tail.empty and self.target_col in self.historical_tail.columns:
            recent = self.historical_tail[self.target_col].dropna().tail(12)
            if len(recent) >= 2:
                trend = (recent.iloc[-1] - recent.iloc[0]) / len(recent)
                fallback = float(recent.iloc[-1]) + trend * (horizon / 30)
                return float(np.clip(fallback, 20.0, 120.0))
        return 60.0

    def _build_response(
        self,
        advice: IrrigationAdvice,
        forecasts: Dict[int, float],
        current_humidity: float,
        df_features: Optional[pd.DataFrame] = None,
    ) -> Dict:
        """Construye el diccionario de respuesta completo."""
        response = {
            # ── Metadatos ──
            "timestamp":           advice.timestamp,
            "prediction_date":     datetime.now().strftime("%Y-%m-%d"),

            # ── Humedad actual y predicciones ──
            "current_humidity_mm": round(current_humidity, 2),
            "horizons_days": {
                str(h): round(v, 2) for h, v in sorted(forecasts.items())
            },

            # ── Recomendación de riego ──
            "irrigation_recommendation": advice.irrigation_recommendation,
            "irrigation_class":          advice.irrigation_class,
            "open_valve":                advice.irrigation_class >= 2,

            # ── Riesgo de sequía ──
            "drought_risk_pct":   advice.drought_risk_pct,
            "drought_risk_level": advice.drought_risk_level,
            "drought_threshold":  advice.drought_threshold,

            # ── Estado del cultivo ──
            "crop_state":              advice.crop_state,
            "crop_state_description":  advice.crop_state_description,

            # ── Agua y tiempo ──
            "estimated_water_liters":   advice.estimated_water_liters,
            "irrigation_time_minutes":  advice.irrigation_time_minutes,
            "water_deficit_mm":         advice.water_deficit_mm,

            # ── Compatibilidad ESP32 (payload compacto) ──
            "esp32_payload": advice.to_esp32_json(),
        }

        if df_features is not None:
            response["n_features_used"] = len(df_features.columns)

        return response

    def update_historical_context(
        self,
        new_observation: Dict,
        actual_humidity: Optional[float] = None,
    ) -> None:
        """
        Actualiza el contexto histórico con la nueva observación y la humedad real.
        Llamar después de que el sensor confirme la humedad real.

        Args:
            new_observation: Datos del sensor.
            actual_humidity: Humedad real medida (si disponible).
        """
        df_new = self._parse_input(new_observation)

        if actual_humidity is not None:
            df_new[self.target_col] = actual_humidity

        self.historical_tail = (
            pd.concat([self.historical_tail, df_new])
            .sort_index()
            .drop_duplicates(keep="last")
            .tail(self.context_window * 2)
        )
        logger.info(
            f"Contexto histórico actualizado: {len(self.historical_tail)} observaciones"
        )


# ─────────────────────────────────────────────────────────────
# FUNCIÓN DE CONVENIENCIA
# ─────────────────────────────────────────────────────────────

def predict_realtime(
    data: Dict,
    models_dir: str = "models",
    historical_data_path: Optional[str] = None,
    config_path: str = "config/config.yaml",
) -> Dict:
    """
    Función de conveniencia para predicción en tiempo real sin instanciar el predictor.

    Args:
        data: Diccionario con {FECHA, PRECIP, TEMP, RS, WS}.
        models_dir: Directorio con modelos entrenados.
        historical_data_path: CSV histórico para contexto temporal.
        config_path: Ruta al config.yaml.

    Returns:
        Diccionario JSON con predicciones y recomendaciones.

    Ejemplo:
        result = predict_realtime({
            "FECHA": "2024-06-15",
            "PRECIP": 2.3,
            "TEMP": 22.1,
            "RS": 18.5,
            "WS": 4.2,
        })
        print(result["irrigation_recommendation"])  # "normal"
        print(result["esp32_payload"])               # payload compacto
    """
    predictor = SoilMoisturePredictor.load(
        models_dir=models_dir,
        historical_data_path=historical_data_path,
        config_path=config_path,
    )
    return predictor.predict_realtime(data)


if __name__ == "__main__":
    import json
    from src.utils.logger import setup_logger
    setup_logger()

    logger.info("Test del predictor en tiempo real")

    # Simular predicción sin modelos reales (para test de estructura)
    sample_input = {
        "FECHA":  (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d"),
        "PRECIP": 1.2,
        "TEMP":   18.5,
        "RS":     16.2,
        "WS":     5.8,
    }
    logger.info(f"Input de prueba: {sample_input}")

    try:
        result = predict_realtime(
            data=sample_input,
            models_dir="models",
            historical_data_path="data/raw/dataset.csv",
        )
        print(json.dumps(result["esp32_payload"], indent=2, ensure_ascii=False))
    except RuntimeError as e:
        logger.warning(f"No hay modelos entrenados todavía: {e}")
        logger.info("Ejecuta: python train.py --data data/raw/dataset.csv")
