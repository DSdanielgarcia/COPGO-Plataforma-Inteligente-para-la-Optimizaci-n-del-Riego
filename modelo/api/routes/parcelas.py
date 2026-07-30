from fastapi import APIRouter, HTTPException
from api.firebase_config import db
from datetime import datetime
import uuid

router = APIRouter(
    prefix="/parcels",
    tags=["Parcels"]
)

# =========================================================
# CREAR PARCELA
# =========================================================

@router.post("/create")
def crear_parcela(data: dict):

    parcela_id = str(uuid.uuid4())

    parcela = {
        "id":             parcela_id,
        "name":           data["nombre"],
        "square_meters":  data["metros_cuadrados"],
        "location": {
            "lat": data["lat"],
            "lon": data["lon"]
        },
        "image_url":  data["foto_url"],
        "sensor_id":  data["sensor_id"],
        "deleted":    False,
        "status":     "active",
        "created_at": datetime.utcnow().isoformat()
    }

    db.collection("parcels").document(parcela_id).set(parcela)

    return {
        "ok": True,
        "parcel_id": parcela_id
    }

# =========================================================
# OBTENER TODAS LAS PARCELAS
# =========================================================

@router.get("/")
def listar_parcelas():

    docs = db.collection("parcels").stream()

    parcelas = []

    for doc in docs:
        data = doc.to_dict()
        # Solo incluir si no está marcada como eliminada (o si el campo no existe)
        if data.get("deleted") != True:
            parcelas.append(data)

    return {"parcelas": parcelas}

# =========================================================
# OBTENER PARCELA POR ID
# =========================================================

@router.get("/{parcela_id}")
def obtener_parcela(parcela_id: str):

    doc = db.collection("parcels").document(parcela_id).get()

    if not doc.exists:
        raise HTTPException(
            status_code=404,
            detail=f"Parcela '{parcela_id}' no encontrada"
        )

    return doc.to_dict()

# =========================================================
# OBTENER DASHBOARD DE PARCELA
# =========================================================

@router.get("/{parcela_id}/dashboard")
def obtener_dashboard(parcela_id: str):

    doc = db.collection("dashboards").document(parcela_id).get()

    if not doc.exists:
        raise HTTPException(
            status_code=404,
            detail=f"Dashboard para parcela '{parcela_id}' no encontrado"
        )

    return doc.to_dict()

# =========================================================
# OBTENER ULTIMA PREDICCION DE PARCELA
# =========================================================

@router.get("/{parcela_id}/prediccion")
def obtener_prediccion(parcela_id: str):

    docs = (
        db.collection("parcels")
          .document(parcela_id)
          .collection("predicciones")
          .order_by("timestamp", direction="DESCENDING")
          .limit(1)
          .stream()
    )

    for doc in docs:
        return doc.to_dict()

    raise HTTPException(
        status_code=404,
        detail=f"Sin predicciones para parcela '{parcela_id}'"
    )

# =========================================================
# OBTENER LECTURAS RECIENTES DE PARCELA
# =========================================================

@router.get("/{parcela_id}/lecturas")
def obtener_lecturas(parcela_id: str, limit: int = 20):

    docs = (
        db.collection("parcels")
          .document(parcela_id)
          .collection("lecturas")
          .order_by("timestamp", direction="DESCENDING")
          .limit(limit)
          .stream()
    )

    lecturas = []

    for doc in docs:
        data = doc.to_dict()
        # Convertir timestamp a string si es datetime
        if "timestamp" in data and hasattr(data["timestamp"], "isoformat"):
            data["timestamp"] = data["timestamp"].isoformat()
        lecturas.append(data)

    return {"lecturas": lecturas}

# =========================================================
# ELIMINAR PARCELA
# =========================================================

@router.delete("/{parcela_id}")
def eliminar_parcela(parcela_id: str):

    doc_ref = db.collection("parcels").document(parcela_id)

    if not doc_ref.get().exists:
        raise HTTPException(
            status_code=404,
            detail=f"Parcela '{parcela_id}' no encontrada"
        )

    doc_ref.delete()

    return {
        "ok": True,
        "message": f"Parcela '{parcela_id}' eliminada"
    }