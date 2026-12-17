
from datetime import datetime, timezone
from enum import Enum

from fastapi import APIRouter, Depends, HTTPException, status
from google.cloud import firestore
from pydantic import BaseModel

from app.core.auth import get_current_user
from app.core.firebase import db


router = APIRouter(tags=["RSVPs"])


class RSVPStatus(str, Enum):
    GOING = "Going"
    INTERESTED = "Interested"


class RSVPCreate(BaseModel):
    status: RSVPStatus


def get_event_reference(event_id: str):
    return db.collection("events").document(event_id)


def get_rsvp_collection(event_id: str):
    return get_event_reference(event_id).collection("rsvps")


def get_my_rsvp(event_id: str, uid: str):
    return get_rsvp_collection(event_id).document(uid)


def get_existing_event(event_id: str):
    """Retrieve an event and reject missing or deleting events."""

    event_doc = get_event_reference(event_id).get()

    if not event_doc.exists:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event not found"
        )

    event = event_doc.to_dict()

    if event.get("deleting") is True:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This event is being deleted"
        )

    event["id"] = event_doc.id

    return event


def get_going_count(transaction, rsvp_collection):
    """Count current Going RSVPs within a transaction."""

    going_query = rsvp_collection.where(
        "status",
        "==",
        RSVPStatus.GOING.value
    )

    return len(list(transaction.get(going_query)))


def check_event_exists(event_snapshot):
    """Validate an event read inside a Firestore transaction."""

    if not event_snapshot.exists:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event not found"
        )

    event_data = event_snapshot.to_dict()

    if event_data.get("deleting") is True:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This event is being deleted and cannot accept RSVP changes"
        )

    return event_data


def check_event_access(event, uid):
    """Allow only organizers or the event owner to view attendee data."""

    user_doc = db.collection("users").document(uid).get()

    is_global_organizer = (
        user_doc.exists
        and user_doc.to_dict().get("role") == "organizer"
    )

    is_event_owner = event.get("organizer_id") == uid

    if not is_global_organizer and not is_event_owner:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not allowed to view this event's attendee data"
        )


@firestore.transactional
def create_rsvp_transaction(
    transaction,
    event_ref,
    rsvp_ref,
    rsvp_data,
    requested_status
):
    """Create an RSVP while enforcing event capacity."""

    event_snapshot = event_ref.get(transaction=transaction)
    event_data = check_event_exists(event_snapshot)

    existing_rsvp = rsvp_ref.get(transaction=transaction)

    if existing_rsvp.exists:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You already have an RSVP for this event. Update it instead."
        )

    if requested_status == RSVPStatus.GOING.value:
        going_count = get_going_count(
            transaction,
            rsvp_ref.parent
        )

        capacity = event_data.get("capacity")

        if capacity is not None and going_count >= capacity:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This event has reached its attendance capacity"
            )

        transaction.set(
            event_ref,
            {"going_count": going_count + 1},
            merge=True
        )

    rsvp_data["event_date"] = str(event_data.get("date", ""))

    transaction.set(rsvp_ref, rsvp_data)


@firestore.transactional
def update_rsvp_transaction(
    transaction,
    event_ref,
    rsvp_ref,
    requested_status,
    updated_at
):
    """Update an RSVP and maintain the Going attendance count."""

    event_snapshot = event_ref.get(transaction=transaction)
    event_data = check_event_exists(event_snapshot)

    existing_rsvp = rsvp_ref.get(transaction=transaction)

    if not existing_rsvp.exists:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="You have not RSVPed to this event yet"
        )

    rsvp_data = existing_rsvp.to_dict()
    old_status = rsvp_data.get("status")

    if old_status != requested_status and (
        old_status == RSVPStatus.GOING.value
        or requested_status == RSVPStatus.GOING.value
    ):
        going_count = get_going_count(
            transaction,
            rsvp_ref.parent
        )

        new_count = going_count

        if old_status == RSVPStatus.GOING.value:
            new_count -= 1

        if requested_status == RSVPStatus.GOING.value:
            new_count += 1

        capacity = event_data.get("capacity")

        if capacity is not None and new_count > capacity:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This event has reached its attendance capacity"
            )

        transaction.set(
            event_ref,
            {"going_count": new_count},
            merge=True
        )

    transaction.update(
        rsvp_ref,
        {
            "status": requested_status,
            "event_date": str(event_data.get("date", "")),
            "updated_at": updated_at
        }
    )


@firestore.transactional
def delete_rsvp_transaction(
    transaction,
    event_ref,
    rsvp_ref
):
    """Cancel an RSVP and update attendance when necessary."""

    event_snapshot = event_ref.get(transaction=transaction)
    check_event_exists(event_snapshot)

    existing_rsvp = rsvp_ref.get(transaction=transaction)

    if not existing_rsvp.exists:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="You do not have an RSVP to cancel"
        )

    rsvp_data = existing_rsvp.to_dict()

    if rsvp_data.get("status") == RSVPStatus.GOING.value:
        going_count = get_going_count(
            transaction,
            rsvp_ref.parent
        )

        transaction.set(
            event_ref,
            {"going_count": max(going_count - 1, 0)},
            merge=True
        )

    transaction.delete(rsvp_ref)


@router.post(
    "/events/{event_id}/rsvps",
    status_code=status.HTTP_201_CREATED
)
def create_rsvp(
    event_id: str,
    body: RSVPCreate,
    uid: str = Depends(get_current_user)
):
    event_ref = get_event_reference(event_id)
    rsvp_ref = get_my_rsvp(event_id, uid)

    now = datetime.now(timezone.utc).isoformat()

    rsvp_data = {
        "user_id": uid,
        "status": body.status.value,
        "created_at": now,
        "updated_at": now
    }

    transaction = db.transaction()

    create_rsvp_transaction(
        transaction,
        event_ref,
        rsvp_ref,
        rsvp_data,
        body.status.value
    )

    return {
        "message": "RSVP saved successfully",
        "status": body.status.value
    }


@router.put("/events/{event_id}/rsvps/me")
def update_my_rsvp(
    event_id: str,
    body: RSVPCreate,
    uid: str = Depends(get_current_user)
):
    event_ref = get_event_reference(event_id)
    rsvp_ref = get_my_rsvp(event_id, uid)

    transaction = db.transaction()

    update_rsvp_transaction(
        transaction,
        event_ref,
        rsvp_ref,
        body.status.value,
        datetime.now(timezone.utc).isoformat()
    )

    return {
        "message": "RSVP updated successfully",
        "status": body.status.value
    }


@router.delete("/events/{event_id}/rsvps/me")
def delete_my_rsvp(
    event_id: str,
    uid: str = Depends(get_current_user)
):
    event_ref = get_event_reference(event_id)
    rsvp_ref = get_my_rsvp(event_id, uid)

    transaction = db.transaction()

    delete_rsvp_transaction(
        transaction,
        event_ref,
        rsvp_ref
    )

    return {
        "message": "RSVP cancelled successfully"
    }


@router.get("/events/{event_id}/rsvps/me")
def get_my_event_rsvp(
    event_id: str,
    uid: str = Depends(get_current_user)
):
    get_existing_event(event_id)

    rsvp = get_my_rsvp(event_id, uid).get()

    if not rsvp.exists:
        return {"status": None}

    return rsvp.to_dict()


@router.get("/events/{event_id}/rsvps")
def list_event_rsvps(
    event_id: str,
    uid: str = Depends(get_current_user)
):
    event = get_existing_event(event_id)
    check_event_access(event, uid)

    docs = get_rsvp_collection(event_id).stream()

    return [
        {"id": doc.id, **doc.to_dict()}
        for doc in docs
    ]


@router.get("/events/{event_id}/rsvps/summary")
def rsvp_summary(
    event_id: str,
    uid: str = Depends(get_current_user)
):
    event = get_existing_event(event_id)
    check_event_access(event, uid)

    docs = get_rsvp_collection(event_id).stream()

    going = 0
    interested = 0

    for doc in docs:
        rsvp_status = doc.to_dict().get("status")

        if rsvp_status == RSVPStatus.GOING.value:
            going += 1
        elif rsvp_status == RSVPStatus.INTERESTED.value:
            interested += 1

    return {
        "event_id": event_id,
        "going": going,
        "interested": interested,
        "total": going + interested
    }


# Dashboard-compatible RSVP endpoints using the existing nested Firestore data.


class DashboardRSVPCreate(BaseModel):
    event_id: str
    status: RSVPStatus


def parse_event_datetime(value):
    """Convert an event date into a timezone-aware datetime."""
    if not value:
        return None

    try:
        if isinstance(value, datetime):
            parsed = value
        else:
            parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))

        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)

        return parsed.astimezone(timezone.utc)

    except (ValueError, TypeError):
        return None


def format_dashboard_rsvp(event_id, event, rsvp):
    """Combine RSVP information with its event details."""
    return {
        "event_id": event_id,
        "status": rsvp.get("status"),
        "user_id": rsvp.get("user_id"),
        "event_title": event.get("title"),
        "event_date": event.get("date"),
        "event_venue": event.get("venue"),
        "created_at": rsvp.get("created_at"),
    }


@router.post("/api/rsvp", status_code=status.HTTP_201_CREATED)
def save_dashboard_rsvp(
    body: DashboardRSVPCreate,
    uid: str = Depends(get_current_user)
):
    event_ref = get_event_reference(body.event_id)
    rsvp_ref = get_my_rsvp(body.event_id, uid)

    existing_rsvp = rsvp_ref.get()

    if existing_rsvp.exists:
        if existing_rsvp.to_dict().get("status") == body.status.value:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="You already RSVPed with this status"
            )

        update_rsvp_transaction(
            db.transaction(),
            event_ref,
            rsvp_ref,
            body.status.value,
            datetime.now(timezone.utc).isoformat()
        )

        return {"message": "RSVP updated successfully"}

    now = datetime.now(timezone.utc).isoformat()

    rsvp_data = {
        "user_id": uid,
        "status": body.status.value,
        "created_at": now,
        "updated_at": now,
    }

    create_rsvp_transaction(
        db.transaction(),
        event_ref,
        rsvp_ref,
        rsvp_data,
        body.status.value
    )

    return {"message": "RSVP saved successfully"}


@router.delete("/api/rsvp/{event_id}")
def cancel_dashboard_rsvp(
    event_id: str,
    uid: str = Depends(get_current_user)
):
    delete_rsvp_transaction(
        db.transaction(),
        get_event_reference(event_id),
        get_my_rsvp(event_id, uid)
    )

    return {"message": "RSVP cancelled successfully"}


@router.get("/api/rsvp/{event_id}")
def get_dashboard_rsvp_status(
    event_id: str,
    uid: str = Depends(get_current_user)
):
    get_existing_event(event_id)

    rsvp = get_my_rsvp(event_id, uid).get()

    if not rsvp.exists:
        return {"status": None}

    return {"status": rsvp.to_dict().get("status")}


@router.get("/api/my-rsvps")
def get_dashboard_my_rsvps(
    uid: str = Depends(get_current_user)
):
    results = []

    for event_doc in db.collection("events").stream():
        event = event_doc.to_dict()

        if event.get("deleting") is True:
            continue

        rsvp = get_my_rsvp(event_doc.id, uid).get()

        if rsvp.exists:
            results.append(
                format_dashboard_rsvp(
                    event_doc.id,
                    event,
                    rsvp.to_dict()
                )
            )

    results.sort(
        key=lambda item: parse_event_datetime(item.get("event_date"))
        or datetime.max.replace(tzinfo=timezone.utc)
    )

    return results


@router.get("/api/my-rsvps/summary")
def get_dashboard_rsvp_summary(
    uid: str = Depends(get_current_user)
):
    rsvps = get_dashboard_my_rsvps(uid)

    now = datetime.now(timezone.utc)

    going = [
        item for item in rsvps
        if item.get("status") == RSVPStatus.GOING.value
        and parse_event_datetime(item.get("event_date")) is not None
    ]

    upcoming = [
        item for item in going
        if parse_event_datetime(item["event_date"]) >= now
    ]

    attended = [
        item for item in going
        if parse_event_datetime(item["event_date"]) < now
    ]

    interested = [
        item for item in rsvps
        if item.get("status") == RSVPStatus.INTERESTED.value
    ]

    next_event = min(
        upcoming,
        key=lambda item: parse_event_datetime(item["event_date"]),
        default=None
    )

    return {
        "upcoming": len(upcoming),
        "attended": len(attended),
        "interested": len(interested),
        "next_event": next_event,
    }


@router.get("/api/events/{event_id}/counts")
def get_dashboard_event_counts(
    event_id: str,
    uid: str = Depends(get_current_user)
):
    get_existing_event(event_id)

    docs = get_rsvp_collection(event_id).stream()

    attending = 0
    interested = 0

    for doc in docs:
        rsvp_status = doc.to_dict().get("status")

        if rsvp_status == RSVPStatus.GOING.value:
            attending += 1
        elif rsvp_status == RSVPStatus.INTERESTED.value:
            interested += 1

    return {
        "event_id": event_id,
        "attending": attending,
        "interested": interested,
    }


@router.get("/api/events/{event_id}/rsvps")
def get_dashboard_event_attendees(
    event_id: str,
    uid: str = Depends(get_current_user)
):
    event = get_existing_event(event_id)
    check_event_access(event, uid)

    docs = get_rsvp_collection(event_id).stream()

    return [
        {
            "user_id": doc.to_dict().get("user_id"),
            "status": doc.to_dict().get("status"),
            "event_id": event_id,
        }
        for doc in docs
    ]
