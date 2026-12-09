"""Niveau 2 : chaque code saisi existe dans les Doc 8643, 7910 et 8585 et est utilisable."""
from __future__ import annotations

import re

from ..schema import FlightPlan
from .base import rule
from .helpers import ICAO, candidates, ch, finding, opt


@rule
def operator(fp: FlightPlan, repo, ctx=None):
    ident = fp.case7.aircraft_id
    if repo.state_prefix(ident):            # vol d'État : CONGO01, DRC001…
        return []
    if not re.fullmatch(r"[A-Z]{3}\d[A-Z0-9]{0,3}", ident):  # immatriculation ou autre
        return []
    prefix = ident[:3]
    if prefix in repo.operators:
        return []
    options = [opt(f"{p} — {repo.operators[p].name}", ch("case7.aircraft_id", p + ident[3:]))
               for p in repo.similar_operators(prefix)]
    return [finding("EXPLOITANT_INCONNU", "case7.aircraft_id", ident, f"{prefix} absent du Doc 8585",
                    candidates(options, "case7.aircraft_id",
                               "Vérifier l'indicatif ; s'il est correct, l'agent peut l'approuver."))]


@rule
def aircraft_type(fp: FlightPlan, repo, ctx=None):
    c9 = fp.case9
    t = c9.aircraft_type
    if t == "ZZZZ" or not re.fullmatch(r"[A-Z0-9]{2,4}", t):
        return []
    known = repo.aircraft_types.get(t)
    if known is None:
        options = [opt(f"{d} — {repo.aircraft_types[d].model}", ch("case9.aircraft_type", d))
                   for d in repo.similar_types(t)]
        options.append(opt(f"ZZZZ + TYP/{t}", ch("case9.aircraft_type", "ZZZZ"), ch("case18.TYP", t)))
        return [finding("TYPE_INCONNU", "case9.aircraft_type", t, f"{t} absent du Doc 8643",
                        candidates(options, "case9.aircraft_type"))]
    w = c9.wake_category
    if w in ("L", "M", "H", "J") and w not in known.wake_categories:
        options = [opt(f"{t}/{c}", ch("case9.wake_category", c)) for c in known.wake_categories]
        return [finding("SILLAGE_INCOHERENT", "case9.wake_category", w,
                        f"{t}/{w} : catégorie admise {'/'.join(known.wake_categories)}",
                        candidates(options, "case9.wake_category"))]
    return []


def _aerodrome_findings(repo, code: str, field: str, case: str, zzzz_ind: str, role: str, replace):
    if code in ("ZZZZ", "AFIL") or not ICAO.match(code):
        return []
    a = repo.aerodromes.get(code)
    if a is None:
        options = [opt(f"{c} — {repo.aerodromes[c].name}", *replace(c)) for c in repo.similar_aerodromes(code)]
        options.append(opt(f"ZZZZ + {zzzz_ind}/{code}", *replace("ZZZZ"), ch(f"case18.{zzzz_ind}", code)))
        return [finding("AERODROME_INCONNU", field, code, f"{role} {code} absent du Doc 7910",
                        candidates(options, field), case=case)]
    if not a.is_open:
        from .helpers import agent
        return [finding("AERODROME_FERME", field, code, f"{role} {code} ({a.name}) : {a.status_reason}",
                        agent(field, "Aérodrome fermé : confirmer avec l'exploitant ou modifier le plan."), case=case)]
    return []


@rule
def aerodromes(fp: FlightPlan, repo, ctx=None):
    out = []
    out += _aerodrome_findings(repo, fp.case13.departure, "case13.departure", "13", "DEP", "Départ",
                               lambda c: [ch("case13.departure", c)])
    out += _aerodrome_findings(repo, fp.case16.destination, "case16.destination", "16", "DEST", "Destination",
                               lambda c: [ch("case16.destination", c)])
    alts = fp.case16.alternates
    for i, a in enumerate(alts):
        def repl(c, i=i):
            new = list(alts)
            new[i] = c
            return [ch("case16.alternates", new)]
        out += _aerodrome_findings(repo, a, "case16.alternates", "16", "ALTN", "Dégagement", repl)
    return out
