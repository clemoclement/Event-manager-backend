
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware

from app.core.firebase import db
from app.core.auth import get_current_user
from app.schemas.event import EventCreate
from app.services import event_service
from app.routes.events import router as event_router


app = FastAPI()


# Configure frontend communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:3000"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Register event management routes
app.include_router(event_router)


@app.get("/")
def home():
    return {"message": "Backend is working!"}


@app.get("/events")
def get_events():
    docs = db.collection("events").stream()

    events = []

    for doc in docs:
        data = doc.to_dict()
        data["id"] = doc.id
        events.append(data)

    return events


@app.post("/events")
def create_event(
    event: EventCreate,
    organizer_id: str = Depends(get_current_user)
):
    event_id = event_service.create_event(
        event.model_dump(),
        organizer_id
    )

    return {
        "message": "Event created!",
        "id": event_id
    }