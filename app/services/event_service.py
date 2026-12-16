
from datetime import date, datetime, time, timezone

from app.core.firebase import db


def prepare_event_data(event_data: dict):
    """Convert Python date and time values into Firestore-compatible strings."""
    prepared_data = {}

    for key, value in event_data.items():
        if isinstance(value, (date, time)):
            prepared_data[key] = value.isoformat()
        else:
            prepared_data[key] = value

    return prepared_data


def create_event(event_data: dict, organizer_id: str):
    event_data = prepare_event_data(event_data)
    event_data["organizer_id"] = organizer_id
    event_data["created_at"] = datetime.now(timezone.utc)

    doc_ref = db.collection("events").document()
    doc_ref.set(event_data)

    return doc_ref.id


def get_event(event_id: str):
    doc = db.collection("events").document(event_id).get()

    if not doc.exists:
        return None

    event = doc.to_dict()
    event["id"] = doc.id

    return event


def update_event(event_id: str, event_data: dict, organizer_id: str):
    event_data = prepare_event_data(event_data)

    doc_ref = db.collection("events").document(event_id)
    doc = doc_ref.get()

    if not doc.exists:
        return False

    if doc.to_dict().get("organizer_id") != organizer_id:
        return False

    doc_ref.update(event_data)
    return True


def delete_event(event_id: str, organizer_id: str):
    doc_ref = db.collection("events").document(event_id)
    doc = doc_ref.get()

    if not doc.exists:
        return False

    if doc.to_dict().get("organizer_id") != organizer_id:
        return False

    doc_ref.delete()
    return True
