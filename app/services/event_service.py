from app.core.firebase import db

COL = "events"

def list_events():
    docs = db.collection(COL).stream()
    return [{"id": d.id, **d.to_dict()} for d in docs]

def get_event(event_id: str):
    doc = db.collection(COL).document(event_id).get()
    return {"id": doc.id, **doc.to_dict()} if doc.exists else None

def create_event(data: dict, organizer_id: str):
    data["organizer_id"] = organizer_id
    _, ref = db.collection(COL).add(data)
    return {"id": ref.id, **data}

def update_event(event_id: str, data: dict):
    # Prevent updates to protected fields
    data.pop("organizer_id", None)
    data.pop("created_at", None)
    # Drop None / blank values
    data = {k: v for k, v in data.items() if v is not None}
    db.collection(COL).document(event_id).update(data)
    return get_event(event_id)

def delete_event(event_id: str):
    db.collection(COL).document(event_id).delete()
    return True
