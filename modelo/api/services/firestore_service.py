from firebase_admin import firestore

db = firestore.client()


def guardar_lectura(parcela_id: str, data: dict):

    db.collection("parcels") \
      .document(parcela_id) \
      .collection("sensors") \
      .add(data)


def guardar_prediccion(parcela_id: str, data: dict):

    db.collection("parcels") \
      .document(parcela_id) \
      .collection("predictions") \
      .add(data)


def actualizar_dashboard(parcela_id: str, data: dict):

    db.collection("parcels") \
      .document(parcela_id) \
      .set(data, merge=True)