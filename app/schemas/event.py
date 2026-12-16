
from datetime import date as Date, time as Time

from pydantic import BaseModel, Field


class EventCreate(BaseModel):
    title: str = Field(min_length=3)
    description: str
    category: str
    date: Date
    start_time: Time
    end_time: Time
    venue: str
    capacity: int = Field(gt=0)


class EventUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3)
    description: str | None = None
    category: str | None = None
    date: Date | None = None
    start_time: Time | None = None
    end_time: Time | None = None
    venue: str | None = None
    capacity: int | None = Field(default=None, gt=0)
