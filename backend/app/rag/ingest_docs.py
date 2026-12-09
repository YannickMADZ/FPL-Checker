"""Ingestion des documents réglementaires dans Qdrant (pipeline hors ligne, séparé de l'API).

Usage :
    python -m app.rag.ingest_docs              # indexe tous les documents de docs.yaml
    python -m app.rag.ingest_docs --dry-run    # découpe seulement, affiche les passages
    python -m app.rag.ingest_docs --keep 2     # garde les 2 dernières versions de collection

Étapes : extraction (PyMuPDF) -> découpage par case -> embeddings bge-m3 (dense + sparse)
-> nouvelle collection versionnée -> contrôles de qualité -> bascule de l'alias.
L'API interroge toujours l'alias : elle ne voit jamais un index à moitié construit.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import yaml

from ..config import BACKEND_DIR, get_settings
from .chunking import chunk_document
from .embedder import get_embedder

DOCS_FILE = Path(__file__).with_name("docs.yaml")

# Requêtes de contrôle : (question, case attendue, indicateur attendu)
CHECKS = [
    ("Que faut-il inscrire après PBN/ ?", "18", "PBN"),
    ("Type d'aéronef ZZZZ, préciser le type après TYP/", "18", "TYP"),
    ("Règles de vol I V Y Z", "8", ""),
    ("Catégorie de turbulence de sillage", "9", ""),
    ("Aérodrome de destination et durée totale estimée", "16", ""),
    ("Statut chef d'État HEAD", "18", "STS"),
]


def load_docs() -> list[dict]:
    return yaml.safe_load(DOCS_FILE.read_text(encoding="utf-8")) or []


def run_checks(client, collection: str, embedder) -> list[str]:
    from .store import hybrid_search
    failures = []
    for question, case, indicator in CHECKS:
        enc = embedder.encode([question])[0]
        top = hybrid_search(client, collection, enc, limit=5)
        hits = [(p.payload.get("case"), p.payload.get("indicator")) for p in top]
        if (case, indicator) not in hits and not (indicator == "" and case in [h[0] for h in hits]):
            failures.append(f"« {question} » : attendu case {case} {indicator}, obtenu {hits[:3]}")
    return failures


def ingest(dry_run: bool = False, keep: int = 2, skip_checks: bool = False, if_missing: bool = False) -> int:
    s = get_settings()
    if if_missing and not dry_run:
        from .store import alias_target, get_client
        target = alias_target(get_client(), s.qdrant_collection)
        if target:
            print(f"Index déjà présent ({s.qdrant_collection} -> {target}) : rien à faire")
            return 0
    chunks = []
    for doc in load_docs():
        cs = chunk_document(doc, BACKEND_DIR)
        print(f"{doc['id']:20s} {len(cs)} passages")
        chunks += cs
    if dry_run:
        for c in chunks:
            print(f"  [{c.case:>7} {c.indicator or '-':4}] p.{c.page:<3} {c.section[:60]}")
        return 0

    from .store import create_collection, get_client, point, switch_alias
    embedder = get_embedder()
    t0 = time.time()
    encoded = embedder.encode([c.text for c in chunks])
    print(f"Embeddings calculés en {time.time() - t0:.1f} s")

    client = get_client()
    alias = s.qdrant_collection
    collection = f"{alias}_{time.strftime('%Y%m%d_%H%M%S')}"
    create_collection(client, collection, dim=len(encoded[0].dense))
    client.upsert(collection_name=collection, points=[point(c, e) for c, e in zip(chunks, encoded)], wait=True)
    print(f"{len(chunks)} passages chargés dans {collection}")

    if not skip_checks:
        failures = run_checks(client, collection, embedder)
        if failures:
            print("Contrôles en échec, alias NON basculé :", *failures, sep="\n  ")
            client.close()
            return 1
        print(f"Contrôles OK ({len(CHECKS)} requêtes)")

    switch_alias(client, alias, collection)
    print(f"Alias {alias} -> {collection}")

    olds = sorted(c.name for c in client.get_collections().collections
                  if c.name.startswith(alias + "_") and c.name != collection)
    for name in olds[:max(0, len(olds) - (keep - 1))]:
        client.delete_collection(name)
        print(f"Ancienne collection supprimée : {name}")
    client.close()
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--keep", type=int, default=2)
    ap.add_argument("--skip-checks", action="store_true")
    ap.add_argument("--if-missing", action="store_true", help="n'indexer que si l'alias n'existe pas")
    a = ap.parse_args()
    sys.exit(ingest(a.dry_run, a.keep, a.skip_checks, a.if_missing))


if __name__ == "__main__":
    main()
