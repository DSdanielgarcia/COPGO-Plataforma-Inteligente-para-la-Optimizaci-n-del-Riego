"""
training/trainer.py
Orquesta el entrenamiento completo del pipeline ML.
Implementa validación walk-forward, selección automática del mejor modelo
y manejo de sample weights para distribución sesgada de Humedad_mm.
"""
from __future__ import annotations

import warnings
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from loguru import logger
from sklearn.model_selection import TimeSeriesSplit

from src.training.models import (
    WeightedEnsemble,
    build_model,
    CropStateClassifier,
)
from src.utils.helpers import (
    Timer,
    compute_sample_weights,
    get_timestamp,
    load_config,
    save_model,
    save_json,
)

warnings.filterwarnings("ignore", category=UserWarning)


# ─────────────────────────────────────────────────────────────
# MÉTRICAS DE REGRESIÓN
# ─────────────────────────────────────────────────────────────

def compute_regression_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    label: str = "",
) -> Dict[str, float]:
    """Calcula métricas de regresión estándar."""
    from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)

    # Eliminar NaN
    mask = ~(np.isnan(y_true) | np.isnan(y_pred))
    y_true, y_pred = y_true[mask], y_pred[mask]

    if len(y_true) == 0:
        return {"mae": np.nan, "rmse": np.nan, "r2": np.nan, "mape": np.nan}

    mae = mean_absolute_error(y_true, y_pred)
    rmse = np.sqrt(mean_squared_error(y_true, y_pred))
    r2 = r2_score(y_true, y_pred)

    # MAPE: evitar división por cero
    nonzero = y_true != 0
    mape = (
        np.mean(np.abs((y_true[nonzero] - y_pred[nonzero]) / y_true[nonzero])) * 100
        if nonzero.any() else np.nan
    )

    metrics = {
        "mae": round(float(mae), 4),
        "rmse": round(float(rmse), 4),
        "r2": round(float(r2), 4),
        "mape": round(float(mape), 4),
    }

    if label:
        logger.info(
            f"Métricas [{label}]: MAE={mae:.3f}mm, "
            f"RMSE={rmse:.3f}mm, R²={r2:.3f}, MAPE={mape:.1f}%"
        )
    return metrics


def compute_metrics_by_horizon(
    results_by_horizon: Dict[int, Tuple[np.ndarray, np.ndarray]],
) -> Dict[int, Dict[str, float]]:
    """Calcula métricas para cada horizonte de predicción."""
    return {
        h: compute_regression_metrics(y_true, y_pred, f"h={h}d")
        for h, (y_true, y_pred) in results_by_horizon.items()
    }


# ─────────────────────────────────────────────────────────────
# TRAINER PRINCIPAL
# ─────────────────────────────────────────────────────────────

class ModelTrainer:
    """
    Orquesta el entrenamiento de todos los modelos del proyecto.

    Flujo:
    1. Preparar features y targets
    2. Calcular sample weights (distribución sesgada)
    3. Entrenar cada modelo con walk-forward CV
    4. Evaluar todos los modelos
    5. Seleccionar el mejor automáticamente
    6. Construir ensemble con pesos óptimos
    7. Guardar modelos y métricas
    """

    def __init__(self, config: Optional[Dict] = None, output_dir: str = "models"):
        self.config = config or load_config()
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.train_cfg = self.config["training"]
        self.model_cfg = self.config["models"]
        self.forecast_cfg = self.config["forecasting"]
        self.horizons = self.forecast_cfg.get("horizons", [3, 7, 14, 30])
        self.seed = self.config["project"].get("seed", 42)

        # Resultados almacenados
        self.trained_models: Dict[str, Dict[int, Any]] = {}
        self.cv_metrics: Dict[str, Dict] = {}
        self.test_metrics: Dict[str, Dict] = {}
        self.best_model_name: Optional[str] = None
        self.ensemble: Optional[WeightedEnsemble] = None
        self.classifier: Optional[CropStateClassifier] = None
        self.feature_names_: Optional[List[str]] = None
        self.timestamp = get_timestamp()

    def prepare_Xy(
        self,
        df: pd.DataFrame,
        horizon: int,
    ) -> Tuple[pd.DataFrame, pd.Series, np.ndarray]:
        """
        Prepara X (features) e y (target) para un horizonte dado.
        Elimina filas con NaN en features o target.

        Args:
            df: DataFrame con features y columna target_h{horizon}.
            horizon: Horizonte de predicción.

        Returns:
            (X, y, sample_weights)
        """
        target_col = f"target_h{horizon}"
        if target_col not in df.columns:
            raise ValueError(f"Columna target '{target_col}' no encontrada.")

        # Columnas de features (excluir todos los targets y variables originales raw)
        exclude_patterns = ["target_h", "FECHA"]
        feature_cols = [
            c for c in df.columns
            if not any(c.startswith(p) for p in exclude_patterns)
            and c != target_col
        ]

        self.feature_names_ = feature_cols

        # Seleccionar X e y
        X = df[feature_cols].copy()
        y = df[target_col].copy()

        # Eliminar filas donde target o features son NaN
        valid_mask = ~(y.isna() | X.isna().any(axis=1))
        X = X[valid_mask]
        y = y[valid_mask]

        if len(X) == 0:
            raise ValueError(f"No quedan datos válidos para horizonte={horizon}")

        # Calcular sample weights para manejar desequilibrio
        use_weights = self.train_cfg.get("use_sample_weights", True)
        if use_weights:
            weights = compute_sample_weights(
                y.values,
                strategy=self.train_cfg.get("weight_strategy", "inverse_frequency"),
                drought_threshold=self.train_cfg.get("drought_threshold", 55.0),
                drought_penalty=self.train_cfg.get("drought_penalty_factor", 3.0),
            )
        else:
            weights = np.ones(len(y))

        logger.debug(
            f"Horizon={horizon}d: X={X.shape}, y valid={len(y)}, "
            f"NaN targets={valid_mask.sum()} / {len(valid_mask)}"
        )
        return X, y, weights

    def train_single_model(
        self,
        model_name: str,
        X_train: pd.DataFrame,
        y_train: pd.Series,
        X_val: pd.DataFrame,
        y_val: pd.Series,
        sample_weight: np.ndarray,
        horizon: int,
    ) -> Tuple[Any, Dict[str, float]]:
        """
        Entrena un modelo individual con validación.

        Returns:
            (modelo_entrenado, métricas_validación)
        """
        model = build_model(model_name, self.config, horizon)

        # Preparar kwargs de fit según modelo
        fit_kwargs = {}
        if model_name in ["xgboost", "lightgbm"]:
            fit_kwargs = {
                "eval_set": [(X_val.values, y_val.values)],
                "sample_weight": sample_weight,
                "verbose": False,
            }
        elif model_name == "catboost":
            from catboost import Pool
            fit_kwargs = {
                "eval_set": (X_val.values, y_val.values),
                "sample_weight": sample_weight,
            }
        elif model_name == "random_forest":
            fit_kwargs = {"sample_weight": sample_weight}

        # Entrenar
        try:
            if model_name in ["xgboost", "lightgbm", "catboost"]:
                model.fit(X_train.values, y_train.values, **fit_kwargs)
            else:
                model.fit(X_train.values, y_train.values, **fit_kwargs)
        except TypeError:
            # Fallback sin eval_set si el modelo no lo soporta
            if "sample_weight" in fit_kwargs:
                model.fit(X_train.values, y_train.values, sample_weight=sample_weight)
            else:
                model.fit(X_train.values, y_train.values)

        # Evaluar en validación
        y_pred = model.predict(X_val.values)
        y_pred = np.clip(y_pred, 20.0, 120.0)  # límites físicos
        metrics = compute_regression_metrics(y_val.values, y_pred)

        return model, metrics

    def walk_forward_cv(
        self,
        model_name: str,
        df: pd.DataFrame,
        horizon: int,
        n_splits: int = 5,
    ) -> Dict[str, float]:
        """
        Validación Walk-Forward para un modelo y horizonte dado.

        Args:
            model_name: Nombre del modelo a evaluar.
            df: DataFrame completo con features y targets.
            horizon: Horizonte de predicción.
            n_splits: Número de folds.

        Returns:
            Métricas promedio de CV.
        """
        X, y, weights = self.prepare_Xy(df, horizon)

        tscv = TimeSeriesSplit(n_splits=n_splits)
        fold_metrics = []

        for fold, (train_idx, val_idx) in enumerate(tscv.split(X)):
            X_tr, X_vl = X.iloc[train_idx], X.iloc[val_idx]
            y_tr, y_vl = y.iloc[train_idx], y.iloc[val_idx]
            w_tr = weights[train_idx]

            _, metrics = self.train_single_model(
                model_name, X_tr, y_tr, X_vl, y_vl, w_tr, horizon
            )
            fold_metrics.append(metrics)
            logger.debug(
                f"  Fold {fold + 1}/{n_splits} [{model_name}|h={horizon}d]: "
                f"RMSE={metrics['rmse']:.3f}"
            )

        # Promediar métricas
        avg_metrics = {
            metric: float(np.mean([m[metric] for m in fold_metrics]))
            for metric in fold_metrics[0]
        }
        avg_metrics["std_rmse"] = float(
            np.std([m["rmse"] for m in fold_metrics])
        )
        return avg_metrics

    def train_all_models(
        self,
        df_train: pd.DataFrame,
        df_val: pd.DataFrame,
        df_test: pd.DataFrame,
    ) -> Dict[str, Any]:
        """
        Entrena todos los modelos configurados para todos los horizontes.

        Args:
            df_train: DataFrame de entrenamiento.
            df_val: DataFrame de validación.
            df_test: DataFrame de test.

        Returns:
            Diccionario con resultados completos.
        """
        enabled_models = self.model_cfg.get("enabled", ["xgboost", "lightgbm", "random_forest"])
        # Filtrar ensemble del entrenamiento individual
        base_models = [m for m in enabled_models if m != "ensemble"]

        logger.info(
            f"Iniciando entrenamiento — "
            f"Modelos: {base_models}, "
            f"Horizontes: {self.horizons}"
        )

        all_results = {}
        df_train_full = pd.concat([df_train, df_val])  # para entrenamiento final

        # ── 1. CV Walk-Forward ──
        logger.info("=" * 60)
        logger.info("FASE 1: Validación Walk-Forward")
        logger.info("=" * 60)

        for model_name in base_models:
            logger.info(f"\n[{model_name.upper()}]")
            self.cv_metrics[model_name] = {}
            self.trained_models[model_name] = {}

            for horizon in self.horizons:
                with Timer(f"{model_name} h={horizon}d CV"):
                    cv_metrics = self.walk_forward_cv(
                        model_name=model_name,
                        df=df_train,
                        horizon=horizon,
                        n_splits=self.train_cfg.get("n_splits", 5),
                    )
                self.cv_metrics[model_name][horizon] = cv_metrics
                logger.info(
                    f"  CV h={horizon}d: "
                    f"RMSE={cv_metrics['rmse']:.3f}±{cv_metrics.get('std_rmse', 0):.3f}, "
                    f"MAE={cv_metrics['mae']:.3f}, "
                    f"R²={cv_metrics['r2']:.3f}"
                )

        # ── 2. Entrenamiento Final ──
        logger.info("\n" + "=" * 60)
        logger.info("FASE 2: Entrenamiento Final (train+val)")
        logger.info("=" * 60)

        for model_name in base_models:
            self.trained_models[model_name] = {}
            self.test_metrics[model_name] = {}

            for horizon in self.horizons:
                X_train_full, y_train_full, w_train = self.prepare_Xy(df_train_full, horizon)
                X_val, y_val, _ = self.prepare_Xy(df_val, horizon)
                X_test, y_test, _ = self.prepare_Xy(df_test, horizon)

                with Timer(f"{model_name} h={horizon}d final"):
                    model, _ = self.train_single_model(
                        model_name,
                        X_train_full, y_train_full,
                        X_val, y_val,
                        w_train, horizon,
                    )

                # Métricas en test
                y_pred_test = np.clip(model.predict(X_test.values), 20.0, 120.0)
                test_met = compute_regression_metrics(
                    y_test.values, y_pred_test, f"{model_name}|test|h={horizon}d"
                )

                self.trained_models[model_name][horizon] = model
                self.test_metrics[model_name][horizon] = test_met

        # ── 3. Selección automática del mejor modelo ──
        logger.info("\n" + "=" * 60)
        logger.info("FASE 3: Selección del mejor modelo")
        logger.info("=" * 60)

        selection_metric = self.model_cfg.get("selection_metric", "rmse")
        model_scores = {}

        for model_name in base_models:
            # Promedio de la métrica seleccionada en todos los horizontes
            scores = [
                self.test_metrics[model_name][h].get(selection_metric, np.nan)
                for h in self.horizons
            ]
            model_scores[model_name] = float(np.nanmean(scores))

        # Mejor modelo: menor RMSE (o mayor R²)
        if selection_metric in ["rmse", "mae", "mape"]:
            self.best_model_name = min(model_scores, key=model_scores.get)
        else:  # r2: mayor es mejor
            self.best_model_name = max(model_scores, key=model_scores.get)

        logger.info(f"\nRanking de modelos ({selection_metric}):")
        for name, score in sorted(model_scores.items(), key=lambda x: x[1]):
            marker = " ← MEJOR" if name == self.best_model_name else ""
            logger.info(f"  {name}: {score:.4f}{marker}")

        # ── 4. Ensemble ──
        if "ensemble" in enabled_models:
            logger.info("\nConstruyendo ensemble ponderado...")
            # Usar horizonte 7d como referencia para pesos
            ref_horizon = 7 if 7 in self.horizons else self.horizons[0]
            rmse_scores = {
                name: self.test_metrics[name][ref_horizon]["rmse"]
                for name in base_models
            }
            ensemble_models = {
                name: self.trained_models[name][ref_horizon]
                for name in base_models
            }
            self.ensemble = WeightedEnsemble(ensemble_models)
            self.ensemble.update_weights_from_rmse(rmse_scores)

        # ── 5. Clasificador de estado del cultivo ──
        logger.info("\nEntrenando clasificador de irrigación...")
        X_cl, y_cl, _ = self.prepare_Xy(df_train_full, self.horizons[0])
        self.classifier = CropStateClassifier(self.config)
        self.classifier.fit_ml_classifier(X_cl.values, y_cl.values)

        # ── 6. Guardar resultados ──
        self._save_all_models()
        self._save_metrics()

        all_results = {
            "best_model": self.best_model_name,
            "model_scores": model_scores,
            "cv_metrics": self.cv_metrics,
            "test_metrics": self.test_metrics,
            "feature_names": self.feature_names_,
            "horizons": self.horizons,
        }

        logger.info(f"\n✅ Entrenamiento completado. Mejor modelo: {self.best_model_name}")
        return all_results

    def _save_all_models(self) -> None:
        """Guarda todos los modelos entrenados."""
        models_dir = self.output_dir
        ts = self.timestamp

        for model_name, horizon_models in self.trained_models.items():
            for horizon, model in horizon_models.items():
                path = models_dir / f"{model_name}_h{horizon}_{ts}.pkl"
                save_model(model, str(path))

        # Guardar ensemble
        if self.ensemble:
            save_model(self.ensemble, str(models_dir / f"ensemble_{ts}.pkl"))

        # Guardar clasificador
        if self.classifier:
            save_model(self.classifier, str(models_dir / f"classifier_{ts}.pkl"))

        # Guardar feature names
        if self.feature_names_:
            save_json(
                {"feature_names": self.feature_names_},
                str(models_dir / f"feature_names_{ts}.json"),
            )

        logger.info(f"Modelos guardados en: {models_dir}")

    def _save_metrics(self) -> None:
        """Guarda todas las métricas en JSON."""
        metrics_data = {
            "timestamp": self.timestamp,
            "best_model": self.best_model_name,
            "horizons": self.horizons,
            "cv_metrics": {
                model: {str(h): m for h, m in horizons.items()}
                for model, horizons in self.cv_metrics.items()
            },
            "test_metrics": {
                model: {str(h): m for h, m in horizons.items()}
                for model, horizons in self.test_metrics.items()
            },
        }
        out_path = Path(self.config["paths"]["outputs"]) / f"metrics_{self.timestamp}.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        save_json(metrics_data, str(out_path))
        logger.info(f"Métricas guardadas: {out_path}")

    def get_best_model(self, horizon: int) -> Any:
        """Retorna el mejor modelo para un horizonte dado."""
        if self.best_model_name is None:
            raise RuntimeError("Entrena primero con train_all_models()")
        return self.trained_models[self.best_model_name][horizon]

    def predict_all_horizons(
        self,
        X: np.ndarray,
        use_ensemble: bool = False,
    ) -> Dict[int, np.ndarray]:
        """
        Genera predicciones para todos los horizontes con el mejor modelo.

        Args:
            X: Features de entrada.
            use_ensemble: Si True, usa el ensemble.

        Returns:
            Diccionario {horizonte: predicciones}.
        """
        predictions = {}

        for horizon in self.horizons:
            if use_ensemble and self.ensemble is not None:
                pred = self.ensemble.predict(X)
            else:
                model = self.get_best_model(horizon)
                pred = model.predict(X)

            predictions[horizon] = np.clip(pred, 20.0, 120.0)

        return predictions


if __name__ == "__main__":
    from src.utils.logger import setup_logger
    setup_logger()

    logger.info("Test del trainer — usando datos sintéticos...")
    logger.info("Ejecuta train.py para el pipeline completo.")
