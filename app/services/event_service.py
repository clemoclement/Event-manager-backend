
from datetime import date, datetime, time, timezone

from google.cloud import firestore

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
    """Create a new event owned by the authenticated organizer."""

    event_data = prepare_event_data(event_data)

    event_data["organizer_id"] = organizer_id
    event_data["created_at"] = datetime.now(timezone.utc)

    doc_ref = db.collection("events").document()
    doc_ref.set(event_data)

    return doc_ref.id


def list_events():
    """Return events that are not being deleted."""

    docs = db.collection("events").stream()
    events = []

    for doc in docs:
        event = doc.to_dict()

        if event.get("deleting") is True:
            continue

        event["id"] = doc.id
        events.append(event)

    return events


def get_event(event_id: str):
    """Retrieve an event unless it is missing or being deleted."""

    doc = db.collection("events").document(event_id).get()

    if not doc.exists:
        return None

    event = doc.to_dict()

    if event.get("deleting") is True:
        return None

    event["id"] = doc.id

    return event


@firestore.transactional
def update_event_transaction(
    transaction,
    doc_ref,
    event_data,
    organizer_id
):
    """Update an event while protecting ownership, times and RSVP capacity."""

    doc = doc_ref.get(transaction=transaction)

    if not doc.exists:
        return "not_found"

    current_event = doc.to_dict()

    if current_event.get("organizer_id") != organizer_id:
        return "forbidden"

    if current_event.get("deleting") is True:
        return "deleting"

    # Validate the combined times, including unchanged existing values.
    start_time = event_data.get(
        "start_time",
        current_event.get("start_time")
    )
    end_time = event_data.get(
        "end_time",
        current_event.get("end_time")
    )

    if start_time is not None and end_time is not None:
        try:
            if isinstance(start_time, str):
                start_time = time.fromisoformat(start_time)

            if isinstance(end_time, str):
                end_time = time.fromisoformat(end_time)

            if end_time <= start_time:
                return "invalid_time_range"

        except (ValueError, TypeError):
            return "invalid_time_range"

    # Prevent capacity from dropping below existing Going RSVPs.
    if "capacity" in event_data:
        rsvp_collection = doc_ref.collection("rsvps")

        going_query = rsvp_collection.where(
            "status",
            "==",
            "Going"
        )

        going_rsvps = list(transaction.get(going_query))
        going_count = len(going_rsvps)

        if event_data["capacity"] < going_count:
            return "capacity_exceeded"

        event_data["going_count"] = going_count

    transaction.update(doc_ref, event_data)

    return "updated"


def update_event(event_id: str, event_data: dict, organizer_id: str):
    """Update an event only if the organizer owns it and its data is valid."""

    # Work with a copy so the caller's dictionary is not modified.
    updates = dict(event_data)

    # Ownership and creation timestamps must never be changed through updates.
    updates.pop("organizer_id", None)
    updates.pop("created_at", None)

    updates = prepare_event_data(updates)

    doc_ref = db.collection("events").document(event_id)
    transaction = db.transaction()

    return update_event_transaction(
        transaction,
        doc_ref,
        updates,
        organizer_id
    )


@firestore.transactional
def mark_event_for_deletion(
    transaction,
    doc_ref,
    organizer_id
):
    """Mark an event for deletion after verifying its owner."""

    doc = doc_ref.get(transaction=transaction)

    if not doc.exists:
        return "not_found"

    event_data = doc.to_dict()

    if event_data.get("organizer_id") != organizer_id:
        return "forbidden"

    # An already-marked event can still be deleted again.
    if event_data.get("deleting") is not True:
        transaction.update(
            doc_ref,
            {"deleting": True}
        )

    return "ready"


def delete_event(event_id: str, organizer_id: str):
    """Safely delete an event and all its RSVP subcollection records."""

    doc_ref = db.collection("events").document(event_id)
    transaction = db.transaction()

    deletion_status = mark_event_for_deletion(
        transaction,
        doc_ref,
        organizer_id
    )

    if deletion_status != "ready":
        return deletion_status

    # Recursive deletion also removes documents in the RSVP subcollection.
    db.recursive_delete(doc_ref)

    return "deleted"
