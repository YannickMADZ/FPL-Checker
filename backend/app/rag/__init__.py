"""RAG : recherche de textes réglementaires (Qdrant) et explication des erreurs.

L'ingestion (`python -m app.rag.ingest_docs`) est un pipeline hors ligne, séparé de l'API.
L'API ne fait que lire la collection via son alias.
"""
