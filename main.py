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
    return [doc.to_dict() for doc in docs]