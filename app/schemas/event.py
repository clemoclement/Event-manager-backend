from datetime import  date as Date, time as Time
from pydantic import BaseModel , Field
class EventCreate(BaseModel) :
    title:  str = Field(min_length=3)
    description: str
    date: Date 
    time: Time
    venue: str
    available_seats: int = Field(ge=0)
    organizer_id: str


class EventUpdate(BaseModel) :
    title: str | None = Field(default=None, min_length=3)
    description: str | None = None
    date : Date | None = None
    time : Time | None = None
    venue: str | None = None
    available_seats: int | None = Field(default=None, ge=0)

