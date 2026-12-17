from pydantic import BaseModel, field_validator
from typing import Optional

def _not_blank(v: str, name: str):
    if v is None or not str(v).strip():
        raise ValueError(f"{name} cannot be empty or whitespace-only")
    return str(v).strip()

class EventCreate(BaseModel):
    title: str
    description: str
    category: str
    venue: str
    date: str

    _v_title = field_validator("title")(lambda v: _not_blank(v, "title"))
    _v_desc = field_validator("description")(lambda v: _not_blank(v, "description"))
    _v_cat = field_validator("category")(lambda v: _not_blank(v, "category"))
    _v_venue = field_validator("venue")(lambda v: _not_blank(v, "venue"))

class EventUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    venue: Optional[str] = None
    date: Optional[str] = None
    
