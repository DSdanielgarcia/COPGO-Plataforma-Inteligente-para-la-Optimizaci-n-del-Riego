"""
utils/helpers.py
Funciones auxiliares y utilidades generales del proyecto.
"""
import os
import json
import pickle
import time
import hashlib
from pathlib import Path
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd
import yaml
from loguru import logger


# ─────────────────────────────────────────────────────────────
# CONFIGURACIÓN
# ─────────────────────────────────────────────────────────────

def load_config(config_path: str = "config/config.yaml") -> Dict:
    """Carga el archivo de configuración YAML."""
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Config no encontrado: {config_path}")
    with open(path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)
    logger.info(f"Configuración cargada desde: {config_path}")
    return config


def save_config(config: Dict, path: str) -> None:
    """Guarda configuración a YAML."""
    with open(path, "w", encoding="utf-8") as f:
        yaml.dump(config, f, default_flow_style=False, allow_unicode=True)


# ─────────────────────────────────────────────────────────────
# PERSISTENCIA DE MODELOS Y OBJETOS
# ─────────────────────────────────────────────────────────────

def save_model(model: Any, path: str) -> None:
    """Guarda un modelo con pickle."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        pickle.dump(model, f, protocol=pickle.HIGHEST_PROTOCOL)
    size_mb = Path(path).stat().st_size / (1024 * 1024)
    logger.info(f"Modelo guardado: {path} ({size_mb:.2f} MB)")


def load_model(path: str) -> Any:
    """Carga un modelo desde pickle."""
    if not Path(path).exists():
        raise FileNotFoundError(f"Modelo no encontrado: {path}")
    with open(path, "rb") as f:
        model = pickle.load(f)
    logger.info(f"Modelo cargado: {path}")
    return model


def save_json(data: Any, path: str, indent: int = 2) -> None:
    """Guarda datos en JSON."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=indent, ensure_ascii=False, default=str)
    logger.debug(f"JSON guardado: {path}")


def load_json(path: str) -> Any:
    """Carga datos desde JSON."""
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


# ─────────────────────────────────────────────────────────────
# UTILIDADES DE TIEMPO
# ─────────────────────────────────────────────────────────────

class Timer:
    """Temporizador de contexto para medir tiempo de ejecución."""

    def __init__(self, name: str = ""):
        self.name = name
        self.start_time = None
        self.elapsed = None

    def __enter__(self):
        self.start_time = time.perf_counter()
        return self

    def __exit__(self, *args):
        self.elapsed = time.perf_counter() - self.start_time
        label = f"[{self.name}] " if self.name else ""
        logger.info(f"{label}Tiempo transcurrido: {self.elapsed:.3f}s")

    def __str__(self):
        return f"{self.elapsed:.3f}s"


def get_timestamp() -> str:
    """Retorna timestamp actual como string."""
    return datetime.now().strftime("%Y%m%d_%H%M%S")


# ─────────────────────────────────────────────────────────────
# VALIDACIÓN DE DATOS
# ─────────────────────────────────────────────────────────────

def validate_input_dataframe(
    df: pd.DataFrame,
    required_columns: List[str],
    date_column: str = "FECHA",
) -> Tuple[bool, List[str]]:
    """
    Valida que el DataFrame tiene las columnas requeridas y
    que el índice temporal es correcto.

    Returns:
        (is_valid, list_of_errors)
    """
    errors = []

    # Verificar columnas requeridas
    missing = [col for col in required_columns if col not in df.columns]
    if missing:
        errors.append(f"Columnas faltantes: {missing}")

    # Verificar columna de fecha
    if date_column in df.columns:
        try:
            pd.to_datetime(df[date_column])
        except Exception as e:
            errors.append(f"Error en columna de fecha '{date_column}': {e}")

    # Verificar que no esté completamente vacío
    if df.empty:
        errors.append("El DataFrame está vacío")

    if errors:
        for err in errors:
            logger.error(err)

    return len(errors) == 0, errors


def check_data_quality(df: pd.DataFrame) -> Dict:
    """
    Genera un reporte de calidad del dataset.

    Returns:
        Diccionario con estadísticas de calidad.
    """
    report = {
        "shape": df.shape,
        "total_rows": len(df),
        "total_columns": len(df.columns),
        "missing_values": df.isnull().sum().to_dict(),
        "missing_pct": (df.isnull().mean() * 100).round(2).to_dict(),
        "duplicated_rows": df.duplicated().sum(),
        "dtypes": df.dtypes.astype(str).to_dict(),
        "memory_mb": df.memory_usage(deep=True).sum() / (1024 * 1024),
    }

    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    if numeric_cols:
        report["statistics"] = df[numeric_cols].describe().to_dict()
        # Skewness para detectar distribuciones sesgadas
        report["skewness"] = df[numeric_cols].skew().to_dict()
        report["kurtosis"] = df[numeric_cols].kurt().to_dict()

    logger.info(
        f"Calidad de datos: {report['total_rows']} filas, "
        f"{report['duplicated_rows']} duplicados, "
        f"memoria: {report['memory_mb']:.2f} MB"
    )
    return report


# ─────────────────────────────────────────────────────────────
# UTILIDADES NUMÉRICAS
# ─────────────────────────────────────────────────────────────

def safe_log1p(x: np.ndarray) -> np.ndarray:
    """Log1p seguro: clipa valores negativos primero."""
    return np.log1p(np.maximum(x, 0))


def safe_expm1(x: np.ndarray) -> np.ndarray:
    """Inversa segura de log1p."""
    return np.expm1(x)


def clip_physical_bounds(
    df: pd.DataFrame,
    bounds: Dict[str, Dict[str, float]],
) -> pd.DataFrame:
    """
    Aplica límites físicos a columnas numéricas.

    Args:
        df: DataFrame de entrada.
        bounds: Dict {columna: {min: val, max: val}}.

    Returns:
        DataFrame con valores clipados.
    """
    df = df.copy()
    for col, limits in bounds.items():
        if col in df.columns:
            original_out = (
                (df[col] < limits["min"]) | (df[col] > limits["max"])
            ).sum()
            df[col] = df[col].clip(lower=limits["min"], upper=limits["max"])
            if original_out > 0:
                logger.debug(
                    f"Clipping físico en '{col}': {original_out} valores ajustados"
                )
    return df


def compute_sample_weights(
    y: np.ndarray,
    strategy: str = "inverse_frequency",
    drought_threshold: float = 55.0,
    drought_penalty: float = 3.0,
    n_bins: int = 20,
) -> np.ndarray:
    """
    Calcula pesos de muestras para manejar desequilibrio en la variable objetivo.
    Adaptado a la distribución de Humedad_mm: concentración en valores bajos.

    Args:
        y: Variable objetivo.
        strategy: 'inverse_frequency' | 'drought_penalty'.
        drought_threshold: Umbral de sequía en mm.
        drought_penalty: Factor de penalización extra para sequías.
        n_bins: Número de bins para frecuencia.

    Returns:
        Array de pesos normalizados.
    """
    y = np.array(y)
    weights = np.ones(len(y))

    if strategy == "inverse_frequency":
        # Calcular frecuencia por bins
        bins = np.linspace(y.min(), y.max(), n_bins + 1)
        bin_indices = np.digitize(y, bins) - 1
        bin_indices = np.clip(bin_indices, 0, n_bins - 1)

        bin_counts = np.bincount(bin_indices, minlength=n_bins)
        bin_counts = np.maximum(bin_counts, 1)

        # Peso inversamente proporcional a la frecuencia del bin
        bin_weights = 1.0 / bin_counts
        bin_weights = bin_weights / bin_weights.mean()

        for i, idx in enumerate(bin_indices):
            weights[i] = bin_weights[idx]

    elif strategy == "drought_penalty":
        # Penalizar más los errores en periodos de sequía (valores bajos)
        drought_mask = y <= drought_threshold
        weights[drought_mask] = drought_penalty
        # Pesos adicionales inversamente proporcionales a la humedad
        weights *= np.maximum(drought_threshold / (y + 1e-6), 1.0)

    # Normalizar: media = 1
    weights = weights / weights.mean()
    return weights.astype(np.float32)


# ─────────────────────────────────────────────────────────────
# UTILIDADES DE DIRECTORIO
# ─────────────────────────────────────────────────────────────

def ensure_dirs(paths: List[str]) -> None:
    """Crea directorios si no existen."""
    for p in paths:
        Path(p).mkdir(parents=True, exist_ok=True)


def get_project_root() -> Path:
    """Retorna la raíz del proyecto."""
    # Subir desde src/utils hasta la raíz del proyecto
    current = Path(__file__).resolve()
    for _ in range(4):  # máx 4 niveles arriba
        if (current / "config" / "config.yaml").exists():
            return current
        current = current.parent
    return Path.cwd()


def list_models(models_dir: str = "models") -> List[Dict]:
    """Lista todos los modelos guardados con metadatos."""
    models_path = Path(models_dir)
    if not models_path.exists():
        return []

    models = []
    for f in sorted(models_path.glob("*.pkl")):
        stat = f.stat()
        models.append({
            "name": f.stem,
            "path": str(f),
            "size_mb": round(stat.st_size / (1024 * 1024), 2),
            "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
        })
    return models


def hash_dataframe(df: pd.DataFrame) -> str:
    """Genera un hash del DataFrame para verificar reproducibilidad."""
    return hashlib.md5(
        pd.util.hash_pandas_object(df, index=True).values
    ).hexdigest()


if __name__ == "__main__":
    from src.utils.logger import setup_logger
    setup_logger()

    config = load_config()
    print("Config keys:", list(config.keys()))

    # Test Timer
    with Timer("test"):
        time.sleep(0.1)

    # Test sample weights
    y_test = np.random.exponential(scale=15, size=1000) + 45
    weights = compute_sample_weights(y_test, strategy="inverse_frequency")
    print(f"Weights — min: {weights.min():.3f}, max: {weights.max():.3f}, mean: {weights.mean():.3f}")
