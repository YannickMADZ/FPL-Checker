# Raccourcis de développement (à lancer depuis la racine du projet)
PY ?= python3
BACK = cd backend &&

.PHONY: install ref api test journal rag front up down

install:            ## Dépendances Python (dev) et frontend
	$(BACK) $(PY) -m pip install -r requirements-dev.txt
	cd frontend && npm install

ref:                ## Construire les référentiels OACI (reference.duckdb)
	$(BACK) $(PY) -m app.reference.ingest

api:                ## Lancer l'API en développement (http://localhost:8000/docs)
	$(BACK) uvicorn app.api.main:app --reload --port 8000

front:              ## Lancer le frontend en développement (http://localhost:5173)
	cd frontend && npm run dev

test:               ## Tests (aller-retour, journal, règles, workflow)
	$(BACK) $(PY) -m pytest -q

journal:            ## Contrôler le journal FPL et écrire erreurs_journal.csv
	$(BACK) $(PY) -m scripts.check_journal

rag:                ## Indexer les documents de app/rag/docs.yaml dans Qdrant
	$(BACK) $(PY) -m app.rag.ingest_docs

up:                 ## Pile Docker complète
	docker compose up -d --build

down:
	docker compose down
