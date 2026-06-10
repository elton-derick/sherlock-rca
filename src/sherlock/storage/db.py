"""Postgres-backed run history (synchronous SQLAlchemy 2.x)."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from sherlock.config import get_settings


class Base(DeclarativeBase):
    pass


class Investigation(Base):
    __tablename__ = "investigations"
    incident_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    alert: Mapped[dict[str, Any]] = mapped_column(JSON)
    triage: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    root_causes: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    postmortem_md: Mapped[str | None] = mapped_column(Text, nullable=True)


def engine():
    return create_engine(get_settings().postgres_dsn, pool_pre_ping=True, future=True)


def session() -> Session:
    return Session(engine())
