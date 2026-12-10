from __future__ import annotations

import re

from .base import Amendment, AmendmentOption, Change, Finding
from .catalog import CATALOG

HHMM = re.compile(r"^([01]\d|2[0-3])[0-5]\d$")      # heure du jour
DURATION = re.compile(r"^\d{2}[0-5]\d$")              # durée HHMM
ICAO = re.compile(r"^[A-Z]{4}$")


def finding(code: str, field: str, current, detail: str, amendment: Amendment,
            case: str | None = None, severity: str | None = None) -> Finding:
    info = CATALOG[code]
    return Finding(code=code, case=case or info.case, severity=severity or info.severity, nature=info.nature,
                   title=info.title, detail=detail, source=info.source, field=field,
                   current=str(current if current is not None else ""), amendment=amendment)


def correction(label: str, *changes: Change) -> Amendment:
    return Amendment(kind="correction", options=[AmendmentOption(label=label, changes=list(changes))])


def candidates(options: list[AmendmentOption], field: str | None = None, hint: str | None = None) -> Amendment:
    if not options:
        return Amendment(kind="agent", field=field, hint=hint)
    if len(options) == 1:
        return Amendment(kind="correction", options=options, field=field, hint=hint)
    return Amendment(kind="candidats", options=options, field=field, hint=hint)


def agent(field: str | None, hint: str, options: list[AmendmentOption] | None = None) -> Amendment:
    return Amendment(kind="agent", field=field, hint=hint, options=options or [])


def ch(path: str, value) -> Change:
    return Change(path=path, value=value)


def opt(label: str, *changes: Change) -> AmendmentOption:
    return AmendmentOption(label=label, changes=list(changes))


def minutes(hhmm: str) -> int | None:
    return int(hhmm[:2]) * 60 + int(hhmm[2:]) if DURATION.match(hhmm or "") else None
