from datetime import datetime, timezone
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from auth import get_current_user_id
from database import get_db
from models import RSVP
from schemas import (
    AttendeeOut, EventCounts, RSVPCreate, RSVPOut, RSVPStatus, SummaryOut,
)

router = APIRouter(prefix="/api", tags=["RSVP"])


def _naive_utc(value):
    """SQLite stores naive datetimes, so we always store UTC without tzinfo."""
    if value is not None and value.tzinfo is not None:
        value = value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


@router.post("/rsvp", status_code=201)
def save_rsvp(
    data: RSVPCreate,
    response: Response,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Save an RSVP, or switch it between Going and Interested."""
    details = {
        "event_title": data.event_title,
        "event_date": _naive_utc(data.event_date),
        "event_venue": data.event_venue,
    }
    rsvp = db.query(RSVP).filter_by(user_id=user_id, event_id=data.event_id).first()
    if rsvp:
        if rsvp.status == data.status:
            raise HTTPException(status_code=409, detail=f"You already RSVPed as {data.status}")
        rsvp.status = data.status
        for key, value in details.items():
            if value is not None:
                setattr(rsvp, key, value)
        db.commit()
        response.status_code = 200
        return {"message": "RSVP updated"}
    db.add(RSVP(user_id=user_id, event_id=data.event_id, status=data.status, **details))
    db.commit()
    return {"message": "RSVP saved"}


@router.delete("/rsvp/{event_id}")
def cancel_rsvp(
    event_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Cancel the current user's RSVP for an event."""
    db.query(RSVP).filter_by(user_id=user_id, event_id=event_id).delete()
    db.commit()
    return {"message": "RSVP cancelled"}


@router.get("/rsvp/{event_id}", response_model=RSVPStatus)
def rsvp_status(
    event_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """The current user's status for one event (null if none)."""
    rsvp = db.query(RSVP).filter_by(user_id=user_id, event_id=event_id).first()
    return {"status": rsvp.status if rsvp else None}


@router.get("/my-rsvps", response_model=List[RSVPOut])
def my_rsvps(
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """All RSVPs of the current user, soonest event first."""
    return db.query(RSVP).filter_by(user_id=user_id).order_by(RSVP.event_date).all()


@router.get("/my-rsvps/summary", response_model=SummaryOut)
def my_rsvps_summary(
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Counts and next event for the My RSVPs page."""
    now = _now()
    rsvps = db.query(RSVP).filter_by(user_id=user_id).all()
    going = [r for r in rsvps if r.status == "Going" and r.event_date]
    upcoming = [r for r in going if r.event_date >= now]
    attended = [r for r in going if r.event_date < now]
    interested = [r for r in rsvps if r.status == "Interested"]
    next_event = min(upcoming, key=lambda r: r.event_date, default=None)
    return {
        "upcoming": len(upcoming),
        "attended": len(attended),
        "interested": len(interested),
        "next_event": next_event,
    }


@router.get("/events/{event_id}/counts", response_model=EventCounts)
def event_counts(
    event_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Attending and interested counts for one event (Organizer page)."""
    query = db.query(RSVP).filter_by(event_id=event_id)
    return {
        "event_id": event_id,
        "attending": query.filter_by(status="Going").count(),
        "interested": query.filter_by(status="Interested").count(),
    }


@router.get("/events/{event_id}/rsvps", response_model=List[AttendeeOut])
def event_attendees(
    event_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Everyone who RSVPed to an event (AttendeeList).
    TODO: restrict to organizers once Member 1's roles are ready."""
    return db.query(RSVP).filter_by(event_id=event_id).all()