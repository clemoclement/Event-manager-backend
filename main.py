from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware


from rsvp_api import router as rsvp_router
from app.routes.events import router as event_router


try:
    import models  
    from database import Base, engine
    Base.metadata.create_all(bind=engine)
except Exception as e:
    print(f"Skipping SQL init: {e}")

app = FastAPI(title="Event & Workshop RSVP Manager API")


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:3000",
        "*",  
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(rsvp_router)
app.include_router(event_router)

@app.get("/")
def home():
    return {"message": "Backend is working!"}


@app.get("/health")
def health():
    return {"status": "ok"}

