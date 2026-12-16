from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel


class RSVPCreate(BaseModel):
    event_id: str
    status: Literal["Going", "Interested"]
    event_title: Optional[str] = None
    event_date: Optional[datetime] = None
    event_venue: Optional[str] = None


class RSVPOut(BaseModel):
    event_id: str
    status: str
    created_at: datetime
    event_title: Optional[str] = None
    event_date: Optional[datetime] = None
    event_venue: Optional[str] = None
    model_config = {"from_attributes": True}


class RSVPStatus(BaseModel):
    status: Optional[str] = None


class AttendeeOut(BaseModel):
    user_id: str
    status: str
    model_config = {"from_attributes": True}


class SummaryOut(BaseModel):
    upcoming: int
    attended: int
    interested: int
    next_event: Optional[RSVPOut] = None


class EventCounts(BaseModel):
    event_id: str
    attending: int
    interested: int