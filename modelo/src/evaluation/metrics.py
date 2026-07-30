"""
evaluation/metrics.py
Evaluación completa de modelos: métricas de regresión y clasificación,
análisis por horizonte, SHAP, e importancia de features.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd
from loguru import logger
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    r2_score,
)

from src.utils.helpers import load_config, save_json


# ─────────────────────────────────────────────────────────────
# MÉTRICAS DE REGRESIÓN
# ─────────────────────────────────────────────────────────────

def regression_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    label: str = "",
    drought_threshold: float = 55.0,
) -> Dict[str, float]:
    """
    Calcula métricas completas de regresión con análisis de eventos extremos.

    Args:
        y_true: Valores reales.
        y_pred: Valores predichos.
        label: Etiqueta para logging.
        drought_threshold: Umbral para análisis de sequía.

    Returns:
        Diccionario con todas las métricas.
    """
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)

    # Eliminar NaN
    mask = ~(np.isnan(y_true) | np.isnan(y_pred))
    yt, yp = y_true[mask], y_pred[mask]

    if len(yt) == 0:
        return {m: np.nan for m in ["mae", "rmse", "r2", "mape"]}

    mae = float(mean_absolute_error(yt, yp))
    rmse = float(np.sqrt(mean_squared_error(yt, yp)))
    r2 = float(r2_score(yt, yp))

    nz = yt != 0
    mape = float(np.mean(np.abs((yt[nz] - yp[nz]) / yt[nz])) * 100) if nz.any() else np.nan

    # Métricas específicas para eventos extremos (sequía)
    drought_mask = yt <= drought_threshold
    drought_metrics = {}
    if drought_mask.sum() > 0:
        drought_metrics = {
            "drought_mae": float(mean_absolute_error(yt[drought_mask], yp[drought_mask])),
            "drought_rmse": float(np.sqrt(mean_squared_error(yt[drought_mask], yp[drought_mask]))),
            "drought_n_samples": int(drought_mask.sum()),
        }

    # Sesgo (bias)
    bias = float(np.mean(yp - yt))

    metrics = {
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "r2": round(r2, 4),
        "mape": round(mape, 4) if not np.isnan(mape) else np.nan,
        "bias": round(bias, 4),
        "n_samples": int(len(yt)),
        **{k: round(v, 4) if isinstance(v, float) else v for k, v in drought_metrics.items()},
    }

    if label:
        logger.info(
            f"Métricas [{label}]: MAE={mae:.3f}mm | RMSE={rmse:.3f}mm | "
            f"R²={r2:.3f} | MAPE={mape:.1f}% | bias={bias:+.3f}mm"
        )
        if drought_metrics:
            logger.info(
                f"  Sequía (<{drought_threshold}mm, n={drought_metrics['drought_n_samples']}): "
                f"MAE={drought_metrics['drought_mae']:.3f}mm"
            )

    return metrics


def metrics_by_horizon(
    y_true_dict: Dict[int, np.ndarray],
    y_pred_dict: Dict[int, np.ndarray],
    model_name: str = "",
) -> Dict[int, Dict[str, float]]:
    """
    Calcula métricas para cada horizonte de predicción.

    Args:
        y_true_dict: {horizonte: array de valores reales}.
        y_pred_dict: {horizonte: array de predicciones}.
        model_name: Nombre del modelo para logging.

    Returns:
        Diccionario {horizonte: métricas}.
    """
    results = {}
    logger.info(f"Métricas por horizonte [{model_name}]:")

    for h in sorted(y_true_dict.keys()):
        if h in y_pred_dict:
            label = f"{model_name}|h={h}d" if model_name else f"h={h}d"
            results[h] = regression_metrics(
                y_true_dict[h], y_pred_dict[h], label=label
            )

    return results


# ─────────────────────────────────────────────────────────────
# MÉTRICAS DE CLASIFICACIÓN
# ─────────────────────────────────────────────────────────────

def classification_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    class_names: Optional[List[str]] = None,
    label: str = "",
) -> Dict[str, Any]:
    """
    Calcula métricas completas de clasificación.

    Args:
        y_true: Clases reales.
        y_pred: Clases predichas.
        class_names: Nombres de las clases.
        label: Etiqueta para logging.

    Returns:
        Diccionario con métricas y matriz de confusión.
    """
    y_true = np.asarray(y_true, dtype=int)
    y_pred = np.asarray(y_pred, dtype=int)

    if class_names is None:
        class_names = [str(c) for c in sorted(np.unique(np.concatenate([y_true, y_pred])))]

    acc = float(accuracy_score(y_true, y_pred))
    f1_macro = float(f1_score(y_true, y_pred, average="macro", zero_division=0))
    f1_weighted = float(f1_score(y_true, y_pred, average="weighted", zero_division=0))
    conf_matrix = confusion_matrix(y_true, y_pred).tolist()
    report = classification_report(
        y_true, y_pred,
        target_names=class_names,
        zero_division=0,
        output_dict=True,
    )

    metrics = {
        "accuracy": round(acc, 4),
        "f1_macro": round(f1_macro, 4),
        "f1_weighted": round(f1_weighted, 4),
        "confusion_matrix": conf_matrix,
        "classification_report": report,
        "n_samples": int(len(y_true)),
    }

    if label:
        logger.info(
            f"Clasificación [{label}]: "
            f"Accuracy={acc:.3f} | F1-macro={f1_macro:.3f}"
        )

    return metrics


# ─────────────────────────────────────────────────────────────
# SHAP Y EXPLICABILIDAD
# ─────────────────────────────────────────────────────────────

class ModelExplainer:
    """
    Genera explicaciones SHAP para los modelos entrenados.
    Soporta XGBoost, LightGBM, CatBoost y Random Forest.
    """

    def __init__(
        self,
        model: Any,
        feature_names: List[str],
        model_type: str = "tree",
        output_dir: str = "outputs/figures",
    ):
        self.model = model
        self.feature_names = feature_names
        self.model_type = model_type
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.explainer = None
        self.shap_values = None

    def fit(self, X: np.ndarray, n_samples: int = 1000) -> "ModelExplainer":
        """
        Inicializa el explicador SHAP.

        Args:
            X: Datos para calcular SHAP (muestra representativa).
            n_samples: Máximo de muestras a usar.
        """
        try:
            import shap

            # Muestra representativa para velocidad
            n = min(n_samples, len(X))
            X_sample = X[:n] if isinstance(X, np.ndarray) else X.values[:n]

            # TreeExplainer para modelos de árbol (más rápido)
            self.explainer = shap.TreeExplainer(self.model)
            self.shap_values = self.explainer.shap_values(X_sample)

            logger.info(
                f"SHAP explainer inicializado: "
                f"{X_sample.shape[0]} muestras, "
                f"{X_sample.shape[1]} features"
            )
        except ImportError:
            logger.warning("SHAP no disponible. Instala con: pip install shap")
        except Exception as e:
            logger.warning(f"Error inicializando SHAP: {e}")

        return self

    def get_feature_importance(self, top_n: int = 30) -> pd.DataFrame:
        """
        Calcula la importancia de features por SHAP.

        Args:
            top_n: Número de top features a retornar.

        Returns:
            DataFrame con importancia media |SHAP| por feature.
        """
        if self.shap_values is None:
            return self._fallback_feature_importance(top_n)

        mean_abs_shap = np.abs(self.shap_values).mean(axis=0)
        df_imp = pd.DataFrame({
            "feature": self.feature_names[:len(mean_abs_shap)],
            "importance": mean_abs_shap,
        }).sort_values("importance", ascending=False)

        return df_imp.head(top_n).reset_index(drop=True)

    def _fallback_feature_importance(self, top_n: int = 30) -> pd.DataFrame:
        """Importancia de features nativa del modelo (fallback si SHAP falla)."""
        try:
            if hasattr(self.model, "feature_importances_"):
                imp = self.model.feature_importances_
            elif hasattr(self.model, "get_feature_importance"):
                imp = self.model.get_feature_importance()
            else:
                return pd.DataFrame({"feature": [], "importance": []})

            n = min(len(imp), len(self.feature_names))
            df_imp = pd.DataFrame({
                "feature": self.feature_names[:n],
                "importance": imp[:n],
            }).sort_values("importance", ascending=False)
            return df_imp.head(top_n).reset_index(drop=True)

        except Exception as e:
            logger.warning(f"No se pudo calcular importancia de features: {e}")
            return pd.DataFrame({"feature": [], "importance": []})

    def plot_summary(
        self,
        X: np.ndarray,
        save_path: Optional[str] = None,
        title: str = "SHAP Feature Importance",
    ) -> None:
        """Genera y guarda el gráfico de resumen SHAP."""
        try:
            import shap
            import matplotlib.pyplot as plt

            if self.shap_values is None:
                logger.warning("SHAP values no calculados. Llama a fit() primero.")
                return

            n = min(len(X), len(self.shap_values))
            X_plot = X[:n] if isinstance(X, np.ndarray) else X.values[:n]

            fig, ax = plt.subplots(figsize=(12, 8))
            shap.summary_plot(
                self.shap_values[:n],
                X_plot,
                feature_names=self.feature_names[:X_plot.shape[1]],
                show=False,
                max_display=20,
            )
            plt.title(title)
            plt.tight_layout()

            if save_path is None:
                save_path = str(self.output_dir / "shap_summary.png")

            plt.savefig(save_path, dpi=150, bbox_inches="tight")
            plt.close()
            logger.info(f"SHAP summary guardado: {save_path}")

        except Exception as e:
            logger.warning(f"Error generando SHAP plot: {e}")


# ─────────────────────────────────────────────────────────────
# EVALUADOR COMPLETO
# ─────────────────────────────────────────────────────────────

class ModelEvaluator:
    """
    Evaluador completo que genera todas las métricas y reportes.
    """

    def __init__(
        self,
        config: Optional[Dict] = None,
        output_dir: str = "outputs",
    ):
        self.config = config or load_config()
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.drought_threshold = self.config["training"].get("drought_threshold", 55.0)

    def evaluate_model(
        self,
        model: Any,
        X_test: np.ndarray,
        y_test_by_horizon: Dict[int, np.ndarray],
        feature_names: List[str],
        model_name: str = "model",
        compute_shap: bool = True,
    ) -> Dict[str, Any]:
        """
        Evaluación completa de un modelo.

        Args:
            model: Modelo entrenado.
            X_test: Features de test.
            y_test_by_horizon: {horizonte: y_true}.
            feature_names: Nombres de features.
            model_name: Nombre del modelo.
            compute_shap: Si calcular SHAP.

        Returns:
            Diccionario con todas las métricas.
        """
        results = {"model_name": model_name}

        # ── Predicciones por horizonte ──
        # Nota: asumimos que el mismo modelo se usa para todos los horizontes
        # (en la práctica se entrena uno por horizonte)
        y_pred = model.predict(X_test)
        y_pred = np.clip(y_pred, 20.0, 120.0)

        results["predictions"] = y_pred.tolist()

        # ── Métricas por horizonte (usando el mismo modelo como proxy) ──
        if y_test_by_horizon:
            horizon_results = {}
            for h, y_true in y_test_by_horizon.items():
                if len(y_true) == len(y_pred):
                    met = regression_metrics(
                        y_true, y_pred,
                        label=f"{model_name}|h={h}d",
                        drought_threshold=self.drought_threshold,
                    )
                    horizon_results[h] = met
            results["metrics_by_horizon"] = horizon_results

        # ── SHAP ──
        if compute_shap and len(feature_names) > 0:
            try:
                explainer = ModelExplainer(
                    model=model,
                    feature_names=feature_names,
                    output_dir=str(self.output_dir / "figures"),
                )
                n_shap = min(500, len(X_test))
                explainer.fit(X_test[:n_shap])

                importance_df = explainer.get_feature_importance(top_n=30)
                results["feature_importance"] = importance_df.to_dict("records")

                # Guardar plot
                explainer.plot_summary(
                    X_test[:n_shap],
                    save_path=str(self.output_dir / "figures" / f"shap_{model_name}.png"),
                    title=f"SHAP - {model_name}",
                )

            except Exception as e:
                logger.warning(f"SHAP falló para {model_name}: {e}")

        # ── Guardar métricas ──
        save_json(
            results,
            str(self.output_dir / f"evaluation_{model_name}.json"),
        )

        return results

    def compare_models(
        self,
        test_metrics: Dict[str, Dict[int, Dict]],
        selection_metric: str = "rmse",
    ) -> pd.DataFrame:
        """
        Genera tabla comparativa de todos los modelos.

        Args:
            test_metrics: {modelo: {horizonte: métricas}}.
            selection_metric: Métrica para ranking.

        Returns:
            DataFrame comparativo ordenado.
        """
        rows = []
        for model_name, horizon_metrics in test_metrics.items():
            for horizon, metrics in horizon_metrics.items():
                row = {
                    "model": model_name,
                    "horizon": horizon,
                    **metrics,
                }
                rows.append(row)

        if not rows:
            return pd.DataFrame()

        df = pd.DataFrame(rows)

        # Ranking por métrica de selección
        ascending = selection_metric in ["rmse", "mae", "mape"]
        df = df.sort_values(
            ["horizon", selection_metric], ascending=[True, ascending]
        )

        # Guardar comparativa
        save_path = self.output_dir / "model_comparison.csv"
        df.to_csv(save_path, index=False)
        logger.info(f"Comparativa de modelos guardada: {save_path}")

        return df

    def generate_report(
        self,
        results: Dict[str, Any],
        timestamp: str = "",
    ) -> str:
        """
        Genera un reporte de texto del entrenamiento y evaluación.

        Returns:
            Ruta al reporte generado.
        """
        from datetime import datetime

        report_lines = [
            "=" * 70,
            "REPORTE DE EVALUACIÓN — MODELO DE HUMEDAD DEL SUELO",
            "=" * 70,
            f"Fecha: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"Timestamp: {timestamp}",
            "",
        ]

        # Mejor modelo
        if "best_model" in results:
            report_lines += [
                f"MEJOR MODELO: {results['best_model'].upper()}",
                "",
            ]

        # Métricas de test por modelo y horizonte
        if "test_metrics" in results:
            report_lines.append("MÉTRICAS EN TEST POR HORIZONTE:")
            report_lines.append("-" * 50)

            for model_name, horizon_metrics in results["test_metrics"].items():
                report_lines.append(f"\n  {model_name.upper()}:")
                for h, met in sorted(horizon_metrics.items()):
                    report_lines.append(
                        f"    h={h:2d}d: "
                        f"MAE={met['mae']:.3f}mm  "
                        f"RMSE={met['rmse']:.3f}mm  "
                        f"R²={met['r2']:.3f}  "
                        f"MAPE={met.get('mape', 'N/A')}%"
                    )

        # Top features
        if "feature_importance" in results:
            report_lines.append("\nTOP 10 FEATURES MÁS IMPORTANTES:")
            report_lines.append("-" * 50)
            for i, feat in enumerate(results["feature_importance"][:10], 1):
                report_lines.append(
                    f"  {i:2d}. {feat['feature']}: {feat['importance']:.4f}"
                )

        report_lines.append("\n" + "=" * 70)
        report_text = "\n".join(report_lines)

        # Guardar
        reports_dir = self.output_dir / "reports"
        reports_dir.mkdir(exist_ok=True)
        report_path = reports_dir / f"evaluation_report_{timestamp}.txt"
        report_path.write_text(report_text, encoding="utf-8")
        logger.info(f"Reporte guardado: {report_path}")

        print(report_text)
        return str(report_path)


if __name__ == "__main__":
    from src.utils.logger import setup_logger
    setup_logger()

    # Test métricas básicas
    y_true = np.random.normal(60, 15, 100).clip(25, 100)
    y_pred = y_true + np.random.normal(0, 5, 100)

    metrics = regression_metrics(y_true, y_pred, label="test", drought_threshold=55.0)
    print("Métricas de regresión:", metrics)

    # Test clasificación
    y_cls_true = np.random.randint(0, 4, 100)
    y_cls_pred = np.random.randint(0, 4, 100)
    cls_metrics = classification_metrics(
        y_cls_true, y_cls_pred,
        class_names=["ahorro", "equilibrio", "normal", "intensivo"],
        label="irrigación",
    )
    print(f"\nClasificación — Accuracy: {cls_metrics['accuracy']:.3f}, F1: {cls_metrics['f1_macro']:.3f}")
