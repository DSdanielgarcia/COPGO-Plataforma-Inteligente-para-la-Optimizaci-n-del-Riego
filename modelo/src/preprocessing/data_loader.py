"""
preprocessing/data_loader.py
Carga, validación inicial y división temporal del dataset.
Maneja la carga desde CSV, validación de tipos y split temporal estricto.
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from loguru import logger

from src.utils.helpers import (
    check_data_quality,
    clip_physical_bounds,
    load_config,
    validate_input_dataframe,
)


# ─────────────────────────────────────────────────────────────
# CARGADOR PRINCIPAL
# ─────────────────────────────────────────────────────────────

class DataLoader:
    """
    Carga y prepara el dataset histórico para entrenamiento.
    Garantiza orden temporal estricto y sin data leakage.
    """

    def __init__(self, config: Optional[Dict] = None):
        self.config = config or load_config()
        self.data_cfg = self.config["data"]
        self.date_col = self.data_cfg["date_column"]
        self.target_col = self.data_cfg["target_column"]
        self.feature_cols = self.data_cfg["feature_columns"]
        self.physical_bounds = self.data_cfg.get("physical_bounds", {})
        self.df_raw: Optional[pd.DataFrame] = None
        self.df_clean: Optional[pd.DataFrame] = None

    def load(self, path: str) -> pd.DataFrame:
        """
        Carga el dataset desde CSV y realiza validación inicial.

        Args:
            path: Ruta al archivo CSV.

        Returns:
            DataFrame con índice temporal correctamente configurado.
        """
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"Dataset no encontrado: {path}")

        logger.info(f"Cargando dataset desde: {path}")

        # Leer CSV
        df = pd.read_csv(path, low_memory=False)
        logger.info(f"Dataset leído: {df.shape[0]} filas × {df.shape[1]} columnas")

        # Validar columnas requeridas
        required = [self.date_col] + self.feature_cols + [self.target_col]
        is_valid, errors = validate_input_dataframe(df, required, self.date_col)
        if not is_valid:
            raise ValueError(f"Dataset inválido: {errors}")

        # Parsear fechas
        df[self.date_col] = pd.to_datetime(
            df[self.date_col], format=self.data_cfg.get("date_format", "%Y-%m-%d")
        )

        # Ordenar por fecha (crítico para series temporales)
        df = df.sort_values(self.date_col).reset_index(drop=True)

        # Verificar duplicados temporales
        dupl_dates = df[self.date_col].duplicated().sum()
        if dupl_dates > 0:
            logger.warning(
                f"Se encontraron {dupl_dates} fechas duplicadas. "
                "Se conservará el último registro."
            )
            df = df.drop_duplicates(subset=[self.date_col], keep="last")

        # Establecer fecha como índice
        # Establecer fecha como índice
        df = df.set_index(self.date_col)

        # Inferir frecuencia real
        inferred_freq = pd.infer_freq(df.index)

        # Si se puede inferir, asignarla
        if inferred_freq is not None:
            df.index = pd.DatetimeIndex(df.index, freq=inferred_freq)

        # Si no se puede inferir, asumir diaria SIN reindexar
        else:
            logger.warning(
                "No se pudo inferir frecuencia. "
                "Se mantendrá el índice original sin reindexación."
            )
        # Clipping físico
        df = clip_physical_bounds(df, self.physical_bounds)

        # Reporte de calidad
        quality = check_data_quality(df)
        logger.info(
            f"Calidad — missing: {sum(quality['missing_values'].values())} celdas, "
            f"rango temporal: {df.index.min().date()} → {df.index.max().date()}"
        )

        self.df_raw = df.copy()
        return df

    def get_temporal_split(
        self,
        df: pd.DataFrame,
        test_days: int = 365,
        val_days: int = 180,
    ) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """
        Split temporal estricto sin data leakage.
        ⚠️ NUNCA usar train_test_split aleatorio con series temporales.

        Timeline: [────TRAIN────][─VAL─][─TEST─]

        Args:
            df: DataFrame ordenado temporalmente.
            test_days: Días en el conjunto de test.
            val_days: Días en el conjunto de validación.

        Returns:
            (df_train, df_val, df_test)
        """
        total = len(df)
        # Estimamos días por observaciones (frecuencia puede ser mensual)
        # Ajustamos según la frecuencia del índice
        freq = pd.infer_freq(df.index)

        # Detectar frecuencia real
        if freq is None:
            logger.warning(
                "No se pudo inferir frecuencia. Asumiendo frecuencia diaria."
            )
            observations_per_day = 1

        elif freq.startswith("D"):
            # Diario
            observations_per_day = 1

        elif freq.startswith("M") or freq.startswith("M"):
            # Mensual
            observations_per_day = 1 / 30.44

        else:
            logger.warning(
                f"Frecuencia desconocida ({freq}). Asumiendo diaria."
            )
            observations_per_day = 1

        test_obs = max(int(test_days * observations_per_day), 30)
        val_obs = max(int(val_days * observations_per_day), 30)
        train_obs = total - test_obs - val_obs

        if train_obs < 50:
            raise ValueError(
                f"Dataset demasiado pequeño. train_obs={train_obs} < 50. "
                f"Reduce test_days o val_days."
            )

        df_train = df.iloc[:train_obs]
        df_val = df.iloc[train_obs : train_obs + val_obs]
        df_test = df.iloc[train_obs + val_obs :]

        logger.info(
            f"Split temporal:\n"
            f"  Train: {len(df_train)} obs  [{df_train.index.min().date()} → {df_train.index.max().date()}]\n"
            f"  Val:   {len(df_val)} obs  [{df_val.index.min().date()} → {df_val.index.max().date()}]\n"
            f"  Test:  {len(df_test)} obs  [{df_test.index.min().date()} → {df_test.index.max().date()}]"
        )

        return df_train, df_val, df_test

    def get_walk_forward_splits(
        self,
        df: pd.DataFrame,
        n_splits: int = 5,
    ) -> List[Tuple[pd.Index, pd.Index]]:
        """
        Genera splits de validación Walk-Forward (purged).
        Garantiza que no haya solapamiento temporal entre train y val.

        Args:
            df: DataFrame con índice temporal.
            n_splits: Número de splits.

        Returns:
            Lista de (train_idx, val_idx).
        """
        from sklearn.model_selection import TimeSeriesSplit

        tscv = TimeSeriesSplit(n_splits=n_splits)
        splits = []

        for train_idx, val_idx in tscv.split(df):
            train_index = df.index[train_idx]
            val_index = df.index[val_idx]
            splits.append((train_index, val_index))
            logger.debug(
                f"Fold: train {train_index[0].date()}→{train_index[-1].date()} | "
                f"val {val_index[0].date()}→{val_index[-1].date()}"
            )

        logger.info(f"Walk-Forward: {n_splits} folds generados")
        return splits

    def describe_dataset(self, df: Optional[pd.DataFrame] = None) -> Dict:
        """Genera descripción completa del dataset."""
        if df is None:
            df = self.df_raw
        if df is None:
            raise RuntimeError("Primero llama a load()")

        numeric = df.select_dtypes(include=[np.number])

        desc = {
            "shape": df.shape,
            "date_range": {
                "start": df.index.min().isoformat(),
                "end": df.index.max().isoformat(),
                "total_days": (df.index.max() - df.index.min()).days,
                "n_observations": len(df),
            },
            "target_stats": {
                "mean": float(df[self.target_col].mean()),
                "std": float(df[self.target_col].std()),
                "min": float(df[self.target_col].min()),
                "max": float(df[self.target_col].max()),
                "q25": float(df[self.target_col].quantile(0.25)),
                "q50": float(df[self.target_col].quantile(0.50)),
                "q75": float(df[self.target_col].quantile(0.75)),
                "skewness": float(df[self.target_col].skew()),
                # Distribución sesgada con concentración en valores bajos
                "drought_pct": float(
                    (df[self.target_col] <= 55).mean() * 100
                ),
            },
            "missing_pct": (df.isnull().mean() * 100).round(2).to_dict(),
            "skewness": numeric.skew().round(3).to_dict(),
        }

        # Log estadísticas clave
        logger.info(
            f"📊 Dataset: {desc['date_range']['n_observations']} observaciones, "
            f"{desc['date_range']['total_days']} días\n"
            f"   Humedad — media: {desc['target_stats']['mean']:.1f}mm, "
            f"sequía (<55mm): {desc['target_stats']['drought_pct']:.1f}%"
        )
        return desc


# ─────────────────────────────────────────────────────────────
# FUNCIÓN DE CONVENIENCIA
# ─────────────────────────────────────────────────────────────

def load_dataset(path: str, config: Optional[Dict] = None) -> pd.DataFrame:
    """Función de conveniencia para cargar el dataset."""
    loader = DataLoader(config)
    return loader.load(path)


def generate_synthetic_dataset(
    n_years: int = 10,
    start_year: int = 1985,
    seed: int = 42,
    save_path: Optional[str] = None,
) -> pd.DataFrame:
    """
    Genera un dataset sintético realista para pruebas.
    Replica las distribuciones observadas en el análisis exploratorio:
    - PRECIP: fuertemente sesgada (mayoría ceros, eventos extremos raros)
    - Humedad_mm: concentración en valores bajos (~45-55mm)
    - Estacionalidad en todas las variables

    Args:
        n_years: Número de años a simular.
        start_year: Año de inicio.
        seed: Semilla aleatoria.
        save_path: Si se especifica, guarda el CSV.

    Returns:
        DataFrame con datos sintéticos.
    """
    rng = np.random.default_rng(seed)
    n_days = n_years * 365

    # Fechas diarias
    dates = pd.date_range(
        start=f"{start_year}-01-01",
        periods=n_days,
        freq="D",
    )
    months = dates.month

    # ── TEMPERATURA: distribución estacional ──
    temp_base = 15.0
    temp_seasonal = 10 * np.cos(2 * np.pi * (months - 7) / 12)
    temp_noise = rng.normal(0, 3, n_days)
    temp = temp_base + temp_seasonal + temp_noise

    # ── RADIACIÓN SOLAR: correlacionada con temperatura ──
    rs_base = 17 + 8 * np.sin(2 * np.pi * months / 12)
    rs_noise = rng.normal(0, 3, n_days)
    rs = np.clip(rs_base + rs_noise, 1, 35)

    # ── VELOCIDAD DEL VIENTO: distribución right-skewed ──
    ws = rng.gamma(shape=2, scale=4, size=n_days)
    ws = np.clip(ws, 0, 40)

    # ── PRECIPITACIÓN: muy sesgada, mayoritariamente 0 ──
    # Probabilidad de lluvia varía estacionalmente
    rain_prob = 0.3 + 0.2 * np.cos(2 * np.pi * (months - 11) / 12)
    rain_events = rng.random(n_days) < rain_prob
    rain_amount = rng.exponential(scale=5, size=n_days)
    # Eventos extremos raros (top 1%)
    extreme_events = rng.random(n_days) < 0.01
    rain_amount[extreme_events] += rng.exponential(scale=30, size=extreme_events.sum())
    precip = np.where(rain_events, rain_amount, 0.0)

    # ── HUMEDAD DEL SUELO: balance hídrico simplificado ──
    # Concentración en valores bajos como se observa en las distribuciones
    humidity = np.zeros(n_days)
    humidity[0] = 60.0  # estado inicial
    ET_rate = 0.01  # evapotranspiración mensual

    for i in range(1, n_days):
        # Balance hídrico
        et = ET_rate * rs[i] * (1 + temp[i] / 30)
        gain = precip[i] * 0.5  # eficiencia de recarga
        humidity[i] = np.clip(
            humidity[i - 1] - et + gain,
            20.0, 100.0
        )

    # Agregar ruido a la humedad
    humidity += rng.normal(0, 2, n_days)
    humidity = np.clip(humidity, 20.0, 100.0)

    df = pd.DataFrame({
        "FECHA": dates,
        "PRECIP": np.round(precip, 3),
        "TEMP": np.round(temp, 3),
        "RS": np.round(rs, 3),
        "WS": np.round(ws, 3),
        "Humedad_mm": np.round(humidity, 3),
    })

    if save_path:
        Path(save_path).parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(save_path, index=False)
        logger.info(f"Dataset sintético guardado: {save_path} ({len(df)} registros)")

    logger.info(
        f"Dataset sintético generado: {len(df)} registros "
        f"({start_year}-{start_year + n_years - 1})"
    )
    return df


if __name__ == "__main__":
    from src.utils.logger import setup_logger

    setup_logger()

    # Generar dataset de prueba
    df_synth = generate_synthetic_dataset(
        n_years=40,
        save_path="data/raw/synthetic_dataset.csv",
    )
    print(df_synth.describe())

    # Cargar y validar
    loader = DataLoader()
    df = loader.load("data/raw/synthetic_dataset.csv")
    desc = loader.describe_dataset(df)
    print("\nEstadísticas del target:")
    for k, v in desc["target_stats"].items():
        print(f"  {k}: {v}")

    # Split temporal
    train, val, test = loader.get_temporal_split(df)
    print(f"\nTrain: {len(train)}, Val: {len(val)}, Test: {len(test)}")