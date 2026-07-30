"""
predict.py
Inferencia en tiempo real con puente temporal.
Carga modelos entrenados y genera predicciones + recomendaciones de riego
para nuevos datos del sensor (ESP32 o cualquier fuente).

Uso:
    # Predicción con datos directos (CLI)
    python predict.py --date 2024-06-15 --precip 2.3 --temp 22.1 --rs 18.5 --ws 4.2

    # Predicción desde CSV
    python predict.py --input data/new_observations.csv

    # Predicción desde JSON
    python predict.py --json '{"FECHA":"2024-06-15","PRECIP":2.3,"TEMP":22.1,"RS":18.5,"WS":4.2}'

    # Iniciar servidor API REST (para ESP32)
    python predict.py --serve

    # Iniciar bridge MQTT (para ESP32)
    python predict.py --mqtt
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional

# ── Garantizar raíz en sys.path ──
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import numpy as np
import pandas as pd

from src.utils.logger import setup_logger
from src.utils.helpers import load_config, save_json, ensure_dirs, get_timestamp
from src.inference.predictor import SoilMoisturePredictor, predict_realtime
from src.evaluation.visualizer import plot_realtime_forecast
from src.esp32.esp32_module import (
    ESP32Serializer,
    MQTTIrrigationClient,
    create_fastapi_app,
)


# ─────────────────────────────────────────────────────────────
# CARGADOR DE PREDICTOR (singleton con caché)
# ─────────────────────────────────────────────────────────────

_predictor_cache: Optional[SoilMoisturePredictor] = None


def get_predictor(
    models_dir: str = "models",
    historical_data_path: Optional[str] = None,
    config_path: str = "config/config.yaml",
) -> SoilMoisturePredictor:
    """
    Retorna el predictor con caché en memoria.
    Evita recargar los modelos en cada predicción.
    """
    global _predictor_cache
    if _predictor_cache is None:
        from loguru import logger
        logger.info("Cargando predictor desde disco...")
        _predictor_cache = SoilMoisturePredictor.load(
            models_dir=models_dir,
            historical_data_path=historical_data_path,
            config_path=config_path,
        )
    return _predictor_cache


# ─────────────────────────────────────────────────────────────
# PREDICCIÓN ÚNICA
# ─────────────────────────────────────────────────────────────

def run_single_prediction(
    fecha: str,
    precip: float,
    temp: float,
    rs: float,
    ws: float,
    models_dir: str = "models",
    historical_data_path: Optional[str] = None,
    config_path: str = "config/config.yaml",
    save_output: bool = True,
    plot_result: bool = True,
    output_dir: str = "outputs",
) -> Dict:
    """
    Ejecuta una predicción para una observación puntual.

    Args:
       
       
        models_dir: Directorio con los modelos entrenados.
        historical_data_path: CSV histórico para contexto temporal.
        config_path: Config YAML.
        save_output: Guardar resultado en JSON.
        plot_result: Generar gráfica del forecast.
        output_dir: Directorio de salida.

    Returns:
        Diccionario con predicciones y recomendaciones.
    """
    from loguru import logger

    sensor_data = {
        "FECHA":  fecha,
        "PRECIP": float(precip),
        "TEMP":   float(temp),
        "RS":     float(rs),
        "WS":     float(ws),
    }

    logger.info("\n" + "=" * 60)
    logger.info("PREDICCIÓN EN TIEMPO REAL")
    logger.info("=" * 60)
    logger.info(f"Fecha:         {fecha}")
    logger.info(f"Precipitación: {precip} mm")
    logger.info(f"Temperatura:   {temp} °C")
    logger.info(f"Rad. Solar:    {rs} MJ/m²/día")
    logger.info(f"Vel. Viento:   {ws} km/h")

    # Cargar predictor
    predictor = get_predictor(models_dir, historical_data_path, config_path)

    # Predicción con puente temporal
    result = predictor.predict_realtime(sensor_data)

    # ── Imprimir resultado en consola ──
    _print_result(result)

    # ── Guardar JSON ──
    if save_output:
        ensure_dirs([output_dir])
        ts = get_timestamp()
        out_path = f"{output_dir}/prediction_{ts}.json"
        save_json(result, out_path)
        logger.info(f"Resultado guardado: {out_path}")
        result["saved_to"] = out_path

    # ── Gráfica ──
    if plot_result:
        try:
            figures_dir = str(Path(output_dir) / "figures")
            ensure_dirs([figures_dir])
            plot_realtime_forecast(
                result,
                output_dir=figures_dir,
                filename=f"forecast_{ts}.png",
            )
        except Exception as e:
            logger.warning(f"No se pudo generar la gráfica: {e}")

    return result


def _print_result(result: Dict) -> None:
    """Imprime el resultado en consola de forma legible."""
    print("\n" + "=" * 60)
    print("  RESULTADO DE LA PREDICCIÓN")
    print("=" * 60)
    print(f"  Humedad actual:        {result.get('current_humidity_mm', 'N/A')} mm")
    print("\n  PRONÓSTICO DE HUMEDAD:")
    for h, v in result.get("horizons_days", {}).items():
        print(f"    +{h:>2s} días:   {v:.1f} mm")

    print(f"\n  RECOMENDACIÓN RIEGO:   {result.get('irrigation_recommendation', 'N/A').upper()}")
    print(f"  RIESGO DE SEQUÍA:      {result.get('drought_risk_pct', 0):.1f}% ({result.get('drought_risk_level', 'N/A')})")
    print(f"  ESTADO DEL CULTIVO:    {result.get('crop_state', 'N/A').upper()}")
    print(f"  AGUA ESTIMADA:         {result.get('estimated_water_liters', 0):.0f} litros")
    print(f"  TIEMPO DE RIEGO:       {result.get('irrigation_time_minutes', 0):.0f} minutos")
    print(f"  ELECTROVÁLVULA:        {'ABRIR ✅' if result.get('open_valve') else 'CERRAR ❌'}")
    print("\n  DESCRIPCIÓN:")
    desc = result.get("crop_state_description", "")
    # Formatear descripción en líneas de max 60 chars
    words = desc.split()
    line = "  "
    for w in words:
        if len(line) + len(w) > 62:
            print(line)
            line = "    " + w + " "
        else:
            line += w + " "
    if line.strip():
        print(line)
    print("\n  PAYLOAD ESP32 (JSON compacto):")
    esp32 = result.get("esp32_payload", {})
    print("  " + json.dumps(esp32, ensure_ascii=False, separators=(",", ":")))
    print("=" * 60)


# ─────────────────────────────────────────────────────────────
# PREDICCIÓN DESDE CSV
# ─────────────────────────────────────────────────────────────

def run_batch_prediction(
    input_csv: str,
    models_dir: str = "models",
    historical_data_path: Optional[str] = None,
    config_path: str = "config/config.yaml",
    output_dir: str = "outputs",
) -> List[Dict]:
    """
    Ejecuta predicciones para múltiples observaciones desde un CSV.

    El CSV debe tener columnas: FECHA, PRECIP, TEMP, RS, WS
    Opcionalmente: Humedad_mm (para actualizar contexto histórico)

    Args:
        input_csv: Ruta al CSV con nuevas observaciones.
        models_dir: Directorio con modelos.
        historical_data_path: CSV histórico para contexto.
        config_path: Config YAML.
        output_dir: Directorio de salida.

    Returns:
        Lista de diccionarios con resultados por observación.
    """
    from loguru import logger

    input_path = Path(input_csv)
    if not input_path.exists():
        raise FileNotFoundError(f"CSV de entrada no encontrado: {input_csv}")

    logger.info(f"Predicción en lote desde: {input_csv}")
    df_input = pd.read_csv(input_csv)
    logger.info(f"Observaciones a predecir: {len(df_input)}")

    predictor = get_predictor(models_dir, historical_data_path, config_path)
    config    = load_config(config_path)
    date_col  = config["data"]["date_column"]
    hum_col   = config["data"]["target_column"]

    results   = []
    results_compact = []  # Para CSV de salida

    for i, row in df_input.iterrows():
        try:
            row_dict = row.to_dict()
            result   = predictor.predict_realtime(row_dict)
            results.append(result)

            # Actualizar contexto histórico si hay humedad real
            actual_hum = row.get(hum_col) if hum_col in row else None
            if actual_hum is not None and not pd.isna(actual_hum):
                predictor.update_historical_context(row_dict, float(actual_hum))

            # Compacto para CSV
            results_compact.append({
                "fecha":             row.get(date_col, ""),
                "humidity_current":  result.get("current_humidity_mm"),
                **{f"humidity_h{h}d": v for h, v in result.get("horizons_days", {}).items()},
                "recommendation":    result.get("irrigation_recommendation"),
                "drought_risk_pct":  result.get("drought_risk_pct"),
                "crop_state":        result.get("crop_state"),
                "water_liters":      result.get("estimated_water_liters"),
                "time_minutes":      result.get("irrigation_time_minutes"),
                "open_valve":        result.get("open_valve"),
            })

            if (i + 1) % 10 == 0:
                logger.info(f"Predicciones completadas: {i + 1}/{len(df_input)}")

        except Exception as e:
            logger.error(f"Error en fila {i}: {e}")
            results.append({"error": str(e), "row": i})

    # Guardar resultados
    ensure_dirs([output_dir])
    ts = get_timestamp()

    csv_out = f"{output_dir}/batch_predictions_{ts}.csv"
    pd.DataFrame(results_compact).to_csv(csv_out, index=False)
    logger.info(f"Predicciones en lote guardadas: {csv_out}")

    json_out = f"{output_dir}/batch_predictions_{ts}.json"
    save_json(results, json_out)

    logger.info(
        f"✅ Lote completado: {len(results)} predicciones → "
        f"{csv_out}"
    )
    return results


# ─────────────────────────────────────────────────────────────
# MODO SERVIDOR REST (FastAPI para ESP32)
# ─────────────────────────────────────────────────────────────

def run_api_server(
    models_dir: str = "models",
    historical_data_path: Optional[str] = None,
    config_path: str = "config/config.yaml",
    host: str = "0.0.0.0",
    port: int = 8000,
) -> None:
    """
    Inicia el servidor REST FastAPI para servir predicciones al ESP32.

    El ESP32 puede hacer:
        POST http://{host}:{port}/predict
        Body: {"FECHA":"2024-06-15","PRECIP":2.3,"TEMP":22.1,"RS":18.5,"WS":4.2}
    """
    from loguru import logger

    logger.info(f"Iniciando servidor API en http://{host}:{port}")
    logger.info("El ESP32 puede enviar datos a POST /predict")

    try:
        import uvicorn

        app = create_fastapi_app(
            models_dir=models_dir,
            historical_data_path=historical_data_path,
            config_path=config_path,
        )

        if app is None:
            logger.error("No se pudo crear la app FastAPI. Verifica las dependencias.")
            sys.exit(1)

        uvicorn.run(app, host=host, port=port, log_level="info")

    except ImportError:
        logger.error("uvicorn no instalado: pip install uvicorn")
        sys.exit(1)


# ─────────────────────────────────────────────────────────────
# MODO MQTT BRIDGE
# ─────────────────────────────────────────────────────────────

def run_mqtt_bridge(
    models_dir: str = "models",
    historical_data_path: Optional[str] = None,
    config_path: str = "config/config.yaml",
    update_interval_min: int = 60,
) -> None:
    """
    Inicia el bridge MQTT entre el modelo y el ESP32.
    Escucha lecturas del sensor y publica recomendaciones de riego.
    """
    from loguru import logger

    config = load_config(config_path)
    logger.info("Iniciando MQTT bridge para ESP32...")

    predictor = get_predictor(models_dir, historical_data_path, config_path)
    mqtt      = MQTTIrrigationClient(config)

    if not mqtt.connect():
        logger.error("No se pudo conectar al broker MQTT.")
        sys.exit(1)

    def on_sensor_data(data: Dict) -> None:
        """Callback: cuando llega lectura del sensor, predecir y publicar."""
        logger.info(f"Datos del sensor recibidos: {data}")
        try:
            result = predictor.predict_realtime(data)
            mqtt.publish_prediction(result)

            # Actualizar contexto si hay humedad real
            actual_hum = data.get("Humedad_mm") or data.get("hum")
            if actual_hum:
                predictor.update_historical_context(data, float(actual_hum))

        except Exception as e:
            logger.error(f"Error procesando datos del sensor: {e}")

    mqtt.subscribe_to_sensors(callback=on_sensor_data)
    logger.info(f"Escuchando sensores en: {config['esp32']['mqtt_topic_sensor']}")
    logger.info(f"Publicando en:          {config['esp32']['mqtt_topic_irrigation']}")
    logger.info(f"Actualización periódica: cada {update_interval_min} minutos")
    logger.info("Presiona Ctrl+C para detener.")

    try:
        last_periodic = time.time()
        while True:
            # Publicación periódica aunque no haya datos nuevos
            now = time.time()
            if (now - last_periodic) >= update_interval_min * 60:
                try:
                    # Predicción con la última fecha disponible
                    last_date = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
                    result = predictor.predict_realtime({"FECHA": last_date})
                    mqtt.publish_prediction(result)
                    last_periodic = now
                    logger.info("Predicción periódica publicada.")
                except Exception as e:
                    logger.warning(f"Error en publicación periódica: {e}")

            time.sleep(10)

    except KeyboardInterrupt:
        logger.info("\nMQTT bridge detenido.")
        mqtt.disconnect()


# ─────────────────────────────────────────────────────────────
# DEMO INTERACTIVA
# ─────────────────────────────────────────────────────────────

def run_demo(
    models_dir: str = "models",
    historical_data_path: Optional[str] = None,
    config_path: str = "config/config.yaml",
) -> None:
    """
    Demo interactiva: pide datos al usuario por consola y genera predicción.
    """
    from loguru import logger

    print("\n" + "=" * 60)
    print("  PREDICTOR DE HUMEDAD DEL SUELO — MODO DEMO")
    print("=" * 60)
    print("  Ingresa los datos meteorológicos actuales.\n")

    try:
        fecha  = input("  Fecha (YYYY-MM-DD) [hoy]: ").strip()
        if not fecha:
            fecha = datetime.now().strftime("%Y-%m-%d")

        precip = input("  Precipitación (mm) [0.0]: ").strip()
        precip = float(precip) if precip else 0.0

        temp = input("  Temperatura media (°C) [15.0]: ").strip()
        temp = float(temp) if temp else 15.0

        rs = input("  Radiación solar (MJ/m²/día) [15.0]: ").strip()
        rs = float(rs) if rs else 15.0

        ws = input("  Velocidad del viento (km/h) [5.0]: ").strip()
        ws = float(ws) if ws else 5.0

        result = run_single_prediction(
            fecha=fecha,
            precip=precip,
            temp=temp,
            rs=rs,
            ws=ws,
            models_dir=models_dir,
            historical_data_path=historical_data_path,
            config_path=config_path,
        )
        return result

    except (ValueError, EOFError) as e:
        print(f"\nError en la entrada: {e}")
        return {}


# ─────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Predicción de humedad del suelo y recomendación de riego.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )

    # Modos de operación
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument("--serve",  action="store_true", help="Iniciar servidor REST (FastAPI)")
    mode_group.add_argument("--mqtt",   action="store_true", help="Iniciar bridge MQTT para ESP32")
    mode_group.add_argument("--demo",   action="store_true", help="Modo demo interactivo")
    mode_group.add_argument("--input",  type=str,            help="CSV con nuevas observaciones")
    mode_group.add_argument("--json",   type=str,            help='JSON con una observación: \'{"FECHA":...}\'')

    # Datos del sensor (para predicción directa)
    parser.add_argument("--date",   type=str,   default=datetime.now().strftime("%Y-%m-%d"),
                        help="Fecha de la observación (YYYY-MM-DD)")
    parser.add_argument("--precip", type=float, default=0.0,  help="Precipitación (mm)")
    parser.add_argument("--temp",   type=float, default=15.0, help="Temperatura media (°C)")
    parser.add_argument("--rs",     type=float, default=15.0, help="Radiación solar (MJ/m²/día)")
    parser.add_argument("--ws",     type=float, default=5.0,  help="Velocidad del viento (km/h)")

    # Configuración del sistema
    parser.add_argument("--models",     type=str, default="models",
                        help="Directorio con modelos entrenados")
    parser.add_argument("--historical", type=str, default=None,
                        help="CSV histórico para puente temporal (recomendado)")
    parser.add_argument("--config",     type=str, default="config/config.yaml",
                        help="Ruta al config YAML")
    parser.add_argument("--output",     type=str, default="outputs",
                        help="Directorio de salida para resultados")

    # Opciones del servidor
    parser.add_argument("--host",     type=str, default="0.0.0.0", help="Host del servidor API")
    parser.add_argument("--port",     type=int, default=8000,      help="Puerto del servidor API")
    parser.add_argument("--interval", type=int, default=60,
                        help="Intervalo de actualización MQTT (minutos)")

    # Flags
    parser.add_argument("--no-save",  action="store_true", help="No guardar resultado en JSON")
    parser.add_argument("--no-plot",  action="store_true", help="No generar gráfica")

    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()

    # Setup logger
    config = load_config(args.config)
    setup_logger(
        log_dir=config["paths"]["logs"],
        level=config["logging"]["level"],
    )
    from loguru import logger

    # Verificar que los modelos existen
    models_path = Path(args.models)
    if not models_path.exists() or not list(models_path.glob("*.pkl")):
        print(
            f"\n❌ No se encontraron modelos en: {args.models}\n"
            f"   Ejecuta primero: python train.py\n"
            f"   O con datos sintéticos: python train.py --generate-synthetic\n"
        )
        sys.exit(1)

    # ── MODO: Servidor REST ──
    if args.serve:
        run_api_server(
            models_dir=args.models,
            historical_data_path=args.historical,
            config_path=args.config,
            host=args.host,
            port=args.port,
        )

    # ── MODO: Bridge MQTT ──
    elif args.mqtt:
        run_mqtt_bridge(
            models_dir=args.models,
            historical_data_path=args.historical,
            config_path=args.config,
            update_interval_min=args.interval,
        )

    # ── MODO: Demo interactivo ──
    elif args.demo:
        run_demo(
            models_dir=args.models,
            historical_data_path=args.historical,
            config_path=args.config,
        )

    # ── MODO: Lote desde CSV ──
    elif args.input:
        results = run_batch_prediction(
            input_csv=args.input,
            models_dir=args.models,
            historical_data_path=args.historical,
            config_path=args.config,
            output_dir=args.output,
        )
        print(f"\n✅ {len(results)} predicciones completadas.")

    # ── MODO: JSON directo ──
    elif args.json:
        try:
            data = json.loads(args.json)
            result = run_single_prediction(
                fecha=data.get("FECHA", args.date),
                precip=data.get("PRECIP", args.precip),
                temp=data.get("TEMP", args.temp),
                rs=data.get("RS", args.rs),
                ws=data.get("WS", args.ws),
                models_dir=args.models,
                historical_data_path=args.historical,
                config_path=args.config,
                save_output=not args.no_save,
                plot_result=not args.no_plot,
                output_dir=args.output,
            )
        except json.JSONDecodeError as e:
            print(f"❌ JSON inválido: {e}")
            sys.exit(1)

    # ── MODO: Predicción directa (por defecto) ──
    else:
        result = run_single_prediction(
            fecha=args.date,
            precip=args.precip,
            temp=args.temp,
            rs=args.rs,
            ws=args.ws,
            models_dir=args.models,
            historical_data_path=args.historical,
            config_path=args.config,
            save_output=not args.no_save,
            plot_result=not args.no_plot,
            output_dir=args.output,
        )
