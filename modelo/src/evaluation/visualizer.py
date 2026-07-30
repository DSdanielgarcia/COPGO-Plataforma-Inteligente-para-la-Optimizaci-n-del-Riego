"""
evaluation/visualizer.py
Genera y guarda automáticamente todas las visualizaciones del proyecto:
distribuciones, correlaciones, importancia de variables, predicción vs realidad,
errores temporales, evolución de humedad, análisis de sequía.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import matplotlib
matplotlib.use("Agg")  # backend sin GUI — compatible con entornos headless

import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import matplotlib.dates as mdates
import numpy as np
import pandas as pd
import seaborn as sns
from loguru import logger

# Paleta y estilo globales
sns.set_theme(style="darkgrid", palette="muted", font_scale=1.1)
PALETTE = {
    "primary":   "#2E86AB",
    "secondary": "#A23B72",
    "accent":    "#F18F01",
    "good":      "#44BBA4",
    "warning":   "#E94F37",
    "drought":   "#C1440E",
    "bg":        "#F5F5F5",
}
FIGSIZE_WIDE  = (16, 6)
FIGSIZE_STD   = (12, 6)
FIGSIZE_TALL  = (12, 10)
FIGSIZE_SQUARE = (10, 8)
DPI = 150


def _save(fig: plt.Figure, path: Path, name: str) -> str:
    """Guarda figura y cierra. Retorna ruta."""
    path.mkdir(parents=True, exist_ok=True)
    full = path / name
    fig.savefig(full, dpi=DPI, bbox_inches="tight", facecolor=PALETTE["bg"])
    plt.close(fig)
    logger.info(f"Figura guardada: {full}")
    return str(full)


# ─────────────────────────────────────────────────────────────
# 1. DISTRIBUCIONES
# ─────────────────────────────────────────────────────────────

def plot_distributions(
    df: pd.DataFrame,
    columns: Optional[List[str]] = None,
    output_dir: str = "outputs/figures",
) -> str:
    """Histogramas + KDE para todas las variables. Resalta asimetría."""
    if columns is None:
        columns = df.select_dtypes(include=[np.number]).columns.tolist()
    columns = [c for c in columns if c in df.columns]

    n = len(columns)
    ncols = min(3, n)
    nrows = (n + ncols - 1) // ncols

    fig, axes = plt.subplots(nrows, ncols, figsize=(6 * ncols, 4 * nrows))
    fig.suptitle("Distribuciones de Variables del Dataset", fontsize=15, fontweight="bold", y=1.02)
    axes = np.array(axes).flatten() if n > 1 else [axes]

    for ax, col in zip(axes, columns):
        data = df[col].dropna()
        color = PALETTE["drought"] if "Humedad" in col else PALETTE["primary"]

        ax.hist(data, bins=40, color=color, alpha=0.6, density=True, edgecolor="white", lw=0.3)
        try:
            data.plot.kde(ax=ax, color=PALETTE["secondary"], lw=2)
        except Exception:
            pass

        skew = data.skew()
        ax.set_title(f"{col}\nskew={skew:+.2f}", fontsize=10)
        ax.set_xlabel(col, fontsize=9)
        ax.set_ylabel("Densidad", fontsize=9)

        # Línea de media y mediana
        ax.axvline(data.mean(),   color=PALETTE["accent"],  lw=1.5, ls="--", label=f"μ={data.mean():.1f}")
        ax.axvline(data.median(), color=PALETTE["good"],    lw=1.5, ls=":",  label=f"med={data.median():.1f}")
        ax.legend(fontsize=8)

    for ax in axes[n:]:
        ax.set_visible(False)

    fig.tight_layout()
    return _save(fig, Path(output_dir), "01_distribuciones.png")


# ─────────────────────────────────────────────────────────────
# 2. CORRELACIONES
# ─────────────────────────────────────────────────────────────

def plot_correlations(
    df: pd.DataFrame,
    target_col: str = "Humedad_mm",
    output_dir: str = "outputs/figures",
    max_features: int = 40,
) -> str:
    """Heatmap de correlaciones y barplot de correlación con target."""
    numeric = df.select_dtypes(include=[np.number])
    if len(numeric.columns) > max_features:
        # Seleccionar las más correlacionadas con el target
        if target_col in numeric.columns:
            top = (
                numeric.corr()[target_col].abs()
                .sort_values(ascending=False)
                .head(max_features)
                .index.tolist()
            )
            numeric = numeric[top]
        else:
            numeric = numeric.iloc[:, :max_features]

    fig = plt.figure(figsize=(max(12, len(numeric.columns) * 0.5),
                               max(10, len(numeric.columns) * 0.45)))
    gs = gridspec.GridSpec(1, 2, width_ratios=[3, 1])

    # Heatmap
    ax1 = fig.add_subplot(gs[0])
    corr = numeric.corr()
    mask = np.triu(np.ones_like(corr, dtype=bool))
    sns.heatmap(
        corr, mask=mask, ax=ax1, cmap="RdBu_r", center=0,
        vmin=-1, vmax=1, annot=False, linewidths=0.3,
        cbar_kws={"shrink": 0.8},
    )
    ax1.set_title("Matriz de Correlación", fontsize=12, fontweight="bold")
    ax1.tick_params(axis="x", rotation=90, labelsize=7)
    ax1.tick_params(axis="y", rotation=0, labelsize=7)

    # Barplot con target
    ax2 = fig.add_subplot(gs[1])
    if target_col in numeric.columns:
        corr_target = (
            corr[target_col].drop(target_col)
            .sort_values()
        )
        colors = [PALETTE["good"] if v > 0 else PALETTE["warning"] for v in corr_target]
        ax2.barh(range(len(corr_target)), corr_target.values, color=colors, alpha=0.8)
        ax2.set_yticks(range(len(corr_target)))
        ax2.set_yticklabels(corr_target.index, fontsize=7)
        ax2.set_xlabel(f"Correlación con {target_col}")
        ax2.set_title(f"Corr. con\n{target_col}", fontsize=10, fontweight="bold")
        ax2.axvline(0, color="black", lw=0.8)

    fig.tight_layout()
    return _save(fig, Path(output_dir), "02_correlaciones.png")


# ─────────────────────────────────────────────────────────────
# 3. IMPORTANCIA DE VARIABLES
# ─────────────────────────────────────────────────────────────

def plot_feature_importance(
    importance_df: pd.DataFrame,
    model_name: str = "Modelo",
    top_n: int = 30,
    output_dir: str = "outputs/figures",
) -> str:
    """Barplot horizontal de importancia de features (SHAP o nativa)."""
    df = importance_df.head(top_n).copy()
    df = df.sort_values("importance", ascending=True)

    fig, ax = plt.subplots(figsize=(10, max(6, len(df) * 0.35)))

    # Colorear por grupo de feature
    def _color(name: str) -> str:
        if "lag"    in name: return PALETTE["primary"]
        if "roll"   in name: return PALETTE["secondary"]
        if "ET0"    in name or "drought" in name: return PALETTE["drought"]
        if "accum"  in name: return PALETTE["accent"]
        if "sin"    in name or "cos" in name: return PALETTE["good"]
        return "#7F8C8D"

    colors = [_color(n) for n in df["feature"]]
    bars = ax.barh(df["feature"], df["importance"], color=colors, alpha=0.85, edgecolor="white")

    ax.set_xlabel("Importancia (|SHAP| media)", fontsize=11)
    ax.set_title(
        f"Top {top_n} Features más Importantes — {model_name}",
        fontsize=13, fontweight="bold",
    )
    ax.spines[["top", "right"]].set_visible(False)

    # Leyenda de grupos
    from matplotlib.patches import Patch
    legend_elements = [
        Patch(facecolor=PALETTE["primary"],   label="Lags"),
        Patch(facecolor=PALETTE["secondary"], label="Rolling"),
        Patch(facecolor=PALETTE["drought"],   label="Físicas (ET0/sequía)"),
        Patch(facecolor=PALETTE["accent"],    label="Acumulados"),
        Patch(facecolor=PALETTE["good"],      label="Cíclicas (sin/cos)"),
    ]
    ax.legend(handles=legend_elements, loc="lower right", fontsize=9)
    fig.tight_layout()
    return _save(fig, Path(output_dir), f"03_feature_importance_{model_name}.png")


# ─────────────────────────────────────────────────────────────
# 4. PREDICCIÓN VS REALIDAD
# ─────────────────────────────────────────────────────────────

def plot_prediction_vs_real(
    dates: Union[pd.DatetimeIndex, np.ndarray],
    y_true: np.ndarray,
    y_pred: np.ndarray,
    horizon: int = 7,
    model_name: str = "Modelo",
    drought_threshold: float = 55.0,
    output_dir: str = "outputs/figures",
) -> str:
    """Serie temporal de predicciones vs valores reales con zona de sequía."""
    fig, axes = plt.subplots(3, 1, figsize=(18, 12), sharex=True)
    fig.suptitle(
        f"Predicción vs Realidad — {model_name}  |  Horizonte: {horizon} días",
        fontsize=14, fontweight="bold",
    )

    # ── Panel 1: Serie completa ──
    ax = axes[0]
    ax.fill_between(dates, drought_threshold, color=PALETTE["drought"], alpha=0.12, label=f"Zona sequía (<{drought_threshold}mm)")
    ax.plot(dates, y_true, color=PALETTE["primary"],   lw=1.5, label="Real",       alpha=0.9)
    ax.plot(dates, y_pred, color=PALETTE["secondary"], lw=1.2, label="Predicción", alpha=0.85, ls="--")
    ax.axhline(drought_threshold, color=PALETTE["drought"], lw=0.8, ls=":")
    ax.set_ylabel("Humedad (mm)", fontsize=10)
    ax.legend(loc="upper right", fontsize=9)
    ax.set_title("Serie Temporal Completa", fontsize=11)

    # ── Panel 2: Error temporal ──
    ax2 = axes[1]
    error = y_pred - y_true
    colors_err = [PALETTE["good"] if e >= 0 else PALETTE["warning"] for e in error]
    ax2.bar(dates, error, color=colors_err, alpha=0.7, width=20)
    ax2.axhline(0, color="black", lw=0.8)
    ax2.axhline(np.mean(error),  color=PALETTE["accent"], lw=1.5, ls="--", label=f"Bias={np.mean(error):+.2f}mm")
    ax2.set_ylabel("Error (mm)", fontsize=10)
    ax2.legend(fontsize=9)
    ax2.set_title("Error de Predicción (Pred − Real)", fontsize=11)

    # ── Panel 3: Scatter real vs predicho ──
    ax3 = axes[2]
    ax3.scatter(y_true, y_pred, alpha=0.4, s=15, color=PALETTE["primary"])
    min_val = min(y_true.min(), y_pred.min())
    max_val = max(y_true.max(), y_pred.max())
    ax3.plot([min_val, max_val], [min_val, max_val], "k--", lw=1.5, label="Predicción perfecta")
    ax3.axvline(drought_threshold, color=PALETTE["drought"], lw=1, ls=":", label=f"Sequía ({drought_threshold}mm)")
    ax3.axhline(drought_threshold, color=PALETTE["drought"], lw=1, ls=":")

    from sklearn.metrics import r2_score, mean_absolute_error
    r2   = r2_score(y_true, y_pred)
    mae  = mean_absolute_error(y_true, y_pred)
    ax3.set_xlabel("Real (mm)", fontsize=10)
    ax3.set_ylabel("Predicción (mm)", fontsize=10)
    ax3.set_title(f"Dispersión — R²={r2:.3f}  MAE={mae:.2f}mm", fontsize=11)
    ax3.legend(fontsize=9)

    # Eje X fechas
    for a in axes[:2]:
        a.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
        a.xaxis.set_major_locator(mdates.MonthLocator(interval=6))

    fig.autofmt_xdate(rotation=30)
    fig.tight_layout()
    return _save(fig, Path(output_dir), f"04_pred_vs_real_h{horizon}_{model_name}.png")


# ─────────────────────────────────────────────────────────────
# 5. MÉTRICAS POR HORIZONTE
# ─────────────────────────────────────────────────────────────

def plot_metrics_by_horizon(
    metrics_by_model: Dict[str, Dict[int, Dict]],
    output_dir: str = "outputs/figures",
) -> str:
    """Gráficas de MAE, RMSE y R² para cada modelo y horizonte."""
    models   = list(metrics_by_model.keys())
    horizons = sorted(next(iter(metrics_by_model.values())).keys())
    metric_keys = ["mae", "rmse", "r2"]
    metric_labels = ["MAE (mm)", "RMSE (mm)", "R²"]

    fig, axes = plt.subplots(1, 3, figsize=(18, 5))
    fig.suptitle("Métricas por Horizonte de Predicción", fontsize=14, fontweight="bold")

    colors_models = list(sns.color_palette("tab10", len(models)))

    for ax, metric, label in zip(axes, metric_keys, metric_labels):
        for i, model_name in enumerate(models):
            vals = [
                metrics_by_model[model_name].get(h, {}).get(metric, np.nan)
                for h in horizons
            ]
            ax.plot(
                horizons, vals,
                marker="o", lw=2, ms=8,
                color=colors_models[i],
                label=model_name,
            )

        ax.set_xlabel("Horizonte (días)", fontsize=10)
        ax.set_ylabel(label, fontsize=10)
        ax.set_title(label, fontsize=11)
        ax.set_xticks(horizons)
        ax.legend(fontsize=9)
        ax.spines[["top", "right"]].set_visible(False)

    fig.tight_layout()
    return _save(fig, Path(output_dir), "05_metricas_por_horizonte.png")


# ─────────────────────────────────────────────────────────────
# 6. EVOLUCIÓN DE HUMEDAD
# ─────────────────────────────────────────────────────────────

def plot_humidity_evolution(
    df: pd.DataFrame,
    humidity_col: str = "Humedad_mm",
    precip_col: str = "PRECIP",
    drought_threshold: float = 55.0,
    output_dir: str = "outputs/figures",
) -> str:
    """Evolución temporal de la humedad con precipitación superpuesta."""
    if humidity_col not in df.columns:
        logger.warning(f"Columna '{humidity_col}' no encontrada para gráfica.")
        return ""

    fig, axes = plt.subplots(2, 1, figsize=(18, 9), sharex=True, height_ratios=[3, 1])
    fig.suptitle("Evolución Histórica de Humedad del Suelo", fontsize=14, fontweight="bold")

    # ── Panel 1: Humedad ──
    ax = axes[0]
    dates = df.index
    hum   = df[humidity_col].values

    # Colorear por zonas de estado
    ax.fill_between(dates, drought_threshold, 0,     alpha=0.12, color=PALETTE["drought"],   label="Zona sequía")
    ax.fill_between(dates, 75, drought_threshold,    alpha=0.08, color=PALETTE["warning"],   label="Riego normal")
    ax.fill_between(dates, 100, 75,                  alpha=0.08, color=PALETTE["good"],      label="Zona equilibrio")

    ax.plot(dates, hum, color=PALETTE["primary"], lw=1.5, alpha=0.9, label=humidity_col)

    # Resaltar sequías
    drought_mask = hum <= drought_threshold
    ax.scatter(
        dates[drought_mask], hum[drought_mask],
        color=PALETTE["drought"], s=8, alpha=0.6, zorder=5, label="Periodo sequía"
    )

    # Estadísticas
    ax.axhline(np.mean(hum), color=PALETTE["accent"], lw=1.2, ls="--",
               label=f"Media={np.mean(hum):.1f}mm")
    ax.axhline(drought_threshold, color=PALETTE["drought"], lw=1.0, ls=":")

    ax.set_ylabel("Humedad del Suelo (mm)", fontsize=11)
    ax.legend(loc="upper right", fontsize=9, ncol=2)
    ax.set_ylim(0, df[humidity_col].max() * 1.1)

    # ── Panel 2: Precipitación ──
    ax2 = axes[1]
    if precip_col in df.columns:
        precip = df[precip_col].values
        ax2.bar(dates, precip, color=PALETTE["primary"], alpha=0.7, width=20)
        ax2.set_ylabel("Precipitación (mm)", fontsize=10)
        ax2.set_title("Precipitación", fontsize=10)
    else:
        ax2.set_visible(False)

    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax2.xaxis.set_major_locator(mdates.YearLocator(2))
    fig.autofmt_xdate(rotation=30)
    fig.tight_layout()
    return _save(fig, Path(output_dir), "06_evolucion_humedad.png")


# ─────────────────────────────────────────────────────────────
# 7. ANÁLISIS DE SEQUÍA
# ─────────────────────────────────────────────────────────────

def plot_drought_analysis(
    df: pd.DataFrame,
    humidity_col: str = "Humedad_mm",
    drought_index_col: str = "drought_index",
    drought_threshold: float = 55.0,
    output_dir: str = "outputs/figures",
) -> str:
    """Dashboard de análisis de sequía: duración, severidad, frecuencia."""
    fig = plt.figure(figsize=(18, 12))
    fig.suptitle("Análisis de Sequía — Distribución y Patrones", fontsize=14, fontweight="bold")
    gs = gridspec.GridSpec(2, 3, figure=fig, hspace=0.4, wspace=0.35)

    if humidity_col not in df.columns:
        plt.close(fig)
        return ""

    hum = df[humidity_col].values
    dates = df.index

    # ── 1. Distribución de humedad ──
    ax1 = fig.add_subplot(gs[0, 0])
    ax1.hist(hum, bins=50, color=PALETTE["primary"], alpha=0.7, edgecolor="white")
    ax1.axvline(drought_threshold, color=PALETTE["drought"], lw=2, ls="--",
                label=f"Umbral sequía ({drought_threshold}mm)")
    ax1.set_xlabel("Humedad (mm)")
    ax1.set_ylabel("Frecuencia")
    ax1.set_title("Distribución de Humedad\n(concentración en valores bajos)")
    ax1.legend(fontsize=9)

    # ── 2. Duración de períodos secos ──
    ax2 = fig.add_subplot(gs[0, 1])
    is_drought = hum <= drought_threshold
    # Calcular duración de rachas secas
    drought_lengths = []
    count = 0
    for d in is_drought:
        if d:
            count += 1
        elif count > 0:
            drought_lengths.append(count)
            count = 0
    if count > 0:
        drought_lengths.append(count)

    if drought_lengths:
        ax2.hist(drought_lengths, bins=20, color=PALETTE["drought"], alpha=0.75, edgecolor="white")
        ax2.set_xlabel("Duración de períodos secos (períodos)")
        ax2.set_ylabel("Frecuencia")
        ax2.set_title(f"Duración de Períodos de Sequía\nMediana={np.median(drought_lengths):.0f} períodos")

    # ── 3. Sequía por mes ──
    ax3 = fig.add_subplot(gs[0, 2])
    df_tmp = pd.DataFrame({"hum": hum, "month": dates.month}, index=dates)
    drought_by_month = df_tmp.groupby("month")["hum"].apply(
        lambda x: (x <= drought_threshold).mean() * 100
    )
    month_names = ["Ene","Feb","Mar","Abr","May","Jun","Jul","Ago","Sep","Oct","Nov","Dic"]
    ax3.bar(
        drought_by_month.index,
        drought_by_month.values,
        color=[PALETTE["drought"] if v > 30 else PALETTE["accent"] for v in drought_by_month.values],
        alpha=0.8,
    )
    ax3.set_xticks(range(1, 13))
    ax3.set_xticklabels(month_names, rotation=45, fontsize=8)
    ax3.set_ylabel("% Períodos en sequía")
    ax3.set_title("Estacionalidad de Sequía\npor Mes")

    # ── 4. Índice de sequía temporal (si existe) ──
    ax4 = fig.add_subplot(gs[1, :2])
    if drought_index_col in df.columns:
        drought_idx = df[drought_index_col].values
        ax4.fill_between(dates, drought_idx, alpha=0.5, color=PALETTE["drought"])
        ax4.plot(dates, drought_idx, color=PALETTE["drought"], lw=1)
        ax4.axhline(0.7, color="black", lw=1, ls="--", label="Sequía severa (0.7)")
        ax4.set_ylabel("Índice de Sequía [0-1]")
        ax4.set_title("Evolución del Índice de Sequía")
        ax4.legend(fontsize=9)
        ax4.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
        ax4.xaxis.set_major_locator(mdates.YearLocator(3))
        fig.autofmt_xdate(rotation=30)
    else:
        # Evolución de humedad con zoom en zona crítica
        ax4.plot(dates, hum, color=PALETTE["primary"], lw=1.2)
        ax4.axhspan(0, drought_threshold, alpha=0.15, color=PALETTE["drought"])
        ax4.set_ylabel("Humedad (mm)")
        ax4.set_title("Evolución de Humedad")
        ax4.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))

    # ── 5. Percentiles de humedad por año ──
    ax5 = fig.add_subplot(gs[1, 2])
    df_yearly = pd.DataFrame({"hum": hum, "year": dates.year}, index=dates)
    yearly_stats = df_yearly.groupby("year")["hum"].agg(["mean", "min", "max"])
    ax5.fill_between(yearly_stats.index, yearly_stats["min"], yearly_stats["max"],
                     alpha=0.3, color=PALETTE["primary"], label="Rango min-max")
    ax5.plot(yearly_stats.index, yearly_stats["mean"],
             color=PALETTE["primary"], lw=2, marker="o", ms=4, label="Media anual")
    ax5.axhline(drought_threshold, color=PALETTE["drought"], lw=1.5, ls="--")
    ax5.set_xlabel("Año")
    ax5.set_ylabel("Humedad (mm)")
    ax5.set_title("Humedad Media Anual\ncon Rango Min-Max")
    ax5.legend(fontsize=8)
    ax5.tick_params(axis="x", rotation=45)

    return _save(fig, Path(output_dir), "07_analisis_sequia.png")


# ─────────────────────────────────────────────────────────────
# 8. WALK-FORWARD CV RESULTS
# ─────────────────────────────────────────────────────────────

def plot_walkforward_results(
    cv_metrics: Dict[str, Dict[int, Dict]],
    output_dir: str = "outputs/figures",
) -> str:
    """Visualiza los resultados del Walk-Forward CV por modelo."""
    models   = list(cv_metrics.keys())
    horizons = sorted(next(iter(cv_metrics.values())).keys())

    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle("Resultados Walk-Forward Cross-Validation", fontsize=13, fontweight="bold")
    axes = axes.flatten()
    colors = list(sns.color_palette("tab10", len(models)))

    metric_pairs = [
        ("rmse", "RMSE (mm)"),
        ("mae",  "MAE (mm)"),
        ("r2",   "R²"),
        ("mape", "MAPE (%)"),
    ]

    for ax, (metric, label) in zip(axes, metric_pairs):
        for i, model_name in enumerate(models):
            vals = [
                cv_metrics[model_name].get(h, {}).get(metric, np.nan)
                for h in horizons
            ]
            std_vals = [
                cv_metrics[model_name].get(h, {}).get("std_rmse", 0)
                for h in horizons
            ]
            ax.plot(
                horizons, vals,
                marker="o", lw=2, ms=7,
                color=colors[i],
                label=model_name,
            )
            if metric == "rmse":
                ax.fill_between(
                    horizons,
                    [v - s for v, s in zip(vals, std_vals)],
                    [v + s for v, s in zip(vals, std_vals)],
                    alpha=0.15, color=colors[i],
                )
        ax.set_xlabel("Horizonte (días)")
        ax.set_ylabel(label)
        ax.set_title(label)
        ax.set_xticks(horizons)
        ax.legend(fontsize=8)
        ax.spines[["top", "right"]].set_visible(False)

    fig.tight_layout()
    return _save(fig, Path(output_dir), "08_walkforward_cv.png")


# ─────────────────────────────────────────────────────────────
# 9. PREDICCIONES EN TIEMPO REAL
# ─────────────────────────────────────────────────────────────

def plot_realtime_forecast(
    forecast_result: Dict,
    output_dir: str = "outputs/figures",
    filename: str = "09_forecast_realtime.png",
) -> str:
    """Visualiza el forecast en tiempo real con bandas de confianza."""
    horizons   = [int(k) for k in forecast_result.get("horizons_days", {}).keys()]
    hum_values = [v for v in forecast_result.get("horizons_days", {}).values()]

    if not horizons:
        return ""

    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    fig.suptitle("Forecast en Tiempo Real — Humedad del Suelo", fontsize=13, fontweight="bold")

    # ── Panel izquierdo: Forecast temporal ──
    ax = axes[0]
    ax.fill_between(
        horizons,
        [v * 0.90 for v in hum_values],
        [v * 1.10 for v in hum_values],
        alpha=0.25, color=PALETTE["primary"], label="Banda ±10%",
    )
    ax.plot(horizons, hum_values, marker="o", lw=2.5, ms=10,
            color=PALETTE["primary"], label="Humedad predicha")
    drought_thr = forecast_result.get("drought_threshold", 55.0)
    ax.axhline(drought_thr, color=PALETTE["drought"], lw=1.5, ls="--",
               label=f"Umbral sequía ({drought_thr}mm)")

    for h, v in zip(horizons, hum_values):
        ax.annotate(f"{v:.1f}mm", (h, v), textcoords="offset points",
                    xytext=(0, 12), ha="center", fontsize=9, fontweight="bold")

    ax.set_xlabel("Días desde hoy")
    ax.set_ylabel("Humedad estimada (mm)")
    ax.set_title("Pronóstico de Humedad del Suelo")
    ax.legend(fontsize=9)
    ax.set_xticks(horizons)
    ax.set_xticklabels([f"+{h}d" for h in horizons])

    # ── Panel derecho: Indicadores de riesgo ──
    ax2 = axes[1]
    categories = ["Riesgo\nSequía", "Agua\nNecesaria\n(L)", "Tiempo\nRiego\n(min)"]
    risk_pct   = forecast_result.get("drought_risk_pct", 0)
    water_L    = min(forecast_result.get("estimated_water_liters", 0), 5000)
    time_min   = min(forecast_result.get("irrigation_time_minutes", 0), 300)

    values_norm = [risk_pct / 100, water_L / 5000, time_min / 300]
    colors_bar  = [
        PALETTE["drought"] if risk_pct > 50 else PALETTE["good"],
        PALETTE["primary"],
        PALETTE["secondary"],
    ]
    bars = ax2.bar(categories, values_norm, color=colors_bar, alpha=0.8, width=0.5)

    for bar, val, raw in zip(bars, values_norm, [risk_pct, water_L, time_min]):
        ax2.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.02,
            f"{raw:.0f}{'%' if val == values_norm[0] else ''}",
            ha="center", va="bottom", fontsize=11, fontweight="bold",
        )

    ax2.set_ylim(0, 1.25)
    ax2.set_ylabel("Valor normalizado")
    ax2.set_title(f"Indicadores — Riego: {forecast_result.get('irrigation_recommendation', 'N/A').upper()}")
    ax2.spines[["top", "right"]].set_visible(False)

    fig.tight_layout()
    return _save(fig, Path(output_dir), filename)


# ─────────────────────────────────────────────────────────────
# ORQUESTADOR GLOBAL
# ─────────────────────────────────────────────────────────────

class Visualizer:
    """Genera todas las visualizaciones del proyecto en un solo llamado."""

    def __init__(
        self,
        output_dir: str = "outputs/figures",
        drought_threshold: float = 55.0,
    ):
        self.output_dir = output_dir
        self.drought_threshold = drought_threshold
        self.generated: List[str] = []

    def plot_all_eda(
        self,
        df: pd.DataFrame,
        target_col: str = "Humedad_mm",
    ) -> List[str]:
        """Genera todas las gráficas de análisis exploratorio."""
        paths = []
        try:
            paths.append(plot_distributions(df, output_dir=self.output_dir))
        except Exception as e:
            logger.warning(f"plot_distributions falló: {e}")
        try:
            paths.append(plot_correlations(df, target_col, output_dir=self.output_dir))
        except Exception as e:
            logger.warning(f"plot_correlations falló: {e}")
        try:
            paths.append(plot_humidity_evolution(
                df, target_col, output_dir=self.output_dir,
                drought_threshold=self.drought_threshold,
            ))
        except Exception as e:
            logger.warning(f"plot_humidity_evolution falló: {e}")
        try:
            paths.append(plot_drought_analysis(
                df, target_col, output_dir=self.output_dir,
                drought_threshold=self.drought_threshold,
            ))
        except Exception as e:
            logger.warning(f"plot_drought_analysis falló: {e}")

        self.generated.extend([p for p in paths if p])
        logger.info(f"EDA: {len(paths)} gráficas generadas → {self.output_dir}")
        return paths

    def plot_all_training(
        self,
        cv_metrics: Dict,
        test_metrics: Dict,
        importance_df: Optional[pd.DataFrame] = None,
        best_model_name: str = "",
    ) -> List[str]:
        """Genera gráficas de entrenamiento y evaluación."""
        paths = []
        try:
            paths.append(plot_metrics_by_horizon(test_metrics, output_dir=self.output_dir))
        except Exception as e:
            logger.warning(f"plot_metrics_by_horizon falló: {e}")
        try:
            paths.append(plot_walkforward_results(cv_metrics, output_dir=self.output_dir))
        except Exception as e:
            logger.warning(f"plot_walkforward_results falló: {e}")
        if importance_df is not None and len(importance_df) > 0:
            try:
                paths.append(plot_feature_importance(
                    importance_df, best_model_name, output_dir=self.output_dir
                ))
            except Exception as e:
                logger.warning(f"plot_feature_importance falló: {e}")

        self.generated.extend([p for p in paths if p])
        return paths

    def plot_predictions(
        self,
        dates: pd.DatetimeIndex,
        y_true: np.ndarray,
        y_pred: np.ndarray,
        horizon: int,
        model_name: str,
    ) -> str:
        """Gráfica de predicción vs realidad para un horizonte."""
        try:
            path = plot_prediction_vs_real(
                dates, y_true, y_pred, horizon, model_name,
                self.drought_threshold, self.output_dir,
            )
            self.generated.append(path)
            return path
        except Exception as e:
            logger.warning(f"plot_prediction_vs_real falló: {e}")
            return ""

    def summary(self) -> None:
        """Log resumen de todas las gráficas generadas."""
        logger.info(f"Total gráficas generadas: {len(self.generated)}")
        for p in self.generated:
            logger.info(f"  📊 {p}")
