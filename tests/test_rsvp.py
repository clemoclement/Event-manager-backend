import pytest
from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, get_db
from main import app

engine = create_engine(
    "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
)
TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
HEADERS = {"Authorization": "Bearer user-1"}


@pytest.fixture
def client():
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)


def test_save_rsvp(client):
    res = client.post("/api/rsvp", json={"event_id": "e1", "status": "Going"}, headers=HEADERS)
    assert res.status_code == 201


def test_double_rsvp_is_blocked(client):
    body = {"event_id": "e1", "status": "Going"}
    client.post("/api/rsvp", json=body, headers=HEADERS)
    res = client.post("/api/rsvp", json=body, headers=HEADERS)
    assert res.status_code == 409


def test_switch_status(client):
    client.post("/api/rsvp", json={"event_id": "e1", "status": "Going"}, headers=HEADERS)
    res = client.post("/api/rsvp", json={"event_id": "e1", "status": "Interested"}, headers=HEADERS)
    assert res.status_code == 200
    status = client.get("/api/rsvp/e1", headers=HEADERS).json()
    assert status["status"] == "Interested"


def test_cancel_rsvp(client):
    client.post("/api/rsvp", json={"event_id": "e1", "status": "Going"}, headers=HEADERS)
    client.delete("/api/rsvp/e1", headers=HEADERS)
    assert client.get("/api/rsvp/e1", headers=HEADERS).json()["status"] is None


def test_my_rsvps(client):
    client.post("/api/rsvp", json={"event_id": "e1", "status": "Going"}, headers=HEADERS)
    res = client.get("/api/my-rsvps", headers=HEADERS)
    assert len(res.json()) == 1


def test_requires_login(client):
    assert client.get("/api/my-rsvps").status_code == 401


def test_invalid_status_rejected(client):
    res = client.post("/api/rsvp", json={"event_id": "e1", "status": "Maybe"}, headers=HEADERS)
    assert res.status_code == 422


def rsvp(client, event_id, status, **extra):
    body = {"event_id": event_id, "status": status, **extra}
    return client.post("/api/rsvp", json=body, headers=HEADERS)


def iso(days):
    return (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()


def test_my_rsvps_returns_event_details(client):
    rsvp(client, "e1", "Going", event_title="Workshop", event_venue="Hall", event_date=iso(3))
    data = client.get("/api/my-rsvps", headers=HEADERS).json()
    assert data[0]["event_title"] == "Workshop"
    assert data[0]["event_venue"] == "Hall"


def test_summary_counts_and_next_event(client):
    rsvp(client, "soon", "Going", event_title="Soon", event_date=iso(2))
    rsvp(client, "later", "Going", event_title="Later", event_date=iso(9))
    rsvp(client, "old", "Going", event_title="Old", event_date=iso(-5))
    rsvp(client, "maybe", "Interested", event_title="Maybe", event_date=iso(4))
    data = client.get("/api/my-rsvps/summary", headers=HEADERS).json()
    assert data["upcoming"] == 2
    assert data["attended"] == 1
    assert data["interested"] == 1
    assert data["next_event"]["event_title"] == "Soon"


def test_summary_when_empty(client):
    data = client.get("/api/my-rsvps/summary", headers=HEADERS).json()
    assert data == {"upcoming": 0, "attended": 0, "interested": 0, "next_event": None}


def test_event_counts(client):
    rsvp(client, "e1", "Going")
    other = {"Authorization": "Bearer user-2"}
    client.post("/api/rsvp", json={"event_id": "e1", "status": "Interested"}, headers=other)
    data = client.get("/api/events/e1/counts", headers=HEADERS).json()
    assert data == {"event_id": "e1", "attending": 1, "interested": 1}