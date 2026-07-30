"""
preprocessing/cleaner.py
Limpieza de datos, tratamiento de outliers, imputación y transformaciones.
Adaptado a las distribuciones observadas:
- PRECIP: fuertemente sesgada (log1p)
- Humedad_mm: concentración en valores bajos (~45-55mm)
- WS, RS: right-skewed → robust scaling
"""
from __future__ import annotations

import pickle
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.preprocessing import (
    PowerTransformer,
    QuantileTransformer,
    RobustScaler,
    StandardScaler,
)
from loguru import logger

from src.utils.helpers import load_config, save_model, load_model


# ─────────────────────────────────────────────────────────────
# CLEANER PRINCIPAL
# ─────────────────────────────────────────────────────────────

class DataCleaner:
    """
    Pipeline de limpieza y transformación de datos meteorológicos.

    Estrategia basada en distribuciones observadas:
    1. Imputación de valores faltantes (interpolación temporal)
    2. Detección y tratamiento de outliers (IQR / zscore)
    3. Winsorization para eventos extremos
    4. Transformaciones de distribución (log1p para PRECIP)
    5. Scaling robusto (RobustScaler para columnas con outliers)
    """

    def __init__(self, config: Optional[Dict] = None):
        self.config = config or load_config()
        self.prep_cfg = self.config["preprocessing"]
        self.data_cfg = self.config["data"]
        self.target_col = self.data_cfg["target_column"]

        # Transformadores ajustados en fit
        self.scalers: Dict[str, object] = {}
        self.transformers: Dict[str, object] = {}
        self.winsorize_limits: Dict[str, Tuple[float, float]] = {}
        self.is_fitted = False

    def fit(self, df: pd.DataFrame) -> "DataCleaner":
        """
        Ajusta los transformadores sobre datos de entrenamiento.
        ⚠️ Solo llamar con datos de TRAIN para evitar data leakage.

        Args:
            df: DataFrame de entrenamiento con índice temporal.

        Returns:
            self
        """
        logger.info("Ajustando DataCleaner sobre datos de entrenamiento...")
        df_clean = self._impute(df)

        # ── Calcular límites de winsorization desde train ──
        winsorize_cfg = self.prep_cfg.get("winsorize", {})
        for col, limits in winsorize_cfg.items():
            if col in df_clean.columns:
                lower_val = df_clean[col].quantile(limits.get("lower", 0.01))
                upper_val = df_clean[col].quantile(limits.get("upper", 0.99))
                self.winsorize_limits[col] = (lower_val, upper_val)
                logger.debug(
                    f"Winsorize '{col}': [{lower_val:.3f}, {upper_val:.3f}]"
                )

        # ── Ajustar transformadores de distribución ──
        log_cols = self.prep_cfg.get("log_transform_columns", [])
        for col in log_cols:
            if col in df_clean.columns:
                # Log1p ya es determinista, no requiere fit
                # pero registramos qué columnas transformar
                self.transformers[f"log1p_{col}"] = True
                logger.debug(f"Log1p registrado para: {col}")

        # ── Ajustar RobustScaler para columnas con outliers ──
        robust_cols = self.prep_cfg.get("robust_scale_columns", [])
        for col in robust_cols:
            if col in df_clean.columns:
                scaler = RobustScaler()
                # Aplicar log1p antes si está en la lista de log transforms
                col_data = df_clean[[col]].copy()
                if f"log1p_{col}" in self.transformers:
                    col_data[col] = np.log1p(col_data[col].clip(lower=0))
                scaler.fit(col_data)
                self.scalers[col] = scaler
                logger.debug(
                    f"RobustScaler ajustado para '{col}': "
                    f"center={scaler.center_[0]:.3f}"
                )

        self.is_fitted = True
        logger.info("DataCleaner ajustado correctamente.")
        return self

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Aplica todas las transformaciones al DataFrame.

        Args:
            df: DataFrame a transformar.

        Returns:
            DataFrame transformado.
        """
        if not self.is_fitted:
            raise RuntimeError("Llama a fit() antes de transform().")

        df = df.copy()

        # 1. Imputación
        df = self._impute(df)

        # 2. Clipping físico
        bounds = self.data_cfg.get("physical_bounds", {})
        for col, lim in bounds.items():
            if col in df.columns:
                df[col] = df[col].clip(lower=lim["min"], upper=lim["max"])

        # 3. Winsorization
        for col, (lo, hi) in self.winsorize_limits.items():
            if col in df.columns:
                df[col] = df[col].clip(lower=lo, upper=hi)

        # 4. Log1p para PRECIP (distribución muy sesgada)
        log_cols = self.prep_cfg.get("log_transform_columns", [])
        for col in log_cols:
            if col in df.columns and f"log1p_{col}" in self.transformers:
                df[col] = np.log1p(df[col].clip(lower=0))
                df = df.rename(columns={col: f"{col}_log1p"})

        return df

    def fit_transform(self, df: pd.DataFrame) -> pd.DataFrame:
        """Ajusta y transforma en un solo paso."""
        return self.fit(df).transform(df)

    def _impute(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Imputa valores faltantes con estrategia temporal.
        - Interpolación lineal para valores internos
        - Forward/backward fill para extremos
        """
        df = df.copy()
        numeric_cols = df.select_dtypes(include=[np.number]).columns

        n_missing_before = df[numeric_cols].isnull().sum().sum()
        if n_missing_before > 0:
            logger.info(f"Imputando {n_missing_before} valores faltantes...")

            for col in numeric_cols:
                if df[col].isnull().any():
                    # Interpolación temporal (respeta el orden temporal)
                    df[col] = df[col].interpolate(
                        method="linear", limit_direction="both"
                    )
                    # Rellenar extremos con forward/backward fill
                    df[col] = df[col].ffill().bfill()

            n_missing_after = df[numeric_cols].isnull().sum().sum()
            logger.info(
                f"Imputación completada: {n_missing_before} → {n_missing_after} valores faltantes"
            )
        return df

    def detect_outliers(
        self,
        df: pd.DataFrame,
        method: str = "iqr",
        threshold: float = 3.5,
    ) -> pd.DataFrame:
        """
        Detecta outliers en el dataset.

        Args:
            df: DataFrame.
            method: 'iqr' | 'zscore' | 'isolation_forest'.
            threshold: Factor de umbral (1.5-3.0 para IQR, 2.5-3.5 para zscore).

        Returns:
            DataFrame booleano indicando outliers por columna.
        """
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        outlier_mask = pd.DataFrame(False, index=df.index, columns=numeric_cols)

        if method == "iqr":
            for col in numeric_cols:
                Q1 = df[col].quantile(0.25)
                Q3 = df[col].quantile(0.75)
                IQR = Q3 - Q1
                if IQR > 0:
                    lower = Q1 - threshold * IQR
                    upper = Q3 + threshold * IQR
                    outlier_mask[col] = (df[col] < lower) | (df[col] > upper)

        elif method == "zscore":
            for col in numeric_cols:
                z_scores = np.abs(stats.zscore(df[col].dropna()))
                outlier_mask.loc[df[col].dropna().index, col] = z_scores > threshold

        elif method == "isolation_forest":
            from sklearn.ensemble import IsolationForest
            for col in numeric_cols:
                iso = IsolationForest(
                    contamination=0.05, random_state=42, n_jobs=-1
                )
                mask = iso.fit_predict(df[[col]].dropna()) == -1
                outlier_mask.loc[df[col].dropna().index, col] = mask

        total_outliers = outlier_mask.sum().sum()
        logger.info(
            f"Outliers detectados ({method}): {total_outliers} "
            f"({total_outliers / df.size * 100:.2f}% del dataset)"
        )
        return outlier_mask

    def save(self, path: str) -> None:
        """Guarda el cleaner ajustado."""
        save_model(self, path)
        logger.info(f"DataCleaner guardado: {path}")

    @classmethod
    def load(cls, path: str) -> "DataCleaner":
        """Carga un DataCleaner guardado."""
        return load_model(path)

    def get_transform_summary(self) -> Dict:
        """Resumen de transformaciones aplicadas."""
        return {
            "is_fitted": self.is_fitted,
            "log_transforms": [
                k.replace("log1p_", "") for k in self.transformers
                if k.startswith("log1p_")
            ],
            "scaled_columns": list(self.scalers.keys()),
            "winsorized_columns": {
                col: {"lower": float(lo), "upper": float(hi)}
                for col, (lo, hi) in self.winsorize_limits.items()
            },
        }


# ─────────────────────────────────────────────────────────────
# ANÁLISIS DE DISTRIBUCIÓN
# ─────────────────────────────────────────────────────────────

def analyze_distribution(
    df: pd.DataFrame,
    columns: Optional[List[str]] = None,
) -> Dict:
    """
    Analiza las distribuciones de las columnas numéricas.
    Detecta skewness, bimodalidad y necesidades de transformación.

    Returns:
        Diccionario con recomendaciones por columna.
    """
    if columns is None:
        columns = df.select_dtypes(include=[np.number]).columns.tolist()

    recommendations = {}

    for col in columns:
        if col not in df.columns:
            continue

        data = df[col].dropna()
        skew = data.skew()
        kurt = data.kurt()
        zero_pct = (data == 0).mean() * 100

        rec = {
            "skewness": float(round(skew, 3)),
            "kurtosis": float(round(kurt, 3)),
            "zero_percentage": float(round(zero_pct, 2)),
            "min": float(data.min()),
            "max": float(data.max()),
            "recommended_transform": "none",
        }

        # Recomendación de transformación
        if abs(skew) > 2 and zero_pct > 50:
            rec["recommended_transform"] = "log1p"
            rec["reason"] = "Alta asimetría con muchos ceros (ej. PRECIP)"
        elif abs(skew) > 1.5:
            rec["recommended_transform"] = "log1p"
            rec["reason"] = "Distribución fuertemente asimétrica"
        elif abs(skew) > 0.8:
            rec["recommended_transform"] = "robust_scale"
            rec["reason"] = "Distribución moderadamente asimétrica"
        else:
            rec["reason"] = "Distribución aproximadamente normal"

        recommendations[col] = rec

        logger.debug(
            f"'{col}': skew={skew:.2f}, kurt={kurt:.2f}, "
            f"zeros={zero_pct:.1f}% → {rec['recommended_transform']}"
        )

    # Log resumen
    logger.info("Análisis de distribuciones completado:")
    for col, info in recommendations.items():
        logger.info(
            f"  {col}: skew={info['skewness']:.2f} → {info['recommended_transform']}"
        )

    return recommendations


if __name__ == "__main__":
    from src.utils.logger import setup_logger
    from src.preprocessing.data_loader import generate_synthetic_dataset, DataLoader

    setup_logger()

    # Generar datos de prueba
    df_raw = generate_synthetic_dataset(n_years=40, seed=42)
    loader = DataLoader()
    df = loader.load_from_dataframe(df_raw) if hasattr(loader, "load_from_dataframe") else (
        df_raw.set_index("FECHA")
    )

    # Analizar distribuciones
    recs = analyze_distribution(df)
    for col, info in recs.items():
        print(f"{col}: {info['recommended_transform']} — {info['reason']}")

    # Test cleaner
    train_size = int(len(df) * 0.7)
    df_train = df.iloc[:train_size]
    df_test = df.iloc[train_size:]

    cleaner = DataCleaner()
    df_train_clean = cleaner.fit_transform(df_train)
    df_test_clean = cleaner.transform(df_test)

    print("\nColumnas después de transformación:", df_train_clean.columns.tolist())
    print(cleaner.get_transform_summary())
