from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from ..config import get_settings
from .models import Base

_settings = get_settings()
_kw: dict = {"pool_pre_ping": True}
if _settings.database_url.startswith("sqlite"):
    _kw["connect_args"] = {"check_same_thread": False}
    if ":memory:" in _settings.database_url:   # tests : une seule base partagée
        from sqlalchemy.pool import StaticPool
        _kw["poolclass"] = StaticPool
engine = create_engine(_settings.database_url, **_kw)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


# Colonnes ajoutées après la première mise en production (amendement 09/12/2026)
_ADDED_COLUMNS = {"flight_plans": {"original_payload": "JSON"}, "amendments": {"reference": "TEXT"}}


def init_db() -> None:
    """Crée les tables manquantes et ajoute les colonnes récentes à une base existante.
    En production, préférer des migrations (Alembic)."""
    from sqlalchemy import inspect, text
    Base.metadata.create_all(engine)
    insp = inspect(engine)
    with engine.begin() as conn:
        for table, cols in _ADDED_COLUMNS.items():
            existing = {c["name"] for c in insp.get_columns(table)}
            for name, sql_type in cols.items():
                if name not in existing:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {sql_type}"))


def get_session() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session
