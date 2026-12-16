
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import models  # noqa: F401  (registers the tables)
from database import Base, engine
from rsvp_api import router as rsvp_router
# Other members add their routers here:
# from auth_api import router as auth_router
# from events_api import router as events_router

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Event & Workshop RSVP Manager API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],  # add the Vercel URL when deployed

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

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import firebase_admin
from firebase_admin import credentials, firestore

cred = credentials.Certificate("serviceAccountKey.json")
firebase_admin.initialize_app(cred)
db = firestore.client()

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,

    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(rsvp_router)
# app.include_router(auth_router)
# app.include_router(events_router)


# Register event management routes
app.include_router(event_router)



@app.get("/")
def home():
    return {"message": "Backend is working!"}


@app.get("/events")
def get_events():
    docs = db.collection("events").stream()

    events = []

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
    return events

@app.post("/events")
def create_event(event: dict):
    doc_ref = db.collection("events").add(event)
    return {"message": "Event created!", "id": doc_ref[1].id}

@app.post("/rsvp")
def create_rsvp(rsvp: dict):
    db.collection("rsvps").add(rsvp)
    return {"message": "RSVP saved!"}

@app.get("/rsvp/{event_id}")
def get_rsvps(event_id: str):
    docs = db.collection("rsvps").where("event_id", "==", event_id).stream()
    return [doc.to_dict() for doc in docs

