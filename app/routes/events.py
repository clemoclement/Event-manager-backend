from fastapi import APIRouter, Depends, HTTPException
from app.core.auth import get_current_user, require_organizer
from app.schemas.event import EventCreate, EventUpdate
from app.services.event_service import list_events, get_event, create_event, update_event, delete_event
from datetime import datetime, timezone

router = APIRouter(prefix="/events", tags=["events"])

@router.get("/")
def get_all_events():
    return list_events()

@router.get("/{event_id}")
def get_one_event(event_id: str):
    e = get_event(event_id)
    if not e:
        raise HTTPException(404, "Event not found")
    return e

@router.post("/", dependencies=[Depends(require_organizer)])
def create_new_event(payload: EventCreate, uid: str = Depends(require_organizer)):
    data = payload.model_dump()
    data["created_at"] = datetime.now(timezone.utc).isoformat()
    return create_event(data, organizer_id=uid)

@router.put("/{event_id}", dependencies=[Depends(require_organizer)])
def update_one_event(event_id: str, payload: EventUpdate):
    return update_event(event_id, payload.model_dump(exclude_unset=True))

@router.delete("/{event_id}", dependencies=[Depends(require_organizer)])
def delete_one_event(event_id: str):
    delete_event(event_id)
    return {"message": "Deleted"}
