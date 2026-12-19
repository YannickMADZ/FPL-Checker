# Image de production de l'API FPL Checker
#   docker build -t fpl-checker-api ./backend
#   docker build --build-arg INSTALL_RAG=true -t fpl-checker-api:rag ./backend
FROM python:3.12-slim

ARG INSTALL_RAG=false
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    REFERENCE_DB=/app/var/reference.duckdb \
    HF_HOME=/app/var/hf \
    UVICORN_WORKERS=2

# pdftotext (poppler) : extraction de la liste des exploitants du Doc 8585
RUN apt-get update \
 && apt-get install -y --no-install-recommends poppler-utils \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt requirements-rag.txt ./
RUN pip install -r requirements.txt \
 && if [ "$(echo $INSTALL_RAG | tr -d ' \r' | tr A-Z a-z)" = "true" ]; then pip install -r requirements-rag.txt; fi

# Modèles RAG téléchargés AU BUILD (pas au démarrage) : déploiement prévisible, sans disque
ARG EMBEDDING_MODEL=BAAI/bge-m3
ARG RERANKER_MODEL=BAAI/bge-reranker-v2-m3
RUN if [ "$(echo $INSTALL_RAG | tr -d ' \r' | tr A-Z a-z)" = "true" ]; then \
      mkdir -p /app/var/hf && python -c "from huggingface_hub import snapshot_download as d; \
d('$EMBEDDING_MODEL'); d('$RERANKER_MODEL')"; fi

COPY app ./app
COPY scripts ./scripts
COPY data ./data
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh

RUN chmod +x /usr/local/bin/docker-entrypoint.sh \
 && useradd --create-home --uid 10001 app \
 && mkdir -p /app/var \
 && python -m app.reference.ingest \
 && chown -R app:app /app

USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen(f\"http://localhost:{os.environ.get('PORT', '8000')}/health\")" || exit 1

ENTRYPOINT ["docker-entrypoint.sh"]
# PORT : fourni par l'hébergeur (Render : 10000) ; 8000 par défaut (docker compose)
CMD ["sh", "-c", "uvicorn app.api.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers ${UVICORN_WORKERS} --proxy-headers --forwarded-allow-ips='*'"]
