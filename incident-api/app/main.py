"""Incident API: record incidents, resolve them, and see which services fail most."""

from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from .database import Base, engine, get_db
from .models import Incident
from .schemas import (
    IncidentCreate,
    IncidentOut,
    IncidentResolve,
    ServiceStats,
    Severity,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)
    yield


app = FastAPI(title="Incident API", lifespan=lifespan)
Db = Annotated[Session, Depends(get_db)]


def find_incident(incident_id: int, db: Session) -> Incident:
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise HTTPException(404, "Incident not found")
    return incident


@app.get("/health")
def health(db: Db):
    db.execute(text("SELECT 1"))
    return {"status": "ok"}


@app.post("/incidents", response_model=IncidentOut, status_code=201)
def create_incident(data: IncidentCreate, db: Db):
    incident = Incident(**data.model_dump())
    db.add(incident)
    db.commit()
    return incident


@app.get("/incidents", response_model=list[IncidentOut])
def list_incidents(
    db: Db,
    service: str | None = None,
    severity: Severity | None = None,
    is_open: bool | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    query = select(Incident).order_by(Incident.id.desc()).limit(limit).offset(offset)
    if service is not None:
        query = query.where(Incident.service == service)
    if severity is not None:
        query = query.where(Incident.severity == severity)
    if is_open is True:
        query = query.where(Incident.resolved_at.is_(None))
    elif is_open is False:
        query = query.where(Incident.resolved_at.is_not(None))
    return db.scalars(query).all()


@app.get("/incidents/{incident_id}", response_model=IncidentOut)
def get_incident(incident_id: int, db: Db):
    return find_incident(incident_id, db)


@app.post("/incidents/{incident_id}/resolve", response_model=IncidentOut)
def resolve_incident(incident_id: int, data: IncidentResolve, db: Db):
    incident = find_incident(incident_id, db)
    if incident.resolved_at is not None:
        raise HTTPException(409, "Incident is already resolved")
    incident.resolved_at = datetime.now(UTC)
    incident.root_cause = data.root_cause
    db.commit()
    return incident


@app.get("/stats", response_model=list[ServiceStats])
def stats(db: Db):
    """Incidents per service, worst first. The database does the counting."""
    # julianday() is SQLite's way to subtract dates. It returns days.
    days_open = func.julianday(Incident.resolved_at) - func.julianday(Incident.opened_at)
    total = func.count(Incident.id)
    query = (
        select(
            Incident.service,
            total.label("total"),
            # COUNT(column) skips NULLs, so this subtracts the resolved incidents
            (total - func.count(Incident.resolved_at)).label("open"),
            func.round(func.avg(days_open) * 24 * 60, 1).label("avg_minutes_to_resolve"),
        )
        .group_by(Incident.service)
        .order_by(total.desc(), Incident.service)
    )
    return db.execute(query).mappings().all()
