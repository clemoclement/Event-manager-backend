
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes.auth import router as auth_router
from app.routes.events import router as event_router
from rsvp_api import router as rsvp_router
from app.routes.payments import router as payments_router


app = FastAPI(title="Event & Workshop RSVP Manager API")

app.include_router(payments_router)

allowed_origins = [
    "http://localhost:5173",
    "http://localhost:3000",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:3000",
]

frontend_origin = os.getenv("FRONTEND_ORIGIN")

if frontend_origin:
    allowed_origins.append(frontend_origin.rstrip("/"))


app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Register application routes.
app.include_router(auth_router)
app.include_router(event_router)
app.include_router(rsvp_router)


@app.get("/")
def home():
    return {"message": "Backend is working!"}
