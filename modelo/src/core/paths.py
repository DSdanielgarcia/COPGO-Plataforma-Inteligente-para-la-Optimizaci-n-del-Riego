from pathlib import Path


MODEL_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = MODEL_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
MODELS_DIR = MODEL_ROOT / "models"
CONFIG_DIR = MODEL_ROOT / "config"
OUTPUTS_DIR = MODEL_ROOT / "outputs"
LOGS_DIR = MODEL_ROOT / "logs"

DATASET_PATH = RAW_DATA_DIR / "dataset.csv"
CONFIG_PATH = CONFIG_DIR / "config.yaml"


def ensure_dirs() -> None:
    for path in [
        DATA_DIR,
        RAW_DATA_DIR,
        PROCESSED_DATA_DIR,
        MODELS_DIR,
        OUTPUTS_DIR,
        LOGS_DIR,
    ]:
        path.mkdir(parents=True, exist_ok=True)


def resolve_model_path(filename: str) -> Path:
    return MODELS_DIR / filename


def resolve_relative_to_model_root(relative_path: str) -> Path:
    return MODEL_ROOT / relative_path
