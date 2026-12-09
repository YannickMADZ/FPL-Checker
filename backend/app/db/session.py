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


def init_db() -> None:
    """Crée les tables manquantes. En production, préférer des migrations (Alembic)."""
    Base.metadata.create_all(engine)


def get_session() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session
