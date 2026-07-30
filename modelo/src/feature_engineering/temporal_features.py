"""
feature_engineering/temporal_features.py
Ingeniería de características temporales para series de tiempo.
Implementa: lags, rolling windows, acumulados, codificación cíclica.
⚠️ CRÍTICO: Toda generación de features respeta el orden temporal.
            No hay look-ahead. Los features se calculan con datos pasados.
"""
from __future__ import annotations

from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from loguru import logger

from src.utils.helpers import load_config


# ─────────────────────────────────────────────────────────────
# FEATURES TEMPORALES CALENDÁRICAS
# ─────────────────────────────────────────────────────────────

def add_calendar_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Agrega features temporales basadas en el calendario.
    Usa codificación cíclica (sin/cos) para capturar periodicidad.

    Args:
        df: DataFrame con índice DatetimeIndex.

    Returns:
        DataFrame con nuevas columnas temporales.
    """
    df = df.copy()
    idx = df.index

    # ── Features básicas ──
    df["day"] = idx.day
    df["month"] = idx.month
    df["week"] = idx.isocalendar().week.astype(int)
    df["day_of_year"] = idx.day_of_year
    df["quarter"] = idx.quarter
    df["year"] = idx.year

    # ── Estación del año (Hemisferio Norte y Sur compatibles) ──
    month = idx.month
    df["season"] = np.where(
        month.isin([12, 1, 2]), 0,   # Invierno
        np.where(
            month.isin([3, 4, 5]), 1,  # Primavera
            np.where(
                month.isin([6, 7, 8]), 2,  # Verano
                3  # Otoño
            )
        )
    )

    # ── Codificación cíclica (sin/cos) ──
    # Mes: periodicidad 12
    df["month_sin"] = np.sin(2 * np.pi * idx.month / 12)
    df["month_cos"] = np.cos(2 * np.pi * idx.month / 12)

    # Día del año: periodicidad 365
    df["day_of_year_sin"] = np.sin(2 * np.pi * idx.day_of_year / 365.25)
    df["day_of_year_cos"] = np.cos(2 * np.pi * idx.day_of_year / 365.25)

    # Semana: periodicidad 52
    df["week_sin"] = np.sin(2 * np.pi * df["week"] / 52)
    df["week_cos"] = np.cos(2 * np.pi * df["week"] / 52)

    # Estación: periodicidad 4
    df["season_sin"] = np.sin(2 * np.pi * df["season"] / 4)
    df["season_cos"] = np.cos(2 * np.pi * df["season"] / 4)

    logger.debug(f"Features calendáricas agregadas: {8 + 6} columnas")
    return df


# ─────────────────────────────────────────────────────────────
# LAGS
# ─────────────────────────────────────────────────────────────

def add_lag_features(
    df: pd.DataFrame,
    columns: List[str],
    lags: List[int],
) -> pd.DataFrame:
    """
    Agrega features de lag para las columnas especificadas.
    Los lags son hacia atrás (pasado), nunca introducen look-ahead.

    Args:
        df: DataFrame con índice temporal.
        columns: Columnas a laggear.
        lags: Lista de periodos de lag (ej. [1, 3, 7, 14, 30]).

    Returns:
        DataFrame con columnas de lag agregadas.
    """
    df = df.copy()
    n_added = 0

    for col in columns:
        if col not in df.columns:
            logger.warning(f"Columna '{col}' no encontrada para lag. Saltando.")
            continue
        for lag in lags:
            lag_col = f"{col}_lag_{lag}"
            df[lag_col] = df[col].shift(lag)
            n_added += 1

    logger.debug(f"Lags agregados: {n_added} columnas (lags={lags})")
    return df


# ─────────────────────────────────────────────────────────────
# ROLLING WINDOWS
# ─────────────────────────────────────────────────────────────

def add_rolling_features(
    df: pd.DataFrame,
    columns: List[str],
    windows: List[int],
    min_periods_factor: float = 0.5,
) -> pd.DataFrame:
    """
    Agrega estadísticas de ventana deslizante (rolling).
    Incluye: media, máximo, mínimo, desviación estándar.
    Usa shift(1) para evitar look-ahead (el valor actual no entra en la ventana).

    Args:
        df: DataFrame con índice temporal.
        columns: Columnas a calcular rolling.
        windows: Tamaños de ventana.
        min_periods_factor: Fracción mínima de períodos no-NaN para calcular.

    Returns:
        DataFrame con features de rolling agregados.
    """
    df = df.copy()
    n_added = 0

    for col in columns:
        if col not in df.columns:
            logger.warning(f"Columna '{col}' no encontrada para rolling. Saltando.")
            continue

        # Shift(1) garantiza que no usamos el valor actual
        col_shifted = df[col].shift(1)

        for window in windows:
            min_periods = max(1, int(window * min_periods_factor))

            df[f"{col}_roll_mean_{window}"] = (
                col_shifted.rolling(window=window, min_periods=min_periods).mean()
            )
            df[f"{col}_roll_max_{window}"] = (
                col_shifted.rolling(window=window, min_periods=min_periods).max()
            )
            df[f"{col}_roll_min_{window}"] = (
                col_shifted.rolling(window=window, min_periods=min_periods).min()
            )
            df[f"{col}_roll_std_{window}"] = (
                col_shifted.rolling(window=window, min_periods=min_periods).std()
            )
            n_added += 4

    logger.debug(f"Rolling features agregados: {n_added} columnas (windows={windows})")
    return df


# ─────────────────────────────────────────────────────────────
# ACUMULADOS
# ─────────────────────────────────────────────────────────────

def add_cumulative_features(
    df: pd.DataFrame,
    columns: List[str],
    windows: List[int] = [7, 14, 30, 90],
) -> pd.DataFrame:
    """
    Agrega acumulados temporales de las variables meteorológicas.
    Útil para capturar efectos de memoria hídrica.

    Args:
        df: DataFrame.
        columns: Columnas a acumular.
        windows: Ventanas de acumulación en períodos.

    Returns:
        DataFrame con features acumulados.
    """
    df = df.copy()
    n_added = 0

    for col in columns:
        if col not in df.columns:
            continue

        col_shifted = df[col].shift(1)

        for window in windows:
            # Suma acumulada en la ventana
            df[f"{col}_accum_{window}"] = (
                col_shifted.rolling(window=window, min_periods=1).sum()
            )
            n_added += 1

    logger.debug(f"Acumulados agregados: {n_added} columnas")
    return df


# ─────────────────────────────────────────────────────────────
# TARGETS (HORIZONTES DE PREDICCIÓN)
# ─────────────────────────────────────────────────────────────

def create_forecast_targets(
    df: pd.DataFrame,
    target_col: str,
    horizons: List[int],
) -> pd.DataFrame:
    """
    Crea columnas target para cada horizonte de predicción.
    Usa shift(-horizon) para que cada fila contenga el valor futuro.
    ⚠️ Las filas al final del DataFrame tendrán NaN en los targets.

    Args:
        df: DataFrame con índice temporal.
        target_col: Columna objetivo.
        horizons: Horizontes de predicción [3, 7, 14, 30].

    Returns:
        DataFrame con columnas target futuras.
    """
    df = df.copy()

    for h in horizons:
        target_name = f"target_h{h}"
        df[target_name] = df[target_col].shift(-h)
        logger.debug(f"Target creado: {target_name} (horizonte={h})")

    # Registrar cuántas filas se perderán
    max_horizon = max(horizons)
    logger.info(
        f"Targets de forecast creados (horizontes: {horizons}). "
        f"Se perderán {max_horizon} observaciones al final."
    )

    return df


# ─────────────────────────────────────────────────────────────
# PIPELINE COMPLETO DE FEATURES TEMPORALES
# ─────────────────────────────────────────────────────────────

class TemporalFeatureEngineer:
    """
    Orquesta toda la ingeniería de features temporales.
    Garantiza orden temporal correcto y sin data leakage.
    """

    def __init__(self, config: Optional[Dict] = None):
        self.config = config or load_config()
        self.feat_cfg = self.config["features"]
        self.data_cfg = self.config["data"]
        self.forecast_cfg = self.config["forecasting"]
        self.target_col = self.data_cfg["target_column"]
        self.feature_cols = self.data_cfg["feature_columns"]
        self.feature_names_: Optional[List[str]] = None

    def fit_transform(
        self,
        df: pd.DataFrame,
        create_targets: bool = True,
    ) -> pd.DataFrame:
        """
        Genera todas las features temporales sobre el DataFrame.
        No requiere fit ya que no aprende parámetros del dataset.

        Args:
            df: DataFrame con índice DatetimeIndex ordenado.
            create_targets: Si True, crea columnas target futuras.

        Returns:
            DataFrame con todas las features generadas.
        """
        logger.info("Iniciando ingeniería de features temporales...")
        n_cols_initial = len(df.columns)

        # 1. Features calendáricas y cíclicas
        df = add_calendar_features(df)

        # 2. Columnas disponibles para features (originales + transformadas)
        base_cols = [c for c in self.feature_cols if c in df.columns]
        # También incluir versiones log-transformadas si existen
        log_cols = [f"{c}_log1p" for c in base_cols if f"{c}_log1p" in df.columns]
        target_avail = [self.target_col] if self.target_col in df.columns else []
        all_feature_cols = base_cols + log_cols + target_avail

        # 3. Lags
        lags = self.feat_cfg.get("lags", [1, 3, 7, 14, 30])
        df = add_lag_features(df, all_feature_cols, lags)

        # 4. Rolling windows
        windows = self.feat_cfg.get("rolling_windows", [3, 7, 14, 30])
        df = add_rolling_features(df, all_feature_cols, windows)

        # 5. Acumulados (especialmente para precipitación)
        if self.feat_cfg.get("use_acumulados", True):
            accum_cols = [c for c in all_feature_cols if "PRECIP" in c or "TEMP" in c or "RS" in c]
            df = add_cumulative_features(df, accum_cols, windows=[7, 14, 30])

        # 6. Targets de forecast
        if create_targets:
            horizons = self.forecast_cfg.get("horizons", [3, 7, 14, 30])
            df = create_forecast_targets(df, self.target_col, horizons)

        n_cols_final = len(df.columns)
        n_new = n_cols_final - n_cols_initial
        logger.info(
            f"Feature engineering completado: "
            f"{n_cols_initial} → {n_cols_final} columnas (+{n_new} nuevas)"
        )

        self.feature_names_ = df.columns.tolist()
        return df

    def transform(self, df: pd.DataFrame, create_targets: bool = False) -> pd.DataFrame:
        """
        Transforma nuevos datos usando la misma lógica.
        Útil para inferencia en tiempo real.
        """
        return self.fit_transform(df, create_targets=create_targets)

    def get_feature_names(
        self,
        exclude_targets: bool = True,
        exclude_original: bool = False,
    ) -> List[str]:
        """
        Retorna lista de nombres de features disponibles.

        Args:
            exclude_targets: Si True, excluye columnas 'target_h*'.
            exclude_original: Si True, excluye columnas originales.

        Returns:
            Lista de nombres de features.
        """
        if self.feature_names_ is None:
            raise RuntimeError("Llama a fit_transform() primero.")

        features = self.feature_names_.copy()

        if exclude_targets:
            features = [f for f in features if not f.startswith("target_h")]

        if exclude_original:
            original = self.feature_cols + [self.target_col]
            features = [f for f in features if f not in original]

        return features

    def get_target_columns(self) -> List[str]:
        """Retorna columnas target creadas."""
        if self.feature_names_ is None:
            return []
        horizons = self.forecast_cfg.get("horizons", [3, 7, 14, 30])
        return [f"target_h{h}" for h in horizons]


if __name__ == "__main__":
    from src.utils.logger import setup_logger
    from src.preprocessing.data_loader import generate_synthetic_dataset

    setup_logger()

    # Datos de prueba
    df_raw = generate_synthetic_dataset(n_years=40, seed=42)
    df = df_raw.set_index("FECHA")
    df.index = pd.DatetimeIndex(df.index)

    print(f"Shape inicial: {df.shape}")

    # Feature engineering
    fe = TemporalFeatureEngineer()
    df_features = fe.fit_transform(df, create_targets=True)

    print(f"Shape final: {df_features.shape}")
    print(f"NaN por columna (primeras 10):")
    nan_counts = df_features.isnull().sum()
    print(nan_counts[nan_counts > 0].head(10))

    feature_list = fe.get_feature_names(exclude_targets=True)
    target_list = fe.get_target_columns()
    print(f"\nFeatures: {len(feature_list)}")
    print(f"Targets: {target_list}")
