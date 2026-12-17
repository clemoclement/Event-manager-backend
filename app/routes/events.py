from fastapi import APIRouter, Depends, HTTPException, status

from app.core.auth import get_current_user, require_organizer
from app.core.firebase import db
from app.schemas.event import EventCreate, EventUpdate
from app.services import event_service

router = APIRouter(prefix="/events", tags=["Events"])

@router.get("/")
def list_events():
    return event_service.list_events()

@router.post("/", status_code=status.HTTP_201_CREATED)
def create_event(
    event: EventCreate,
    organizer_id: str = Depends(require_organizer)  # FIX 5: organizers only
):
    event_id = event_service.create_event(event.model_dump(), organizer_id)
    return {"message": "Event created!", "id": event_id}

@router.get("/{event_id}")
def get_one_event(event_id: str):
    event = event_service.get_event(event_id)
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found")
    return event

@router.put("/{event_id}")
def update_existing_event(
    event_id: str,
    event_data: EventUpdate,
    organizer_id: str = Depends(require_organizer)
):
    updates = event_data.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=400, detail="Provide at least one field to update")

    event = event_service.get_event(event_id)
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found")

    if event.get("organizer_id") != organizer_id:
        raise HTTPException(status_code=403, detail="You cannot edit another organizer's event")

    event_service.update_event(event_id, updates, organizer_id)
    return {"message": "Event updated successfully"}

@router.delete("/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_existing_event(
    event_id: str,
    organizer_id: str = Depends(require_organizer)
):
    event = event_service.get_event(event_id)
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found")

    if event.get("organizer_id") != organizer_id:
        raise HTTPException(status_code=403, detail="You cannot delete another organizer's event")

    event_service.delete_event(event_id, organizer_id)
    return None
