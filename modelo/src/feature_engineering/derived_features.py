"""
feature_engineering/derived_features.py
Variables físicas derivadas: evapotranspiración, índice de sequía,
velocidad de pérdida de humedad, balance hídrico.
Combina conocimiento del dominio agrícola con ML.
"""
from __future__ import annotations

from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from loguru import logger

from src.utils.helpers import load_config


# ─────────────────────────────────────────────────────────────
# EVAPOTRANSPIRACIÓN
# ─────────────────────────────────────────────────────────────

def compute_hargreaves_ET0(
    df: pd.DataFrame,
    temp_col: str = "TEMP",
    rs_col: str = "RS",
    latitude_rad: float = 0.7,  # ~40° N por defecto
) -> pd.Series:
    """
    Calcula la evapotranspiración de referencia usando el método Hargreaves-Samani.
    Apropiado cuando solo hay datos de temperatura y radiación.

    ET0 = 0.0023 * (Tmean + 17.8) * (Tmax - Tmin)^0.5 * Ra

    Simplificado usando varianza mensual de temperatura como proxy de Tmax-Tmin.

    Args:
        df: DataFrame con columnas de temperatura y radiación.
        temp_col: Nombre de columna de temperatura.
        rs_col: Nombre de columna de radiación solar.
        latitude_rad: Latitud en radianes.

    Returns:
        Serie de ET0 en mm/día.
    """
    if temp_col not in df.columns:
        logger.warning(f"Columna de temperatura '{temp_col}' no encontrada.")
        return pd.Series(0.0, index=df.index)

    temp = df[temp_col].copy()
    rs = df[rs_col].copy() if rs_col in df.columns else pd.Series(15.0, index=df.index)

    # Temperatura media
    tmean = temp

    # Proxy de rango temperatura usando rolling std (no requiere Tmax/Tmin)
    t_range_proxy = temp.rolling(window=7, min_periods=1).std().fillna(5.0)
    t_range_proxy = t_range_proxy.clip(lower=1.0, upper=20.0)

    # Hargreaves simplificado
    # Radiación solar: convertir MJ/m²/día a equivalente de agua (1 MJ/m² ≈ 0.408 mm)
    ra_equiv = rs * 0.408

    # ET0 Hargreaves-Samani
    et0 = 0.0023 * (tmean + 17.8) * (t_range_proxy ** 0.5) * ra_equiv

    # Clip físico: ET0 no puede ser negativa ni excesiva
    et0 = et0.clip(lower=0.0, upper=15.0)

    logger.debug(
        f"ET0 calculada — media: {et0.mean():.2f} mm/día, "
        f"max: {et0.max():.2f} mm/día"
    )
    return et0


def compute_penman_monteith_simple(
    df: pd.DataFrame,
    temp_col: str = "TEMP",
    rs_col: str = "RS",
    ws_col: str = "WS",
) -> pd.Series:
    """
    Aproximación simplificada de Penman-Monteith usando los datos disponibles.
    Más precisa que Hargreaves cuando se tiene velocidad del viento.

    Args:
        df: DataFrame.

    Returns:
        Serie de ET0 estimada en mm/período.
    """
    temp = df[temp_col] if temp_col in df.columns else pd.Series(15.0, index=df.index)
    rs = df[rs_col] if rs_col in df.columns else pd.Series(15.0, index=df.index)
    ws = df[ws_col] if ws_col in df.columns else pd.Series(2.0, index=df.index)

    # Presión de vapor saturado (kPa)
    es = 0.6108 * np.exp(17.27 * temp / (temp + 237.3))

    # Pendiente de la curva de presión de vapor
    delta = 4098 * es / (temp + 237.3) ** 2

    # Constante psicrométrica aproximada (depende de altitud, usamos nivel del mar)
    gamma = 0.066  # kPa/°C

    # Radiación neta aproximada (simplificada)
    rn = rs * 0.77  # descontando albedo ~23%

    # Penman-Monteith simplificado
    et0 = (
        (0.408 * delta * rn + gamma * (900 / (temp + 273)) * ws * es * 0.7)
        / (delta + gamma * (1 + 0.34 * ws))
    )

    et0 = et0.clip(lower=0.0, upper=15.0)
    return et0


# ─────────────────────────────────────────────────────────────
# ÍNDICE DE SEQUÍA
# ─────────────────────────────────────────────────────────────

def compute_drought_index(
    df: pd.DataFrame,
    humidity_col: str = "Humedad_mm",
    precip_col: str = "PRECIP",
    et_col: str = "ET0",
    field_capacity: float = 100.0,
    wilting_point: float = 40.0,
    window: int = 30,
) -> pd.Series:
    """
    Calcula un índice de sequía multivariable.
    Combina déficit de humedad, precipitación acumulada y ET.

    Rango: 0 = sin sequía, 1 = sequía extrema.

    Args:
        df: DataFrame.
        humidity_col: Columna de humedad.
        precip_col: Columna de precipitación.
        et_col: Columna de ET0 (si existe).
        field_capacity: Capacidad de campo (mm).
        wilting_point: Punto de marchitez (mm).
        window: Ventana de integración en períodos.

    Returns:
        Serie de índice de sequía [0, 1].
    """
    drought_idx = pd.Series(0.0, index=df.index)

    if humidity_col in df.columns:
        # Déficit relativo de humedad
        humid_range = field_capacity - wilting_point
        humidity_deficit = (
            field_capacity - df[humidity_col].clip(lower=wilting_point, upper=field_capacity)
        ) / humid_range
        drought_idx += humidity_deficit * 0.5

    if precip_col in df.columns:
        # Precipitación acumulada normalizada (inversa para sequía)
        precip_accum = df[precip_col].rolling(window=window, min_periods=1).sum()
        # Normalizar con percentil 95 como referencia
        precip_p95 = precip_accum.quantile(0.95)
        if precip_p95 > 0:
            precip_component = 1.0 - (precip_accum / precip_p95).clip(0, 1)
            drought_idx += precip_component * 0.3

    if et_col in df.columns:
        # Demanda evapotranspirativa normalizada
        et_max = df[et_col].quantile(0.95) or 1.0
        et_component = (df[et_col] / et_max).clip(0, 1)
        drought_idx += et_component * 0.2

    # Normalizar al rango [0, 1]
    drought_idx = drought_idx.clip(0, 1)

    logger.debug(
        f"Drought index — media: {drought_idx.mean():.3f}, "
        f"max: {drought_idx.max():.3f}, "
        f"días críticos (>0.7): {(drought_idx > 0.7).sum()}"
    )
    return drought_idx


# ─────────────────────────────────────────────────────────────
# VELOCIDAD DE PÉRDIDA DE HUMEDAD
# ─────────────────────────────────────────────────────────────

def compute_moisture_loss_rate(
    df: pd.DataFrame,
    humidity_col: str = "Humedad_mm",
    window: int = 3,
) -> pd.Series:
    """
    Calcula la tasa de cambio de humedad (velocidad de pérdida o ganancia).
    Usa diferencias hacia atrás para evitar look-ahead.

    Positivo = ganando humedad (lluvia reciente)
    Negativo = perdiendo humedad (período seco)

    Args:
        df: DataFrame.
        humidity_col: Columna de humedad.
        window: Ventana suavizadora.

    Returns:
        Serie de tasa de cambio de humedad (mm/período).
    """
    if humidity_col not in df.columns:
        return pd.Series(0.0, index=df.index)

    # Diferencia con período anterior (shift 1 para evitar look-ahead)
    diff = df[humidity_col].shift(1).diff(periods=1)

    # Suavizar para reducir ruido
    if window > 1:
        diff = diff.rolling(window=window, min_periods=1).mean()

    return diff


# ─────────────────────────────────────────────────────────────
# BALANCE HÍDRICO SIMPLIFICADO
# ─────────────────────────────────────────────────────────────

def compute_water_balance(
    df: pd.DataFrame,
    precip_col: str = "PRECIP",
    et0_col: str = "ET0",
    windows: List[int] = [7, 14, 30],
) -> pd.DataFrame:
    """
    Calcula el balance hídrico aproximado (Precipitación - ET0).
    Positivo = superávit hídrico.
    Negativo = déficit hídrico.

    Args:
        df: DataFrame.
        precip_col: Columna de precipitación.
        et0_col: Columna de ET0.
        windows: Ventanas de integración.

    Returns:
        DataFrame con columnas de balance hídrico.
    """
    df = df.copy()

    if precip_col not in df.columns or et0_col not in df.columns:
        return df

    # Balance puntual
    df["water_balance"] = df[precip_col].shift(1) - df[et0_col].shift(1)

    # Balances acumulados por ventana
    for w in windows:
        df[f"water_balance_accum_{w}"] = (
            df["water_balance"].rolling(window=w, min_periods=1).sum()
        )
        # Balance positivo (superávit)
        df[f"surplus_{w}"] = df[f"water_balance_accum_{w}"].clip(lower=0)
        # Balance negativo (déficit)
        df[f"deficit_{w}"] = df[f"water_balance_accum_{w}"].clip(upper=0).abs()

    logger.debug(f"Balance hídrico calculado para ventanas: {windows}")
    return df


# ─────────────────────────────────────────────────────────────
# PIPELINE COMPLETO DE FEATURES DERIVADAS
# ─────────────────────────────────────────────────────────────

class DerivedFeatureEngineer:
    """
    Genera features físicas derivadas combinando conocimiento
    del dominio agrícola con procesamiento estadístico.
    """

    def __init__(self, config: Optional[Dict] = None):
        self.config = config or load_config()
        self.data_cfg = self.config["data"]
        self.irr_cfg = self.config["irrigation"]
        self.field_capacity = self.irr_cfg.get("field_capacity_mm", 100.0)
        self.wilting_point = self.irr_cfg.get("wilting_point_mm", 40.0)

    def fit_transform(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Genera todas las features físicas derivadas.

        Args:
            df: DataFrame con índice temporal.

        Returns:
            DataFrame enriquecido con features derivadas.
        """
        logger.info("Calculando features físicas derivadas...")
        df = df.copy()
        n_initial = len(df.columns)

        temp_col = self.data_cfg.get("feature_columns", ["TEMP"])[1] if len(
            self.data_cfg.get("feature_columns", [])) > 1 else "TEMP"
        precip_col = self.data_cfg.get("feature_columns", ["PRECIP"])[0]
        rs_col = self.data_cfg.get("feature_columns", ["RS"])[2] if len(
            self.data_cfg.get("feature_columns", [])) > 2 else "RS"
        ws_col = self.data_cfg.get("feature_columns", ["WS"])[3] if len(
            self.data_cfg.get("feature_columns", [])) > 3 else "WS"
        humidity_col = self.data_cfg.get("target_column", "Humedad_mm")

        # Columnas reales disponibles
        temp_col = "TEMP" if "TEMP" in df.columns else None
        precip_col = "PRECIP" if "PRECIP" in df.columns else None
        rs_col = "RS" if "RS" in df.columns else None
        ws_col = "WS" if "WS" in df.columns else None
        humidity_col_avail = humidity_col if humidity_col in df.columns else None

        # 1. Evapotranspiración
        if temp_col and rs_col:
            df["ET0_hargreaves"] = compute_hargreaves_ET0(df, temp_col, rs_col)
            if ws_col:
                df["ET0_penman"] = compute_penman_monteith_simple(df, temp_col, rs_col, ws_col)
                # Promedio de ambos estimadores
                df["ET0"] = (df["ET0_hargreaves"] + df["ET0_penman"]) / 2
            else:
                df["ET0"] = df["ET0_hargreaves"]
        elif temp_col:
            # Estimación muy simple basada solo en temperatura
            df["ET0"] = (df[temp_col] * 0.4).clip(lower=0, upper=12)

        # 2. Índice de sequía
        et_col = "ET0" if "ET0" in df.columns else None
        humidity_col_for_drought = humidity_col_avail
        df["drought_index"] = compute_drought_index(
            df,
            humidity_col=humidity_col_for_drought or "",
            precip_col=precip_col or "",
            et_col=et_col or "",
            field_capacity=self.field_capacity,
            wilting_point=self.wilting_point,
        )

        # 3. Tasa de pérdida de humedad
        if humidity_col_avail:
            df["moisture_loss_rate"] = compute_moisture_loss_rate(df, humidity_col_avail)
            # También calcular tasa de cambio en diferentes ventanas
            for w in [3, 7]:
                df[f"moisture_change_{w}"] = (
                    df[humidity_col_avail].shift(1).diff(periods=w)
                )

        # 4. Balance hídrico
        if precip_col and et_col:
            df = compute_water_balance(df, precip_col, et_col)

        # 5. Features de estrés hídrico
        if humidity_col_avail:
            humidity = df[humidity_col_avail]
            # Fracción de agua disponible (FAW)
            df["FAW"] = (
                (humidity - self.wilting_point) /
                (self.field_capacity - self.wilting_point)
            ).clip(0, 1)

            # Estrés hídrico (1 = sin estrés, 0 = estrés máximo)
            df["water_stress"] = df["FAW"].apply(
                lambda faw: 1.0 if faw >= 0.5 else faw / 0.5
            )

            # Flag de sequía crítica
            df["is_drought"] = (humidity <= 55.0).astype(int)

        # 6. Interacciones entre variables
        if temp_col and precip_col:
            df["temp_x_precip"] = df[temp_col].shift(1) * df[precip_col].shift(1)
        if rs_col and ws_col:
            df["rs_x_ws"] = df[rs_col].shift(1) * df[ws_col].shift(1)

        n_new = len(df.columns) - n_initial
        logger.info(f"Features derivadas calculadas: +{n_new} columnas")
        return df

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        """Alias de fit_transform (no aprende parámetros)."""
        return self.fit_transform(df)


if __name__ == "__main__":
    from src.utils.logger import setup_logger
    from src.preprocessing.data_loader import generate_synthetic_dataset

    setup_logger()

    df_raw = generate_synthetic_dataset(n_years=40, seed=42)
    df = df_raw.set_index("FECHA")
    df.index = pd.DatetimeIndex(df.index)

    derived = DerivedFeatureEngineer()
    df_enriched = derived.fit_transform(df)

    print("Columnas derivadas generadas:")
    original = set(df.columns)
    new_cols = [c for c in df_enriched.columns if c not in original]
    for col in new_cols:
        print(f"  {col}: mean={df_enriched[col].mean():.3f}")
