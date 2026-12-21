"""What the API accepts and returns. FastAPI rejects anything that does not match."""

from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Severity(StrEnum):
    critical = "critical"
    warning = "warning"
    info = "info"


class IncidentCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    service: str = Field(min_length=1, max_length=100)
    severity: Severity


class IncidentResolve(BaseModel):
    root_cause: str = Field(min_length=3, max_length=2000)


class IncidentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    service: str
    severity: Severity
    opened_at: datetime
    resolved_at: datetime | None
    root_cause: str | None

    @field_validator("opened_at", "resolved_at")
    @classmethod
    def mark_as_utc(cls, value: datetime | None) -> datetime | None:
        # SQLite drops the time zone, so add it back before sending it to clients
        return value.replace(tzinfo=UTC) if value else None


class ServiceStats(BaseModel):
    service: str
    total: int
    open: int
    avg_minutes_to_resolve: float | None
