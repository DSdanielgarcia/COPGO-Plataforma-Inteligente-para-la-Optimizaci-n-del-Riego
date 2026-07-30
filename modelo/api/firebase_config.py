import os

import firebase_admin
from dotenv import load_dotenv
from firebase_admin import credentials, firestore

from src.core.paths import MODEL_ROOT, resolve_relative_to_model_root


load_dotenv(MODEL_ROOT / ".env")

firebase_relative = os.getenv(
    "FIREBASE_CREDENTIALS",
    "api/app3-bf300-firebase-adminsdk-fbsvc-48a2b5b1b8.json",
)
firebase_path = resolve_relative_to_model_root(firebase_relative)

if not firebase_path.exists():
    raise FileNotFoundError(
        f"No se encontro el archivo de credenciales Firebase: {firebase_path}. "
        "Configura FIREBASE_CREDENTIALS en modelo/.env"
    )

if not firebase_admin._apps:
    cred = credentials.Certificate(str(firebase_path))
    firebase_admin.initialize_app(cred)

db = firestore.client()
