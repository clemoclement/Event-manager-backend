from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.core.auth import get_current_user
from app.core.firebase import db

router = APIRouter(prefix="/api", tags=["RSVP"])



class RSVPCreate(BaseModel):
    event_id: str
    status: str  
    event_title: Optional[str] = None
    event_date: Optional[datetime] = None
    event_venue: Optional[str] = None

class RSVPOut(BaseModel):
    event_id: str
    status: str
    event_title: Optional[str] = None
    event_date: Optional[datetime] = None
    event_venue: Optional[str] = None
    user_id: str

class RSVPStatus(BaseModel):
    status: Optional[str] = None

class SummaryOut(BaseModel):
    upcoming: int
    attended: int
    interested: int
    next_event: Optional[RSVPOut] = None

class EventCounts(BaseModel):
    event_id: str
    attending: int
    interested: int

class AttendeeOut(BaseModel):
    user_id: str
    status: str
    event_id: str

def _doc_to_rsvp(doc_id, data):
    return {
        "event_id": data.get("event_id"),
        "status": data.get("status"),
        "event_title": data.get("event_title"),
        "event_date": data.get("event_date"),
        "event_venue": data.get("event_venue"),
        "user_id": data.get("user_id"),
    }

@router.post("/rsvp", status_code=201)
def save_rsvp(data: RSVPCreate, user_id: str = Depends(get_current_user)):
    # 1. Find existing RSVP for this user + event
    existing = db.collection("rsvps").where("user_id", "==", user_id).where("event_id", "==", data.event_id).stream()
    for doc in existing:
        if doc.to_dict().get("status") == data.status:
            raise HTTPException(status_code=409, detail=f"You already RSVPed as {data.status}")
        # Update status
        doc.reference.update({"status": data.status, "event_title": data.event_title, "event_venue": data.event_venue})
        return {"message": "RSVP updated"}
    # Create new
    db.collection("rsvps").add({
        "user_id": user_id,
        "event_id": data.event_id,
        "status": data.status,
        "event_title": data.event_title,
        "event_date": data.event_date,
        "event_venue": data.event_venue,
        "created_at": datetime.now(timezone.utc),
    })
    return {"message": "RSVP saved"}

@router.delete("/rsvp/{event_id}")
def cancel_rsvp(event_id: str, user_id: str = Depends(get_current_user)):
    docs = db.collection("rsvps").where("user_id", "==", user_id).where("event_id", "==", event_id).stream()
    for doc in docs:
        doc.reference.delete()
    return {"message": "RSVP cancelled"}

@router.get("/rsvp/{event_id}", response_model=RSVPStatus)
def rsvp_status(event_id: str, user_id: str = Depends(get_current_user)):
    docs = db.collection("rsvps").where("user_id", "==", user_id).where("event_id", "==", event_id).stream()
    for doc in docs:
        return {"status": doc.to_dict().get("status")}
    return {"status": None}

@router.get("/my-rsvps", response_model=List[RSVPOut])
def my_rsvps(user_id: str = Depends(get_current_user)):
    docs = db.collection("rsvps").where("user_id", "==", user_id).stream()
    out = [_doc_to_rsvp(d.id, d.to_dict()) for d in docs]
    out.sort(key=lambda x: x.get("event_date") or datetime.max.replace(tzinfo=timezone.utc))
    return out

@router.get("/my-rsvps/summary", response_model=SummaryOut)
def my_rsvps_summary(user_id: str = Depends(get_current_user)):
    docs = db.collection("rsvps").where("user_id", "==", user_id).stream()
    rsvps = [_doc_to_rsvp(d.id, d.to_dict()) for d in docs]
    now = datetime.now(timezone.utc)
    def _parse(d):
        v = d.get("event_date")
        if v and hasattr(v, "to_datetime"):
            return v.to_datetime().replace(tzinfo=timezone.utc)
        return v
    going = [r for r in rsvps if r["status"] == "Going" and r.get("event_date")]
    upcoming = [r for r in going if _parse(r) and _parse(r) >= now]
    attended = [r for r in going if _parse(r) and _parse(r) < now]
    interested = [r for r in rsvps if r["status"] == "Interested"]
    next_event = min(upcoming, key=lambda r: _parse(r), default=None)
    return {"upcoming": len(upcoming), "attended": len(attended), "interested": len(interested), "next_event": next_event}

@router.get("/events/{event_id}/counts", response_model=EventCounts)
def event_counts(event_id: str, user_id: str = Depends(get_current_user)):
    docs = db.collection("rsvps").where("event_id", "==", event_id).stream()
    attending = interested = 0
    for d in docs:
        if d.to_dict().get("status") == "Going":
            attending += 1
        elif d.to_dict().get("status") == "Interested":
            interested += 1
    return {"event_id": event_id, "attending": attending, "interested": interested}

@router.get("/events/{event_id}/rsvps", response_model=List[AttendeeOut])
def event_attendees(event_id: str, user_id: str = Depends(get_current_user)):
    docs = db.collection("rsvps").where("event_id", "==", event_id).stream()
    return [{"user_id": d.to_dict().get("user_id"), "status": d.to_dict().get("status"), "event_id": event_id} for d in docs]
