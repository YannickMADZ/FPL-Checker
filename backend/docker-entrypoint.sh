#!/bin/sh
set -e

# Référentiels OACI : construits au premier démarrage s'ils n'existent pas encore
if [ ! -f "${REFERENCE_DB:-/app/var/reference.duckdb}" ]; then
  echo "Référentiels absents : ingestion depuis /app/data"
  python -m app.reference.ingest
fi

# RAG : indexation automatique des textes réglementaires si l'index n'existe pas encore
# (Render n'a pas de commande ponctuelle : RAG_AUTO_INGEST=true). Un échec n'empêche pas l'API de démarrer.
if [ "${RAG_ENABLED:-false}" = "true" ] && [ "${RAG_AUTO_INGEST:-false}" = "true" ]; then
  python -m app.rag.ingest_docs --if-missing || echo "AVERTISSEMENT : indexation RAG en échec, explications statiques utilisées"
fi

# Tables applicatives (une seule fois, avant le lancement des workers)
python -c "from app.db.session import init_db; init_db()"

exec "$@"
