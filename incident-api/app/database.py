"""Database connection."""

import os

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///incidents.db")

# FastAPI may use a different thread for each request, which SQLite blocks by default
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    """Give each request its own session, and always close it."""
    with SessionLocal() as db:
        yield db
