"""Générateur et parseur de messages FPL (format télégraphique OACI, Doc 4444 App. 2/3).

- `to_fpl_message(fp)` : FlightPlan -> texte du message, au format du journal FPL.
- `parse_fpl_message(text)` : texte -> FlightPlan. Le parseur est tolérant : il ne rejette
  rien, il range ce qu'il trouve, et ce sont les règles qui signalent les écarts
  (ex. `FCOD 0040 FCBB` donne destination FCOD, durée vide, dégagements 0040 et FCBB).
"""
from __future__ import annotations

import re
import textwrap

from .schema import (CASE18_ORDER, Case7, Case8, Case9, Case10, Case13, Case15, Case16,
                     Case18, Case18Item, FlightPlan)

LINE_WIDTH = 69  # largeur maximale observée dans le journal FPL

_IND = "|".join(sorted(CASE18_ORDER, key=len, reverse=True))
_IND_RE = re.compile(rf"(?:(?<=\s)|^)({_IND})/")
_SPEED_LEVEL_RE = re.compile(r"^(K\d{4}|N\d{4}|M\d{3})(F\d{3}|S\d{4}|A\d{3}|M\d{4}|VFR)?(?:\s+|$)")


# ----------------------------------------------------------------------------- génération
def _wrap(first_line: str) -> list[str]:
    return textwrap.wrap(first_line, width=LINE_WIDTH, break_long_words=False,
                         break_on_hyphens=False) or [first_line]


def format_case18(case18: Case18) -> str:
    if not case18.items:
        return "0"
    return " ".join(f"{it.indicator}/{it.value}".rstrip() for it in case18.items)


def to_fpl_message(fp: FlightPlan) -> str:
    c7, c8, c9, c10 = fp.case7, fp.case8, fp.case9, fp.case10
    number = str(c9.number) if c9.number and c9.number > 1 else ""
    c15 = " ".join(p for p in [f"{fp.case15.speed}{fp.case15.level}", fp.case15.route] if p)
    c16 = " ".join([f"{fp.case16.destination}{fp.case16.total_eet}", *fp.case16.alternates])
    lines = [
        f"(FPL-{c7.aircraft_id}-{c8.flight_rules}{c8.flight_type}",
        f"-{number}{c9.aircraft_type}/{c9.wake_category}-{c10.equipment}/{c10.surveillance}",
        f"-{fp.case13.departure}{fp.case13.eobt}",
        *_wrap(f"-{c15}"),
        f"-{c16}",
        *_wrap(f"-{format_case18(fp.case18)})"),
    ]
    return "\n".join(lines)


# ----------------------------------------------------------------------------- analyse
def _split_fields(body: str) -> list[str]:
    body = body.strip()
    if re.search(r"\n\s*-", body):
        parts = re.split(r"\n\s*-", body)
    else:
        parts = re.split(r"\s-(?=[A-Z0-9])", body)
    return [re.sub(r"\s+", " ", p).strip() for p in parts]


def parse_case18(text: str) -> Case18:
    text = re.sub(r"\s+", " ", text or "").strip()
    if text in ("", "0"):
        return Case18()
    matches = list(_IND_RE.finditer(text))
    items: list[Case18Item] = []
    if matches and matches[0].start() > 0:  # texte avant le premier indicateur connu
        items.append(Case18Item(indicator="RMK", value=text[:matches[0].start()].strip()))
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        items.append(Case18Item(indicator=m.group(1), value=text[m.end():end].strip()))
    if not matches:
        items.append(Case18Item(indicator="RMK", value=text))
    return Case18(items=items)


def parse_fpl_message(text: str) -> FlightPlan:
    """Analyse un message (FPL-...). Ne lève d'exception que si ce n'est pas un FPL."""
    m = re.search(r"\(\s*FPL-(.*?)\)?\s*$", text.strip(), re.S)
    if not m:
        raise ValueError("Le texte ne commence pas par (FPL-")
    fields = _split_fields(m.group(1))
    fields += [""] * (6 - len(fields))
    head, c9_10, c13, c15, c16, c18 = fields[:6]
    if len(fields) > 6:  # un tiret de trop dans la case 18 : on recolle
        c18 = " -".join(fields[5:])

    ident, _, rules_type = head.partition("-")
    rules_type = rules_type.strip()

    c9_raw, _, c10_raw = c9_10.partition("-")
    m9 = re.match(r"^(\d{1,2})?([A-Z0-9]{2,4})/(.*)$", c9_raw)
    if m9:
        case9 = Case9(number=int(m9.group(1)) if m9.group(1) else None,
                      aircraft_type=m9.group(2), wake_category=m9.group(3))
    else:
        t, _, w = c9_raw.partition("/")
        case9 = Case9(aircraft_type=t, wake_category=w)
    equip, _, surv = c10_raw.partition("/")

    m13 = re.match(r"^([A-Z]{4})\s*(\d{4})$", c13)
    case13 = Case13(departure=m13.group(1), eobt=m13.group(2)) if m13 else \
        Case13(departure=c13[:4], eobt=c13[4:].strip())

    m15 = _SPEED_LEVEL_RE.match(c15)
    case15 = Case15(speed=m15.group(1), level=m15.group(2) or "", route=c15[m15.end():].strip()) \
        if m15 else Case15(route=c15)

    toks = c16.split()
    case16 = Case16()
    if toks:
        m16 = re.match(r"^([A-Z]{4})(\d{4})$", toks[0])
        if m16:
            case16 = Case16(destination=m16.group(1), total_eet=m16.group(2), alternates=toks[1:])
        else:
            case16 = Case16(destination=toks[0], alternates=toks[1:])

    return FlightPlan(
        case7=Case7(aircraft_id=ident.strip()),
        case8=Case8(flight_rules=rules_type[:1], flight_type=rules_type[1:]),
        case9=case9,
        case10=Case10(equipment=equip, surveillance=surv),
        case13=case13, case15=case15, case16=case16,
        case18=parse_case18(c18),
    )


def split_journal(text: str) -> list[str]:
    """Extrait tous les messages (FPL-...) d'un texte (ex. journal exporté en PDF)."""
    return [m.strip() for m in re.findall(r"\(FPL-.*?\)", text, re.S)]
