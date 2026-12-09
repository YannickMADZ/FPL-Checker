import os
import re
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parent.parent
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("RAG_ENABLED", "false")


@pytest.fixture(scope="session", autouse=True)
def reference_db(tmp_path_factory):
    """Référentiels construits depuis data/ dans un fichier temporaire."""
    db = tmp_path_factory.mktemp("ref") / "reference.duckdb"
    os.environ["REFERENCE_DB"] = str(db)
    from app.config import get_settings
    get_settings.cache_clear()
    from app.reference import ingest
    ingest.run(db)
    from app.reference.repo import reload_repo
    reload_repo()
    return db


@pytest.fixture(scope="session")
def repo(reference_db):
    from app.reference.repo import get_repo
    return get_repo()


@pytest.fixture(scope="session")
def journal_messages():
    import pymupdf
    from app.fpl_message import split_journal
    with pymupdf.open(BACKEND / "data/raw/journal_fpl.pdf") as doc:
        return split_journal("\n".join(p.get_text() for p in doc))


def normalize(msg: str) -> str:
    return re.sub(r"\s+\)", ")", re.sub(r"\s+", " ", msg)).strip()
