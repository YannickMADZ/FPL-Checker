"""Accès en lecture aux référentiels OACI.

Les tables sont petites (quelques centaines de lignes) : elles sont chargées en mémoire
au démarrage et rechargées à la demande (`reload()`), après une nouvelle ingestion.
"""
from __future__ import annotations

import difflib
import re
import threading
from dataclasses import dataclass, field
from pathlib import Path

import duckdb

from ..config import get_settings


@dataclass(frozen=True)
class AircraftType:
    designator: str
    model: str
    wake_categories: tuple[str, ...]


@dataclass(frozen=True)
class Aerodrome:
    icao_code: str
    name: str
    country: str
    status: str
    status_reason: str | None

    @property
    def is_open(self) -> bool:
        return self.status == "ouvert"


@dataclass(frozen=True)
class Operator:
    designator: str
    name: str
    telephony: str | None


@dataclass
class ReferenceRepo:
    aircraft_types: dict[str, AircraftType] = field(default_factory=dict)
    aerodromes: dict[str, Aerodrome] = field(default_factory=dict)
    operators: dict[str, Operator] = field(default_factory=dict)
    state_prefixes: list[tuple[str, str]] = field(default_factory=list)  # (préfixe, pays)
    firs: list[str] = field(default_factory=list)  # FIR proposées pour EET/ (liste non exhaustive)
    loaded_at: str | None = None

    @classmethod
    def load(cls, db_path: Path) -> "ReferenceRepo":
        if not Path(db_path).exists():
            raise FileNotFoundError(
                f"{db_path} introuvable : lancez d'abord `python -m app.reference.ingest`")
        con = duckdb.connect(str(db_path), read_only=True)
        try:
            repo = cls(
                aircraft_types={r[0]: AircraftType(r[0], r[1], tuple(r[2])) for r in
                                con.execute("SELECT designator, model, wake_categories FROM aircraft_types").fetchall()},
                aerodromes={r[0]: Aerodrome(*r) for r in con.execute(
                    "SELECT icao_code, name, country, status, status_reason FROM aerodromes").fetchall()},
                operators={r[0]: Operator(*r) for r in con.execute(
                    "SELECT designator, name, telephony FROM operators").fetchall()},
                # du plus long au plus court : CONGO avant un éventuel préfixe plus court
                state_prefixes=con.execute(
                    "SELECT prefix, country FROM state_callsigns ORDER BY length(prefix) DESC").fetchall(),
                firs=[r[0] for r in con.execute("SELECT icao_code FROM firs ORDER BY icao_code").fetchall()],
                loaded_at=con.execute("SELECT value FROM metadata WHERE key='loaded_at'").fetchone()[0],
            )
        finally:
            con.close()
        return repo

    # --- vols d'État -------------------------------------------------------------------
    def state_prefix(self, aircraft_id: str) -> str | None:
        """Préfixe pays si la case 7 est un indicatif d'État (CONGO01, DRC001, CONGO3A…)."""
        for prefix, _ in self.state_prefixes:
            if re.fullmatch(rf"{re.escape(prefix)}\d[A-Z0-9]*", aircraft_id):
                return prefix
        return None

    def is_presidential(self, aircraft_id: str) -> bool:
        prefix = self.state_prefix(aircraft_id)
        return bool(prefix and re.fullmatch(rf"{re.escape(prefix)}0*1", aircraft_id))

    # --- candidats pour les amendements ---------------------------------------------------
    @staticmethod
    def _close(value: str, pool, n: int = 3) -> list[str]:
        return difflib.get_close_matches(value, list(pool), n=n, cutoff=0.5)

    def similar_types(self, value: str) -> list[str]:
        return self._close(value, self.aircraft_types)

    def similar_aerodromes(self, value: str) -> list[str]:
        return self._close(value, [c for c, a in self.aerodromes.items() if a.is_open])

    def similar_operators(self, value: str) -> list[str]:
        return self._close(value, self.operators)

    # --- recherche pour l'autocomplétion ------------------------------------------------
    @staticmethod
    def _search(items: dict, q: str, label, limit: int):
        q = (q or "").strip().upper()
        hits = [v for k, v in items.items() if k.startswith(q)]
        if len(hits) < limit and q:
            hits += [v for k, v in items.items() if not k.startswith(q) and q in label(v).upper()]
        return hits[:limit]

    def search_aerodromes(self, q: str, limit: int = 15):
        return self._search(self.aerodromes, q, lambda a: a.name or "", limit)

    def search_types(self, q: str, limit: int = 15):
        return self._search(self.aircraft_types, q, lambda t: t.model or "", limit)

    def search_operators(self, q: str, limit: int = 15):
        return self._search(self.operators, q, lambda o: f"{o.name} {o.telephony or ''}", limit)


_lock = threading.Lock()
_repo: ReferenceRepo | None = None


def get_repo() -> ReferenceRepo:
    global _repo
    with _lock:
        if _repo is None:
            _repo = ReferenceRepo.load(get_settings().reference_db)
        return _repo


def reload_repo() -> ReferenceRepo:
    global _repo
    with _lock:
        _repo = ReferenceRepo.load(get_settings().reference_db)
        return _repo
