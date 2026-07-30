"""
train.py
Pipeline completo de entrenamiento del modelo de predicción
de humedad del suelo y recomendación de riego.

Uso:
    python train.py --data data/raw/dataset.csv
    python train.py --data data/raw/dataset.csv --generate-synthetic
    python train.py --data data/raw/dataset.csv --no-shap --no-plots
"""
from __future__ import annotations

import argparse
import sys
import json
from pathlib import Path

# ── Garantizar que la raíz del proyecto está en sys.path ──
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import numpy as np
import pandas as pd

# ── Módulos del proyecto ──
from src.utils.logger import setup_logger
from src.utils.helpers import (
    Timer,
    ensure_dirs,
    get_timestamp,
    load_config,
    save_json,
    save_model,
    compute_sample_weights,
    hash_dataframe,
)
from src.preprocessing.data_loader import DataLoader, generate_synthetic_dataset
from src.preprocessing.cleaner import DataCleaner, analyze_distribution
from src.feature_engineering.temporal_features import TemporalFeatureEngineer
from src.feature_engineering.derived_features import DerivedFeatureEngineer
from src.training.trainer import ModelTrainer, compute_regression_metrics
from src.training.models import CropStateClassifier
from src.evaluation.metrics import (
    ModelEvaluator,
    regression_metrics,
    classification_metrics,
    ModelExplainer,
)
from src.evaluation.visualizer import Visualizer
from src.esp32.esp32_module import save_firmware_example


# ─────────────────────────────────────────────────────────────
# PIPELINE PRINCIPAL
# ─────────────────────────────────────────────────────────────

def run_training_pipeline(
    data_path: str,
    config_path: str = "config/config.yaml",
    generate_synthetic: bool = False,
    compute_shap: bool = True,
    generate_plots: bool = True,
    n_synthetic_years: int = 40,
) -> dict:
    """
    Ejecuta el pipeline completo de entrenamiento.

    Args:
        data_path:          Ruta al CSV de datos históricos.
        config_path:        Ruta al config YAML.
        generate_synthetic: Si True genera datos sintéticos (para pruebas).
        compute_shap:       Si calcular SHAP (puede ser lento con muchos features).
        generate_plots:     Si generar todas las gráficas.
        n_synthetic_years:  Años de datos sintéticos si generate_synthetic=True.

    Returns:
        Diccionario con resultados y rutas de archivos generados.
    """
    # ── 0. Setup ──────────────────────────────────────────────
    config   = load_config(config_path)
    ts       = get_timestamp()
    seed     = config["project"].get("seed", 42)
    np.random.seed(seed)

    # Directorios
    paths_cfg = config["paths"]
    dirs = [
        paths_cfg["data_raw"],
        paths_cfg["data_processed"],
        paths_cfg["models"],
        paths_cfg["outputs"],
        paths_cfg["logs"],
        paths_cfg["reports"],
        paths_cfg["figures"],
    ]
    ensure_dirs(dirs)

    logger = setup_logger(
        log_dir=paths_cfg["logs"],
        level=config["logging"]["level"],
    )
    from loguru import logger as log

    log.info("=" * 65)
    log.info("  PIPELINE DE ENTRENAMIENTO — PREDICCIÓN DE HUMEDAD DEL SUELO")
    log.info("=" * 65)
    log.info(f"Timestamp: {ts}")
    log.info(f"Proyecto:  {config['project']['name']} v{config['project']['version']}")
    log.info(f"Semilla:   {seed}")

    results = {"timestamp": ts, "files_generated": []}

    # ─────────────────────────────────────────────────────────
    # PASO 1: DATOS
    # ─────────────────────────────────────────────────────────
    with Timer("PASO 1 — Carga de datos"):
        log.info("\n" + "─" * 55)
        log.info("PASO 1: CARGA Y VALIDACIÓN DE DATOS")
        log.info("─" * 55)

        if generate_synthetic:
            log.info(f"Generando dataset sintético ({n_synthetic_years} años)...")
            df_raw = generate_synthetic_dataset(
                n_years=n_synthetic_years,
                start_year=1985,
                seed=seed,
                save_path=data_path,
            )
            log.info(f"Dataset sintético: {len(df_raw)} observaciones → {data_path}")

        loader = DataLoader(config)
        df     = loader.load(data_path)
        desc   = loader.describe_dataset(df)

        results["dataset"] = {
            "path":          data_path,
            "hash":          hash_dataframe(df),
            "n_observations": desc["date_range"]["n_observations"],
            "date_range":    desc["date_range"],
            "target_stats":  desc["target_stats"],
        }
        log.info(
            f"Dataset cargado: {desc['date_range']['n_observations']} obs | "
            f"{desc['date_range']['start'][:10]} → {desc['date_range']['end'][:10]}"
        )

        # Análisis de distribuciones (informa las transformaciones)
        log.info("\nAnalizando distribuciones...")
        dist_analysis = analyze_distribution(df)
        save_json(
            dist_analysis,
            f"{paths_cfg['outputs']}/distribution_analysis_{ts}.json",
        )
        results["files_generated"].append(
            f"{paths_cfg['outputs']}/distribution_analysis_{ts}.json"
        )

    # ─────────────────────────────────────────────────────────
    # PASO 2: SPLIT TEMPORAL
    # ─────────────────────────────────────────────────────────
    with Timer("PASO 2 — Split temporal"):
        log.info("\n" + "─" * 55)
        log.info("PASO 2: SPLIT TEMPORAL (sin data leakage)")
        log.info("─" * 55)

        train_cfg = config["training"]
        df_train, df_val, df_test = loader.get_temporal_split(
            df,
            test_days=train_cfg.get("test_size_days",       365),
            val_days=train_cfg.get("validation_size_days",  180),
        )
        log.info(
            f"Split: Train={len(df_train)} | Val={len(df_val)} | Test={len(df_test)}"
        )
        results["split"] = {
            "train_size": len(df_train),
            "val_size":   len(df_val),
            "test_size":  len(df_test),
        }

    # ─────────────────────────────────────────────────────────
    # PASO 3: LIMPIEZA DE DATOS
    # ─────────────────────────────────────────────────────────
    with Timer("PASO 3 — Limpieza de datos"):
        log.info("\n" + "─" * 55)
        log.info("PASO 3: LIMPIEZA Y PREPROCESAMIENTO")
        log.info("─" * 55)
        log.info("Ajustando DataCleaner sobre datos de train...")

        cleaner = DataCleaner(config)
        df_train_clean = cleaner.fit_transform(df_train)
        df_val_clean   = cleaner.transform(df_val)
        df_test_clean  = cleaner.transform(df_test)

        transform_summary = cleaner.get_transform_summary()
        log.info(f"Transformaciones: {transform_summary}")

        # Guardar cleaner
        cleaner_path = f"{paths_cfg['models']}/cleaner_{ts}.pkl"
        cleaner.save(cleaner_path)
        results["files_generated"].append(cleaner_path)
        log.info(f"DataCleaner guardado: {cleaner_path}")

        # Guardar datos procesados
        proc_path = f"{paths_cfg['data_processed']}/train_clean_{ts}.parquet"
        df_train_clean.to_parquet(proc_path, index=True)
        results["files_generated"].append(proc_path)

    # ─────────────────────────────────────────────────────────
    # PASO 4: FEATURES DERIVADAS FÍSICAS
    # ─────────────────────────────────────────────────────────
    with Timer("PASO 4 — Features derivadas"):
        log.info("\n" + "─" * 55)
        log.info("PASO 4: FEATURES FÍSICAS DERIVADAS")
        log.info("─" * 55)
        log.info("Calculando ET0, índice de sequía, balance hídrico...")

        derived = DerivedFeatureEngineer(config)
        df_train_derived = derived.fit_transform(df_train_clean)
        df_val_derived   = derived.transform(df_val_clean)
        df_test_derived  = derived.transform(df_test_clean)

        n_derived = len(df_train_derived.columns) - len(df_train_clean.columns)
        log.info(f"Features físicas agregadas: +{n_derived} columnas")

    # ─────────────────────────────────────────────────────────
    # PASO 5: INGENIERÍA DE FEATURES TEMPORALES
    # ─────────────────────────────────────────────────────────
    with Timer("PASO 5 — Feature engineering temporal"):
        log.info("\n" + "─" * 55)
        log.info("PASO 5: INGENIERÍA DE FEATURES TEMPORALES")
        log.info("─" * 55)
        log.info("Generando lags, rolling windows, acumulados, features cíclicas...")

        feat_eng = TemporalFeatureEngineer(config)

        # Entrenar sobre el train completo para crear targets y features
        df_train_full_clean  = cleaner.transform(df_train.pipe(
            lambda x: x  # ya limpiado, volver a aplicar para conservar target
        ))
        df_train_full_clean  = derived.transform(df_train_full_clean)

        df_train_fe = feat_eng.fit_transform(df_train_derived, create_targets=True)
        df_val_fe   = feat_eng.transform(df_val_derived,   create_targets=True)
        df_test_fe  = feat_eng.transform(df_test_derived,  create_targets=True)

        # Para el walk-forward usamos el split de train
        df_train_all_fe = feat_eng.fit_transform(
            pd.concat([df_train_derived, df_val_derived]).sort_index(),
            create_targets=True,
        )

        feature_list = feat_eng.get_feature_names(exclude_targets=True)
        target_list  = feat_eng.get_target_columns()

        log.info(f"Features totales: {len(feature_list)}")
        log.info(f"Targets: {target_list}")

        # Guardar lista de features
        feat_names_path = f"{paths_cfg['models']}/feature_names_{ts}.json"
        save_json({"feature_names": feature_list}, feat_names_path)
        results["files_generated"].append(feat_names_path)
        results["n_features"] = len(feature_list)

    # ─────────────────────────────────────────────────────────
    # PASO 6: MANEJO DE NAN (GENERADOS POR LAGS)
    # ─────────────────────────────────────────────────────────
    with Timer("PASO 6 — Manejo de NaN"):
        log.info("\n" + "─" * 55)
        log.info("PASO 6: MANEJO DE NaN GENERADOS POR LAGS/ROLLING")
        log.info("─" * 55)

        horizons = config["forecasting"]["horizons"]

        # Resumen de NaN antes de eliminar
        for df_name, df_fe in [("train", df_train_fe), ("val", df_val_fe), ("test", df_test_fe)]:
            n_nan_features = df_fe[feature_list].isnull().any(axis=1).sum()
            n_nan_target   = sum(
                df_fe[f"target_h{h}"].isnull().sum()
                for h in horizons if f"target_h{h}" in df_fe.columns
            )
            log.info(
                f"NaN en {df_name}: "
                f"{n_nan_features} filas con NaN en features, "
                f"{n_nan_target} NaN en targets"
            )

        # Los NaN de features se rellenarán en el trainer con forward fill
        # Los NaN de targets se eliminan al preparar X/y
        log.info(
            "Los NaN iniciales de features (por lags) se rellenan en el "
            "trainer. Los NaN de targets se excluyen por horizonte."
        )

    # ─────────────────────────────────────────────────────────
    # PASO 7: VISUALIZACIONES EDA
    # ─────────────────────────────────────────────────────────
    if generate_plots:
        with Timer("PASO 7 — Visualizaciones EDA"):
            log.info("\n" + "─" * 55)
            log.info("PASO 7: ANÁLISIS EXPLORATORIO — GRÁFICAS")
            log.info("─" * 55)

            viz = Visualizer(
                output_dir=paths_cfg["figures"],
                drought_threshold=train_cfg.get("drought_threshold", 55.0),
            )
            eda_plots = viz.plot_all_eda(
                df,
                target_col=config["data"]["target_column"],
            )
            results["files_generated"].extend(eda_plots)
            log.info(f"Gráficas EDA generadas: {len(eda_plots)}")
    else:
        viz = Visualizer(output_dir=paths_cfg["figures"])

    # ─────────────────────────────────────────────────────────
    # PASO 8: ENTRENAMIENTO
    # ─────────────────────────────────────────────────────────
    with Timer("PASO 8 — Entrenamiento de modelos"):
        log.info("\n" + "─" * 55)
        log.info("PASO 8: ENTRENAMIENTO — WALK-FORWARD VALIDATION")
        log.info("─" * 55)
        enabled = config["models"].get("enabled", [])
        log.info(f"Modelos: {enabled}")
        log.info(f"Horizontes: {horizons} días")
        log.info(f"Splits Walk-Forward: {train_cfg.get('n_splits', 5)}")

        trainer = ModelTrainer(
            config=config,
            output_dir=paths_cfg["models"],
        )
        trainer.timestamp = ts

        training_results = trainer.train_all_models(
            df_train=df_train_fe,
            df_val=df_val_fe,
            df_test=df_test_fe,
        )

        results["best_model"]    = training_results["best_model"]
        results["model_scores"]  = training_results["model_scores"]
        results["cv_metrics"]    = training_results["cv_metrics"]
        results["test_metrics"]  = training_results["test_metrics"]

    # ─────────────────────────────────────────────────────────
    # PASO 9: EVALUACIÓN COMPLETA + SHAP
    # ─────────────────────────────────────────────────────────
    with Timer("PASO 9 — Evaluación y SHAP"):
        log.info("\n" + "─" * 55)
        log.info("PASO 9: EVALUACIÓN COMPLETA Y EXPLICABILIDAD")
        log.info("─" * 55)

        evaluator = ModelEvaluator(config, paths_cfg["outputs"])
        importance_df = None

        # Evaluar el mejor modelo con SHAP
        best_name    = training_results["best_model"]
        ref_horizon  = 7 if 7 in horizons else horizons[0]

        try:
            best_model = trainer.get_best_model(ref_horizon)

            # Preparar X, y de test para evaluación
            X_test_raw, y_test_raw, _ = trainer.prepare_Xy(df_test_fe, ref_horizon)
            X_test_arr = X_test_raw.fillna(0).values

            # Alinear features con el modelo
            feat_names_model = trainer.feature_names_ or feature_list
            y_test_by_horizon = {}
            for h in horizons:
                try:
                    _, y_h, _ = trainer.prepare_Xy(df_test_fe, h)
                    y_test_by_horizon[h] = y_h.values
                except Exception:
                    pass

            eval_result = evaluator.evaluate_model(
                model=best_model,
                X_test=X_test_arr,
                y_test_by_horizon=y_test_by_horizon,
                feature_names=feat_names_model,
                model_name=best_name,
                compute_shap=compute_shap,
            )

            if "feature_importance" in eval_result:
                import pandas as pd_local
                importance_df = pd_local.DataFrame(eval_result["feature_importance"])
                log.info(f"Top 5 features (SHAP):")
                for _, row in importance_df.head(5).iterrows():
                    log.info(f"  {row['feature']}: {row['importance']:.4f}")

            results["evaluation"] = {
                k: v for k, v in eval_result.items()
                if k not in ["predictions"]
            }

        except Exception as e:
            log.warning(f"Evaluación con SHAP falló: {e}")

        # Tabla comparativa de todos los modelos
        comparison_df = evaluator.compare_models(
            training_results["test_metrics"],
            selection_metric=config["models"].get("selection_metric", "rmse"),
        )
        if not comparison_df.empty:
            comp_path = f"{paths_cfg['outputs']}/model_comparison_{ts}.csv"
            comparison_df.to_csv(comp_path, index=False)
            results["files_generated"].append(comp_path)
            log.info(f"Tabla comparativa guardada: {comp_path}")

    # ─────────────────────────────────────────────────────────
    # PASO 10: GRÁFICAS DE ENTRENAMIENTO
    # ─────────────────────────────────────────────────────────
    if generate_plots:
        with Timer("PASO 10 — Gráficas de entrenamiento"):
            log.info("\n" + "─" * 55)
            log.info("PASO 10: GENERANDO GRÁFICAS DE EVALUACIÓN")
            log.info("─" * 55)

            training_plots = viz.plot_all_training(
                cv_metrics=training_results["cv_metrics"],
                test_metrics=training_results["test_metrics"],
                importance_df=importance_df,
                best_model_name=best_name,
            )
            results["files_generated"].extend(training_plots)

            # Gráfica predicción vs realidad para el mejor modelo
            try:
                X_test_arr_plot, y_test_plot, _ = trainer.prepare_Xy(df_test_fe, ref_horizon)
                y_pred_plot = trainer.get_best_model(ref_horizon).predict(
                    X_test_arr_plot.fillna(0).values
                )
                y_pred_plot = np.clip(y_pred_plot, 20.0, 120.0)

                plot_path = viz.plot_predictions(
                    dates=X_test_arr_plot.index,
                    y_true=y_test_plot.values,
                    y_pred=y_pred_plot,
                    horizon=ref_horizon,
                    model_name=best_name,
                )
                if plot_path:
                    results["files_generated"].append(plot_path)
            except Exception as e:
                log.warning(f"Gráfica predicción vs real falló: {e}")

            viz.summary()

    # ─────────────────────────────────────────────────────────
    # PASO 11: GUARDAR PREDICCIONES EN TEST
    # ─────────────────────────────────────────────────────────
    with Timer("PASO 11 — Guardar predicciones"):
        log.info("\n" + "─" * 55)
        log.info("PASO 11: GUARDANDO PREDICCIONES EN TEST")
        log.info("─" * 55)

        preds_rows = []
        for h in horizons:
            try:
                X_h, y_h, _ = trainer.prepare_Xy(df_test_fe, h)
                model_h = trainer.get_best_model(h)
                y_pred_h = np.clip(model_h.predict(X_h.fillna(0).values), 20.0, 120.0)

                for idx, (real, pred) in enumerate(zip(y_h.values, y_pred_h)):
                    preds_rows.append({
                        "date":    X_h.index[idx].isoformat() if idx < len(X_h.index) else "",
                        "horizon": h,
                        "model":   best_name,
                        "y_true":  round(float(real), 3),
                        "y_pred":  round(float(pred), 3),
                        "error":   round(float(pred - real), 3),
                    })
            except Exception as e:
                log.warning(f"No se pudieron guardar predicciones h={h}d: {e}")

        if preds_rows:
            preds_df  = pd.DataFrame(preds_rows)
            preds_path = f"{paths_cfg['outputs']}/test_predictions_{ts}.csv"
            preds_df.to_csv(preds_path, index=False)
            results["files_generated"].append(preds_path)
            log.info(f"Predicciones guardadas: {preds_path} ({len(preds_rows)} filas)")

    # ─────────────────────────────────────────────────────────
    # PASO 12: CLASIFICACIÓN DE IRRIGACIÓN
    # ─────────────────────────────────────────────────────────
    with Timer("PASO 12 — Evaluación clasificación"):
        log.info("\n" + "─" * 55)
        log.info("PASO 12: EVALUACIÓN DE CLASIFICACIÓN DE RIEGO")
        log.info("─" * 55)

        try:
            if trainer.classifier is not None:
                clf = trainer.classifier
                X_cls, y_hum, _ = trainer.prepare_Xy(df_test_fe, ref_horizon)
                y_cls_true = clf.humidity_to_class(y_hum.values)
                y_cls_pred = clf.predict_irrigation_class(
                    np.clip(
                        trainer.get_best_model(ref_horizon).predict(X_cls.fillna(0).values),
                        20.0, 120.0,
                    )
                )
                cls_metrics = classification_metrics(
                    y_cls_true, y_cls_pred,
                    class_names=["ahorro", "equilibrio", "normal", "intensivo"],
                    label="irrigación",
                )
                results["classification_metrics"] = cls_metrics
                log.info(
                    f"Clasificación — Accuracy: {cls_metrics['accuracy']:.3f} | "
                    f"F1-macro: {cls_metrics['f1_macro']:.3f}"
                )
        except Exception as e:
            log.warning(f"Clasificación falló: {e}")

    # ─────────────────────────────────────────────────────────
    # PASO 13: REPORTE FINAL
    # ─────────────────────────────────────────────────────────
    with Timer("PASO 13 — Reporte final"):
        log.info("\n" + "─" * 55)
        log.info("PASO 13: GENERANDO REPORTE FINAL")
        log.info("─" * 55)

        report_path = evaluator.generate_report(
            results=training_results,
            timestamp=ts,
        )
        results["files_generated"].append(report_path)

        # Guardar JSON de resultados completo
        results_path = f"{paths_cfg['outputs']}/training_results_{ts}.json"
        save_json(results, results_path)
        results["files_generated"].append(results_path)
        log.info(f"Resultados completos: {results_path}")

    # ─────────────────────────────────────────────────────────
    # PASO 14: FIRMWARE ESP32
    # ─────────────────────────────────────────────────────────
    fw_path = save_firmware_example(paths_cfg["outputs"])
    results["files_generated"].append(fw_path)

    # ─────────────────────────────────────────────────────────
    # RESUMEN FINAL
    # ─────────────────────────────────────────────────────────
    log.info("\n" + "=" * 65)
    log.info("  ✅  ENTRENAMIENTO COMPLETADO")
    log.info("=" * 65)
    log.info(f"  Mejor modelo:     {results.get('best_model', 'N/A').upper()}")
    log.info(f"  Features usadas:  {results.get('n_features', 'N/A')}")
    log.info(f"  Horizontes:       {horizons} días")
    log.info(f"  Archivos creados: {len(results['files_generated'])}")

    # Test metrics resumen
    if "test_metrics" in results:
        best = results.get("best_model", "")
        if best and best in results["test_metrics"]:
            log.info("\n  Métricas en Test:")
            for h in sorted(results["test_metrics"][best].keys()):
                m = results["test_metrics"][best][h]
                log.info(
                    f"    h={h:2d}d: "
                    f"MAE={m['mae']:.3f}mm  "
                    f"RMSE={m['rmse']:.3f}mm  "
                    f"R²={m['r2']:.3f}"
                )

    log.info(f"\n  Todos los archivos en: {paths_cfg['outputs']}")
    log.info("=" * 65)

    return results


# ─────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Entrena el modelo de predicción de humedad del suelo y riego.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--data",
        type=str,
        default="data/raw/dataset.csv",
        help="Ruta al CSV con datos históricos (FECHA, PRECIP, TEMP, RS, WS, Humedad_mm).",
    )
    parser.add_argument(
        "--config",
        type=str,
        default="config/config.yaml",
        help="Ruta al archivo de configuración.",
    )
    parser.add_argument(
        "--generate-synthetic",
        action="store_true",
        help="Genera un dataset sintético si no existe el CSV.",
    )
    parser.add_argument(
        "--synthetic-years",
        type=int,
        default=40,
        help="Años de datos sintéticos a generar.",
    )
    parser.add_argument(
        "--no-shap",
        action="store_true",
        help="Deshabilitar cálculo de SHAP (más rápido).",
    )
    parser.add_argument(
        "--no-plots",
        action="store_true",
        help="Deshabilitar generación de gráficas.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()

    data_path = Path(args.data)

    # Si el archivo no existe y no se pide sintético → error claro
    if not data_path.exists() and not args.generate_synthetic:
        print(
            f"\n❌ ERROR: No se encontró el archivo de datos: {data_path}\n"
            f"   Opciones:\n"
            f"   1. Proporciona tu CSV con: python train.py --data ruta/a/tus_datos.csv\n"
            f"   2. Genera datos sintéticos:  python train.py --generate-synthetic\n"
        )
        sys.exit(1)

    # Asegurar que el directorio existe
    data_path.parent.mkdir(parents=True, exist_ok=True)

    with Timer("Pipeline completo"):
        results = run_training_pipeline(
            data_path=str(data_path),
            config_path=args.config,
            generate_synthetic=args.generate_synthetic,
            compute_shap=not args.no_shap,
            generate_plots=not args.no_plots,
            n_synthetic_years=args.synthetic_years,
        )

    print(f"\n✅ Entrenamiento finalizado. Mejor modelo: {results.get('best_model', 'N/A')}")
    print(f"   Archivos generados: {len(results['files_generated'])}")
