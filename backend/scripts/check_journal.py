"""Contrôle en lot d'un journal de messages FPL (PDF ou texte) avec le moteur de règles.

Usage : python -m scripts.check_journal [data/raw/journal_fpl.pdf] [--out erreurs_journal.csv]
Produit un CSV : une ligne par erreur, avec l'amendement proposé.
"""
from __future__ import annotations

import argparse
import collections
import csv
from pathlib import Path

from app.config import BACKEND_DIR
from app.fpl_message import parse_fpl_message, split_journal
from app.reference.repo import get_repo
from app.rules import run_rules


def read_text(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        import pymupdf
        with pymupdf.open(path) as doc:
            return "\n".join(p.get_text() for p in doc)
    return path.read_text(encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("journal", nargs="?", type=Path, default=BACKEND_DIR / "data/raw/journal_fpl.pdf")
    ap.add_argument("--out", type=Path, default=Path("erreurs_journal.csv"))
    a = ap.parse_args()

    repo, rows, n = get_repo(), [], 0
    for n, msg in enumerate(split_journal(read_text(a.journal)), start=1):
        fp = parse_fpl_message(msg)
        for f in run_rules(fp, repo):
            rows.append({"n_message": n, "indicatif": fp.case7.aircraft_id, "dof": fp.case18.get("DOF"),
                         "case": f.case, "code": f.code, "gravite": f.severity, "nature": f.nature,
                         "detail": f.detail,
                         "amendement": f.amendment.kind,
                         "propositions": " | ".join(o.label for o in f.amendment.options),
                         "source": f.source, "message": msg})
    with a.out.open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]) if rows else ["n_message"])
        w.writeheader()
        w.writerows(rows)
    print(f"{n} messages contrôlés (sans contrôle temporel : heure de réception inconnue)")
    for sev in ("bloquant", "erreur", "avertissement", "a_verifier"):
        sel = [r for r in rows if r["gravite"] == sev]
        print(f"- {sev:13s} {len(sel):3d} dans {len({r['n_message'] for r in sel})} message(s)")
        for code, k in collections.Counter(r["code"] for r in sel).most_common():
            print(f"    {code:26s} {k}")
    print(f"Détail : {a.out}")


if __name__ == "__main__":
    main()
