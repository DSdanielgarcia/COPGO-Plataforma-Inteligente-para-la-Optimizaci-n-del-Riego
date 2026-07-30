"""
utils/logger.py
Configuración centralizada de logging con Loguru.
"""
import sys
from pathlib import Path
from loguru import logger


def setup_logger(
    log_dir: str = "logs",
    level: str = "INFO",
    rotation: str = "10 MB",
    retention: str = "30 days",
) -> None:
    """
    Configura el logger global del proyecto.

    Args:
        log_dir: Directorio donde guardar los logs.
        level: Nivel de logging (DEBUG, INFO, WARNING, ERROR).
        rotation: Cuándo rotar el archivo de log.
        retention: Cuánto tiempo mantener logs antiguos.
    """
    log_path = Path(log_dir)
    log_path.mkdir(parents=True, exist_ok=True)

    # Eliminar handlers por defecto
    logger.remove()

    # Handler de consola con colores
    logger.add(
        sys.stdout,
        level=level,
        format=(
            "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{line}</cyan> — "
            "<level>{message}</level>"
        ),
        colorize=True,
    )

    # Handler de archivo
    logger.add(
        log_path / "modelo_{time:YYYY-MM-DD}.log",
        level=level,
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{line} — {message}",
        rotation=rotation,
        retention=retention,
        encoding="utf-8",
    )

    logger.info(f"Logger inicializado. Logs guardando en: {log_path}")


def get_logger(name: str):
    """
    Retorna un logger con el nombre del módulo.

    Args:
        name: Nombre del módulo (__name__).

    Returns:
        Logger configurado.
    """
    return logger.bind(name=name)


# ── Inicializar por defecto si se importa directamente ──
if __name__ == "__main__":
    setup_logger()
    log = get_logger(__name__)
    log.info("Logger funcionando correctamente")
    log.debug("Mensaje debug")
    log.warning("Advertencia de prueba")
