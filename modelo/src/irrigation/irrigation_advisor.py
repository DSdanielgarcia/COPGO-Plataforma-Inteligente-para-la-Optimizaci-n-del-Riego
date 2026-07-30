"""
irrigation/irrigation_advisor.py
Motor de recomendación de riego agrícola.
Convierte predicciones de humedad en acciones concretas:
cantidad de agua, tiempo de riego, estado del cultivo,
riesgo de sequía y descripción textual del estado.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Dict, List, Optional, Union

import numpy as np
from loguru import logger

from src.utils.helpers import load_config


# ─────────────────────────────────────────────────────────────
# DATACLASS DE RESULTADO
# ─────────────────────────────────────────────────────────────

@dataclass
class IrrigationAdvice:
    """Resultado completo de la recomendación de riego."""

    # Predicciones de humedad por horizonte
    current_humidity_mm:       float = 0.0
    forecast_3d_mm:            float = 0.0
    forecast_7d_mm:            float = 0.0
    forecast_14d_mm:           float = 0.0
    forecast_30d_mm:           float = 0.0

    # Recomendación principal
    irrigation_recommendation: str   = "normal"    # ahorro|equilibrio|normal|intensivo
    irrigation_class:          int   = 2           # 0-3

    # Riesgo de sequía
    drought_risk_pct:          float = 0.0         # 0-100 %
    drought_risk_level:        str   = "bajo"      # bajo|moderado|alto|crítico

    # Estado del cultivo
    crop_state:                str   = "normal"    # óptimo|bueno|normal|estresado|crítico
    crop_state_description:    str   = ""

    # Cuantificación de agua
    estimated_water_liters:    float = 0.0
    irrigation_time_minutes:   float = 0.0
    water_deficit_mm:          float = 0.0

    # Metadatos
    timestamp:                 str   = field(default_factory=lambda: datetime.now().isoformat())
    drought_threshold:         float = 55.0
    field_capacity_mm:         float = 100.0

    def to_dict(self) -> Dict:
        """Serializa a diccionario."""
        return asdict(self)

    def to_esp32_json(self) -> Dict:
        """
        Formato JSON ligero optimizado para ESP32.
        Solo los campos esenciales para controlar la electroválvula.
        """
        return {
            "ts":    self.timestamp[:19],              # ISO sin microsegundos
            "hum":   round(self.current_humidity_mm, 1),
            "h3":    round(self.forecast_3d_mm, 1),
            "h7":    round(self.forecast_7d_mm, 1),
            "h14":   round(self.forecast_14d_mm, 1),
            "h30":   round(self.forecast_30d_mm, 1),
            "rec":   self.irrigation_recommendation,
            "cls":   self.irrigation_class,
            "risk":  round(self.drought_risk_pct, 1),
            "water": round(self.estimated_water_liters, 0),
            "time":  round(self.irrigation_time_minutes, 0),
            "state": self.crop_state,
            "valve": self.irrigation_class >= 2,       # True = abrir válvula
        }

    def to_summary_text(self) -> str:
        """Descripción textual completa para reportes."""
        lines = [
            "=" * 60,
            "RECOMENDACIÓN DE RIEGO",
            "=" * 60,
            f"Fecha/hora:    {self.timestamp[:19]}",
            f"Humedad actual: {self.current_humidity_mm:.1f} mm",
            "",
            "PRONÓSTICO DE HUMEDAD:",
            f"  + 3 días:   {self.forecast_3d_mm:.1f} mm",
            f"  + 7 días:   {self.forecast_7d_mm:.1f} mm",
            f"  +14 días:   {self.forecast_14d_mm:.1f} mm",
            f"  +30 días:   {self.forecast_30d_mm:.1f} mm",
            "",
            f"RECOMENDACIÓN:  {self.irrigation_recommendation.upper()}",
            f"ESTADO CULTIVO: {self.crop_state.upper()}",
            f"RIESGO SEQUÍA:  {self.drought_risk_pct:.1f}% ({self.drought_risk_level.upper()})",
            "",
            f"AGUA ESTIMADA:  {self.estimated_water_liters:.0f} litros",
            f"TIEMPO RIEGO:   {self.irrigation_time_minutes:.0f} minutos",
            f"DÉFICIT HÍDRICO:{self.water_deficit_mm:.1f} mm",
            "",
            "DESCRIPCIÓN:",
            f"  {self.crop_state_description}",
            "=" * 60,
        ]
        return "\n".join(lines)


# ─────────────────────────────────────────────────────────────
# ASESOR DE RIEGO
# ─────────────────────────────────────────────────────────────

class IrrigationAdvisor:
    """
    Convierte predicciones de humedad del suelo en recomendaciones
    concretas de riego para el agricultor y el sistema IoT.
    """

    # Umbrales de riesgo de sequía (%)
    DROUGHT_LEVELS = [
        (75, "crítico"),
        (50, "alto"),
        (25, "moderado"),
        (0,  "bajo"),
    ]

    # Descripciones textuales del estado del cultivo
    CROP_DESCRIPTIONS = {
        "óptimo": (
            "El suelo tiene humedad óptima. Las raíces tienen acceso completo "
            "al agua disponible. No se requiere riego inmediato. Monitorear en "
            "los próximos días para mantener este nivel."
        ),
        "bueno": (
            "La humedad del suelo es adecuada para el cultivo. Se recomienda "
            "riego de mantenimiento ligero para compensar la evapotranspiración. "
            "Sin riesgo de estrés hídrico inminente."
        ),
        "normal": (
            "La humedad del suelo está en niveles aceptables pero comenzando a "
            "descender. Se recomienda riego normal según el calendario establecido. "
            "Prestar atención a las previsiones climáticas."
        ),
        "estresado": (
            "La humedad del suelo está por debajo del nivel óptimo. El cultivo "
            "puede comenzar a mostrar síntomas de estrés hídrico (hojas caídas, "
            "crecimiento reducido). Se recomienda riego intensivo inmediato."
        ),
        "crítico": (
            "¡ALERTA! La humedad del suelo está en zona crítica. El cultivo está "
            "bajo estrés hídrico severo. Riesgo alto de pérdida de producción. "
            "Aplicar riego de emergencia de forma urgente."
        ),
    }

    def __init__(self, config: Optional[Dict] = None):
        self.config = config or load_config()
        irr = self.config["irrigation"]

        # Umbrales de humedad (mm)
        thr = irr["thresholds"]
        self.thr_ahorro    = thr["ahorro"]       # > este → ahorro
        self.thr_equil     = thr["equilibrio"]   # > este → equilibrio
        self.thr_normal    = thr["normal"]       # > este → normal
        # < thr_normal → intensivo

        self.field_capacity   = irr.get("field_capacity_mm", 100.0)
        self.wilting_point    = irr.get("wilting_point_mm",  40.0)
        self.flow_rate_lph    = irr.get("flow_rate_lph",     200.0)   # litros/hora
        self.field_area_m2    = irr.get("field_area_m2",     1000.0)  # m²
        self.drought_thr      = self.config["training"].get("drought_threshold", 55.0)

    # ── Clasificación de riego ──────────────────────────────

    def classify_irrigation(self, humidity_mm: float) -> tuple[str, int]:
        """
        Clasifica la necesidad de riego basándose en la humedad.

        Returns:
            (nombre_clase, índice_clase) — 0=ahorro, 1=equilibrio, 2=normal, 3=intensivo
        """
        h = float(humidity_mm)
        if h > self.thr_ahorro:
            return "ahorro", 0
        elif h > self.thr_equil:
            return "equilibrio", 1
        elif h > self.thr_normal:
            return "normal", 2
        else:
            return "intensivo", 3

    # ── Riesgo de sequía ───────────────────────────────────

    def compute_drought_risk(
        self,
        current_humidity: float,
        forecast_humidities: List[float],
    ) -> tuple[float, str]:
        """
        Calcula el riesgo de sequía combinando humedad actual y pronóstico.

        Args:
            current_humidity: Humedad actual (mm).
            forecast_humidities: Lista de humedades pronosticadas.

        Returns:
            (riesgo_pct, nivel_riesgo) — riesgo en [0, 100]
        """
        all_values = [current_humidity] + list(forecast_humidities)

        # Fracción de valores bajo el umbral de sequía
        drought_fraction = sum(v <= self.drought_thr for v in all_values) / len(all_values)

        # Déficit promedio normalizado (qué tan bajos son los valores bajo el umbral)
        below_thr = [v for v in all_values if v <= self.drought_thr]
        if below_thr:
            avg_deficit = (self.drought_thr - np.mean(below_thr)) / (self.drought_thr - self.wilting_point)
            deficit_factor = min(1.0, avg_deficit)
        else:
            deficit_factor = 0.0

        # Tendencia: ¿está bajando la humedad?
        if len(all_values) >= 2:
            trend = (all_values[-1] - all_values[0]) / (self.field_capacity - self.wilting_point)
            trend_factor = max(0.0, -trend)  # positivo si baja
        else:
            trend_factor = 0.0

        # Índice de riesgo combinado
        risk = (
            drought_fraction * 0.5 +
            deficit_factor   * 0.3 +
            trend_factor     * 0.2
        ) * 100.0
        risk = float(np.clip(risk, 0.0, 100.0))

        # Nivel textual
        level = "bajo"
        for threshold, name in self.DROUGHT_LEVELS:
            if risk >= threshold:
                level = name
                break

        return round(risk, 1), level

    # ── Estado del cultivo ────────────────────────────────

    def assess_crop_state(
        self,
        humidity_mm: float,
        drought_risk_pct: float,
    ) -> tuple[str, str]:
        """
        Determina el estado del cultivo y genera descripción textual.

        Returns:
            (estado, descripción)
        """
        h = float(humidity_mm)
        faw = (h - self.wilting_point) / (self.field_capacity - self.wilting_point)
        faw = float(np.clip(faw, 0.0, 1.0))

        # Estado basado en fracción de agua disponible y riesgo
        if faw >= 0.75 and drought_risk_pct < 25:
            state = "óptimo"
        elif faw >= 0.55 and drought_risk_pct < 40:
            state = "bueno"
        elif faw >= 0.35 and drought_risk_pct < 60:
            state = "normal"
        elif faw >= 0.15 or drought_risk_pct < 80:
            state = "estresado"
        else:
            state = "crítico"

        description = self.CROP_DESCRIPTIONS.get(state, "Estado indeterminado.")
        return state, description

    # ── Cuantificación del agua ───────────────────────────

    def compute_water_need(
        self,
        humidity_mm: float,
        target_humidity_mm: Optional[float] = None,
    ) -> tuple[float, float, float]:
        """
        Calcula la cantidad de agua necesaria para llegar al nivel óptimo.

        Args:
            humidity_mm: Humedad actual.
            target_humidity_mm: Humedad objetivo (por defecto: 85% de capacidad de campo).

        Returns:
            (litros_necesarios, tiempo_riego_min, deficit_mm)
        """
        if target_humidity_mm is None:
            target_humidity_mm = self.field_capacity * 0.85

        # Déficit en mm
        deficit_mm = max(0.0, target_humidity_mm - humidity_mm)

        # Convertir mm a litros por m²: 1 mm = 1 L/m²
        liters_per_m2 = deficit_mm
        total_liters = liters_per_m2 * self.field_area_m2

        # Tiempo de riego (horas → minutos)
        time_hours = total_liters / self.flow_rate_lph if self.flow_rate_lph > 0 else 0
        time_minutes = time_hours * 60

        return round(total_liters, 1), round(time_minutes, 1), round(deficit_mm, 2)

    # ── Método principal ──────────────────────────────────

    def advise(
        self,
        current_humidity: float,
        forecasts: Dict[int, float],
    ) -> IrrigationAdvice:
        """
        Genera una recomendación completa de riego.

        Args:
            current_humidity: Humedad actual del suelo (mm).
            forecasts: Diccionario {horizonte_días: humedad_predicha_mm}.
                       Ej: {3: 58.2, 7: 52.1, 14: 47.3, 30: 44.8}

        Returns:
            IrrigationAdvice con todas las métricas y recomendaciones.
        """
        # Extraer pronósticos por horizonte
        f3  = forecasts.get(3,  current_humidity)
        f7  = forecasts.get(7,  current_humidity)
        f14 = forecasts.get(14, current_humidity)
        f30 = forecasts.get(30, current_humidity)

        # Recomendación de riego basada en horizonte 7d (balance corto-mediano plazo)
        reference_humidity = min(current_humidity, f7)  # usar el más restrictivo
        irrigation_name, irrigation_class = self.classify_irrigation(reference_humidity)

        # Riesgo de sequía
        drought_risk, drought_level = self.compute_drought_risk(
            current_humidity, [f3, f7, f14, f30]
        )

        # Estado del cultivo
        crop_state, crop_description = self.assess_crop_state(
            current_humidity, drought_risk
        )

        # Agua necesaria (para reponer hasta el 85% de capacidad de campo)
        water_liters, time_minutes, deficit_mm = self.compute_water_need(current_humidity)

        advice = IrrigationAdvice(
            current_humidity_mm       = round(float(current_humidity), 2),
            forecast_3d_mm            = round(float(f3),  2),
            forecast_7d_mm            = round(float(f7),  2),
            forecast_14d_mm           = round(float(f14), 2),
            forecast_30d_mm           = round(float(f30), 2),
            irrigation_recommendation = irrigation_name,
            irrigation_class          = irrigation_class,
            drought_risk_pct          = drought_risk,
            drought_risk_level        = drought_level,
            crop_state                = crop_state,
            crop_state_description    = crop_description,
            estimated_water_liters    = water_liters,
            irrigation_time_minutes   = time_minutes,
            water_deficit_mm          = deficit_mm,
            drought_threshold         = self.drought_thr,
            field_capacity_mm         = self.field_capacity,
        )

        logger.info(
            f"Riego — Humedad: {current_humidity:.1f}mm | "
            f"Rec: {irrigation_name.upper()} | "
            f"Sequía: {drought_risk:.1f}% ({drought_level}) | "
            f"Estado: {crop_state}"
        )
        return advice


if __name__ == "__main__":
    from src.utils.logger import setup_logger
    setup_logger()

    advisor = IrrigationAdvisor()

    # Escenario 1: sequía severa
    advice_dry = advisor.advise(
        current_humidity=48.5,
        forecasts={3: 46.2, 7: 43.8, 14: 40.1, 30: 38.5},
    )
    print(advice_dry.to_summary_text())
    print("\nJSON para ESP32:")
    import json
    print(json.dumps(advice_dry.to_esp32_json(), indent=2, ensure_ascii=False))

    print("\n" + "─" * 60)

    # Escenario 2: suelo bien hidratado
    advice_wet = advisor.advise(
        current_humidity=82.0,
        forecasts={3: 80.1, 7: 76.5, 14: 70.2, 30: 65.8},
    )
    print(advice_wet.to_summary_text())
