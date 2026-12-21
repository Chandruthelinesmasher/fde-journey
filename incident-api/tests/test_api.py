from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import Incident


@pytest.fixture
def session_factory():
    """A new in-memory database for every test, so tests cannot affect each other."""
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine)
    engine.dispose()


@pytest.fixture
def client(session_factory):
    def test_db():
        with session_factory() as db:
            yield db

    app.dependency_overrides[get_db] = test_db
    yield TestClient(app)
    app.dependency_overrides.clear()


def create(client, **changes):
    data = {"title": "Pods restarting", "service": "checkout", "severity": "critical"}
    response = client.post("/incidents", json=data | changes)
    assert response.status_code == 201
    return response.json()


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_create_then_get(client):
    created = create(client)
    assert created["resolved_at"] is None
    assert client.get(f"/incidents/{created['id']}").json() == created


def test_times_are_returned_as_utc(client):
    opened_at = datetime.fromisoformat(create(client)["opened_at"])
    assert opened_at.utcoffset() == timedelta(0)


@pytest.mark.parametrize(
    "changes", [{"severity": "catastrophic"}, {"title": ""}, {"service": None}]
)
def test_invalid_input_is_rejected(client, changes):
    data = {"title": "Pods restarting", "service": "checkout", "severity": "critical"}
    assert client.post("/incidents", json=data | changes).status_code == 422


def test_unknown_incident_returns_404(client):
    assert client.get("/incidents/999").status_code == 404
    response = client.post("/incidents/999/resolve", json={"root_cause": "Unknown"})
    assert response.status_code == 404


def test_resolve_only_works_once(client):
    url = f"/incidents/{create(client)['id']}/resolve"
    resolved = client.post(url, json={"root_cause": "Memory leak"})
    assert resolved.status_code == 200
    assert resolved.json()["root_cause"] == "Memory leak"
    assert resolved.json()["resolved_at"] is not None

    assert client.post(url, json={"root_cause": "Something else"}).status_code == 409


def test_filters(client):
    first = create(client)
    second = create(client, service="search", severity="warning")
    client.post(f"/incidents/{first['id']}/resolve", json={"root_cause": "Bad deploy"})

    def ids(**params):
        return [i["id"] for i in client.get("/incidents", params=params).json()]

    assert ids() == [second["id"], first["id"]]  # newest first
    assert ids(service="search") == [second["id"]]
    assert ids(severity="critical") == [first["id"]]
    assert ids(is_open=True) == [second["id"]]
    assert ids(is_open=False) == [first["id"]]
    assert ids(limit=1, offset=1) == [first["id"]]


def test_stats(client, session_factory):
    start = datetime(2026, 1, 1, 12, 0)
    with session_factory() as db:
        for service, minutes in [("checkout", 10), ("checkout", 30), ("checkout", None), ("search", None)]:
            db.add(
                Incident(
                    title="Test",
                    service=service,
                    severity="info",
                    opened_at=start,
                    resolved_at=start + timedelta(minutes=minutes) if minutes else None,
                )
            )
        db.commit()

    assert client.get("/stats").json() == [
        {"service": "checkout", "total": 3, "open": 1, "avg_minutes_to_resolve": 20.0},
        {"service": "search", "total": 1, "open": 1, "avg_minutes_to_resolve": None},
    ]
