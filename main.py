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
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(rsvp_router)
# app.include_router(auth_router)
# app.include_router(events_router)