# FPL Checker — Évaluation des plans de vol OACI

Application de saisie et de contrôle des plans de vol OACI (cases 7 à 19 du Doc 4444, Appendice 2).

- **Tout est signalé, rien n'empêche la soumission.** Chaque anomalie est expliquée, avec sa référence réglementaire (document, case, page) et un **amendement proposé** quand c'est possible.
- **Quatre gravités** : **bloquant** (empêche l'APPROBATION tant que ce n'est pas corrigé), **erreur**, **avertissement**, **à vérifier** (les documents ne permettent pas de conclure : vérification humaine).
- **L'agent AIM est le dernier approbateur.** Le message FPL traité lui est toujours soumis. Aucune correction n'est appliquée sans sa validation ; il approuve le message ou le renvoie à l'opérateur.

```
Formulaire (React) ──► API FastAPI ──► Moteur de règles ──► Rapport + amendements
                                         │      │                    │
                              Référentiels OACI  RAG Qdrant     Message FPL traité
                              (Doc 8643/7910/8585) (Appendice 2)        │
                                                                         ▼
                                              Validation par l'agent (approuve / renvoie)
                                                                         │
                                                    PostgreSQL : plans, amendements, décisions, messages
```

Principe clé : **le code détecte, l'agent AIM décide**. Toutes les erreurs viennent de règles Python testables. Le RAG et Claude ne servent qu'à expliquer et à citer les textes officiels.

---

## Sommaire

1. [Démarrage rapide (développement)](#1-démarrage-rapide-développement)
2. [Utilisation](#2-utilisation)
3. [Structure du projet](#3-structure-du-projet)
4. [Moteur de règles et amendements](#4-moteur-de-règles-et-amendements)
5. [Référentiels OACI : mise à jour](#5-référentiels-oaci--mise-à-jour)
6. [RAG (Qdrant + bge-m3 + Claude)](#6-rag-qdrant--bge-m3--claude)
7. [Tests](#7-tests)
8. [Déploiement Docker (production)](#8-déploiement-docker-production)
   - [Déploiement sur Render](#déploiement-sur-render)
9. [Configuration (.env)](#9-configuration-env)
10. [API](#10-api)
11. [Amendement ASECNA/SOFIA du 09/12/2026](#11-amendement-asecnasofia-du-09122026)
12. [Limites connues et suites](#12-limites-connues-et-suites)

---

## 1. Démarrage rapide (développement)

Prérequis : Python 3.11 ou plus, Node.js 20.19 ou plus, et `pdftotext` (paquet `poppler-utils` sous Linux, `brew install poppler` sous macOS).

```bash
# 1. Configuration
cp .env.example .env            # un .env de développement est déjà fourni

# 2. Backend
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows : .venv\Scripts\activate
pip install -r requirements-dev.txt
python -m app.reference.ingest                         # construit reference.duckdb
uvicorn app.api.main:app --reload --port 8000          # API : http://localhost:8000/docs

# 3. Frontend (autre terminal)
cd frontend
npm install
npm run dev                                            # http://localhost:5173
```

En développement, la base applicative est un fichier SQLite (`backend/fpl.db`) et le RAG est désactivé : les explications viennent du catalogue des règles. Aucun service externe n'est nécessaire.

Le `Makefile` regroupe ces commandes : `make install`, `make ref`, `make api`, `make front`, `make test`, `make journal`.

## 2. Utilisation

1. Saisissez votre nom dans le champ **Utilisateur** en haut de page.
2. **Nouveau plan** : remplissez le formulaire case par case.
   - Autocomplétion des aérodromes (Doc 7910), des types (Doc 8643) et des exploitants (Doc 8585).
   - Les formats sont signalés pendant la frappe, et le serveur contrôle tout le plan 600 ms après chaque modification.
   - Sous chaque case s'affichent les erreurs, leur explication et le bouton **Appliquer** des amendements proposés.
   - **Case 10** en deux champs distincts, **10a** (COM/NAV/approche) et **10b** (surveillance).
   - **Cases 13 et 16** : liste déroulante des indicateurs du Doc 7910 pour le départ, la destination et chaque dégagement, avec recherche et saisie manuelle.
   - **Chef d'État à bord** : ajoute `STS/HEAD`, et l'erreur reste bloquante si `STS/HEAD` est retiré.
   - **Dépôt et réception (UTC)** : case « Vol prévu le jour même », date de dépôt facultative. L'heure de réception est fixée automatiquement à la soumission ; une horloge UTC est affichée en haut de page.
   - **DOF/** : calendrier, plus un bouton « Aujourd'hui (UTC) ».
   - **EET/** : une ligne par FIR ou point, avec liste déroulante des FIR et saisie manuelle, et une durée cumulative pour chaque ligne.
   - **Pré-remplir depuis un message FPL** permet de coller un message existant.
3. **Soumettre à l'agent** : toujours possible, même avec des erreurs.
4. **File de l'agent AIM** → **Ouvrir**. Pour chaque erreur, l'agent peut :
   - **Accepter** un amendement proposé ;
   - **Modifier** la valeur ;
   - **Conserver l'écart**, avec un motif obligatoire.

   Après chaque modification, toutes les règles sont rejouées et le message FPL est recalculé.
5. **Décision finale** :
   - **Approuver** : le message devient *définitif*. Impossible tant qu'une erreur **bloquante** subsiste ; s'il reste d'autres écarts ouverts, un motif est obligatoire.
   - **Renvoyer à l'opérateur**, avec un motif. L'opérateur corrige le plan depuis **Plans de vol** → **Corriger et resoumettre**.

L'onglet **Règles** donne une vue d'ensemble du moteur, sans lire de code :
- les 23 règles, classées par niveau (syntaxe, référentiel, cohérence) ;
- pour chacune : ce qui est contrôlé, la case, la gravité, l'amendement proposé, la source, et le nombre de plans où elle s'est déclenchée. Un clic sur une ligne affiche son explication ;
- les paramètres propres à l'exploitation : aérodromes fermés, préfixes des vols d'État, types à plusieurs catégories de sillage.

Une donnée approuvée par l'agent mais absente des bases (un aérodrome, un type ou un exploitant) est ajoutée à la liste `GET /ref/candidates`. On la vérifie dans le document OACI, puis on l'ajoute au fichier complémentaire (voir §5).

## 3. Structure du projet

```
fpl-checker/
├── .env / .env.example          configuration (ne jamais committer .env)
├── docker-compose.yml           pile de production : postgres, qdrant, api, frontend (+ outils)
├── render.yaml                  déploiement sur Render avec Qdrant (Blueprint)
├── render-sans-qdrant.yaml      déploiement sur Render sans Qdrant (RAG désactivé)
├── deploy/qdrant/Dockerfile     Qdrant pour Render (service privé)
├── docs/Regles_moteur_FPL_Checker.pdf   catalogue des règles
├── Makefile
├── backend/
│   ├── Dockerfile, docker-entrypoint.sh
│   ├── requirements.txt         API + référentiels + client Qdrant/Claude
│   ├── requirements-rag.txt     modèles locaux bge-m3 / reranker (PyTorch)
│   ├── requirements-dev.txt     + pytest
│   ├── data/
│   │   ├── raw/                 Doc 8643, Doc 7910, Doc 8585, Appendice 2, journal FPL
│   │   ├── aerodromes_statut.csv       aérodromes fermés / impraticables (FCBI, FCBG)
│   │   ├── exploitants_complement.csv  entrées du Doc 8585 absentes de l'extrait PDF (AIA)
│   │   ├── indicatifs_etat.csv         préfixes des vols d'État (CONGO, DRC, ANGOLA)
│   │   └── fir_eet.csv                 FIR proposées pour EET/ (liste initiale, non exhaustive)
│   ├── app/
│   │   ├── config.py            variables d'environnement
│   │   ├── schema.py            contrat FlightPlan (cases 7 à 19)
│   │   ├── fpl_message.py       générateur + parseur de messages FPL
│   │   ├── reference/           ingest.py (pipeline hors ligne), repo.py (lecture)
│   │   ├── rules/               catalog.py (42 règles), syntax.py, case18.py, reference.py,
│   │   │                        coherence.py, temporal.py, base.py
│   │   ├── services/            workflow.py (cycle de vie), explanations.py
│   │   ├── rag/                 docs.yaml, chunking.py, embedder.py, store.py,
│   │   │                        ingest_docs.py (pipeline hors ligne), explain.py
│   │   ├── db/                  models.py (SQLAlchemy), session.py
│   │   └── api/main.py          endpoints FastAPI
│   ├── scripts/check_journal.py contrôle en lot d'un journal FPL -> CSV
│   └── tests/                   aller-retour, journal, règles, workflow
└── frontend/
    ├── Dockerfile, nginx.conf
    └── src/                     App.tsx, api.ts, amend.ts, formats.ts, components/
```

## 4. Moteur de règles et amendements

Le moteur compte **42 règles**, visibles dans l'onglet **Règles** de l'application et dans `docs/Regles_moteur_FPL_Checker.pdf`. Le schéma Pydantic impose la **structure** du plan. Les **formats** et les **valeurs** sont contrôlés par des règles : une donnée mal formée est signalée, jamais rejetée.

**Gravités**

| Gravité | Effet |
|---|---|
| **Bloquant** | Le plan est soumis à l'agent AIM, mais **l'approbation est refusée** tant que l'erreur n'est pas corrigée. L'agent AIM valide une correction ou modifie la valeur ; il ne peut pas « conserver l'écart ». |
| **Erreur** | Non-conformité. L'agent AIM la corrige, ou la conserve avec un motif obligatoire. |
| **Avertissement** | Incohérence probable, à examiner. |
| **À vérifier** | Donnée inconnue des listes locales, ou situation que les documents ne tranchent pas : jamais traitée automatiquement comme une erreur. |

**Erreurs bloquantes** (cahier des charges AIM du 07/12/2026, §4) :
- cases obligatoires vides (7, 8, 9, 10a, 10b, 13, 15, 16) ; la case 18 vaut `0` si elle est vide ;
- `Z` en case 10a sans `COM/`, `NAV/` ou `DAT/`, et `R` en case 10a sans `PBN/` ;
- `ZZZZ` sans l'indicateur correspondant, selon le rôle de l'aérodrome : départ → `DEP/`, destination → `DEST/`, dégagement à destination → `ALTN/`. Ces règles ne s'appliquent jamais à `RALT/` ni à `TALT/` ;
- chef d'État à bord sans `STS/HEAD`. Le statut est établi par la case « Chef d'État à bord » ou par l'indicatif présidentiel (préfixe pays + n° 1), jamais supposé ;
- contraintes temporelles de `DOF/` (voir ci-dessous).

**Natures**, à ne pas confondre :
- omission ;
- syntaxe (forme de la donnée) ;
- réglementaire (valeur hors des listes fermées de l'Appendice 2 : codes 10a et 10b, `PBN/`, `STS/`) ;
- référentiel (Doc 8643, 7910, 8585, listes de l'exploitation) ;
- cohérence ;
- temporel.

**Valeurs réglementaires vérifiées** (Doc 4444, Appendice 2) :
- **10a** : `N` seul, ou `S` et/ou A, B, C, D, E1–E3, F, G, H, I, J1–J7, K, L, M1–M3, O, P1–P3, R, T, U, V, W, X, Y, Z ; P4–P9 sont réservés (p. APP 2-6) ;
- **10b** : `N` seul, ou jusqu'à 20 caractères parmi A, C, E, H, I, L, P, S, X, B1, B2, U1, U2, V1, V2, D1, G1 (p. APP 2-7 et 2-8) ;
- **PBN/** : au plus 8 codes parmi A1, B1–B6, C1–C4, D1–D4, L1, O1–O4, S1, S2, T1, T2. Par exemple, L2, S3 et D5 sont refusés et nommés dans l'erreur (p. APP 2-13 et 2-14) ;
- **STS/** : ALTRV, ATFMX, FFR, FLTCK, HAZMAT, HEAD, HOSP, HUM, MARSA, MEDEVAC, NONRVSM, SAR, STATE ; tout autre motif va dans `RMK/` (p. APP 2-13) ;
- **formats** de `DOF/`, `EET/`, `DLE/`, `CODE/` et `PER/`. Un indicateur absent de l'Appendice 2 (ex. `RVR/`) est « à vérifier ».

**Contrôles temporels de DOF/ (en UTC)**

On distingue trois instants :
- **réception** : horodatage automatique du système à la soumission ;
- **dépôt** : saisi par l'opérateur, sinon égal à la réception ;
- **vol** : `DOF/` + EOBT.

Les règles :

| Règle | Gravité | Limite exacte |
|---|---|---|
| Vol plus de 5 jours (120 h) après le **dépôt** | bloquant | 120 h exactement : accepté |
| Vol moins de 30 min après la **réception** (ou dans le passé) | bloquant | 30 min exactement : accepté |
| « Vol le jour même » coché mais `DOF/` d'une autre date UTC | bloquant | — |
| Vol à la date UTC de réception, case non cochée | avertissement | — |
| `DOF/` absent | à vérifier | La date retenue est la première occurrence de l'EOBT après la réception (le jour même, sinon le lendemain), ou le jour de réception si la case est cochée |

Un vol qui franchit minuit UTC est calculé correctement (réception le 07/12 à 2350, EOBT 0025 le 08/12 : 35 min, accepté). Ces contrôles ne s'appliquent pas aux messages sans heure de réception, comme ceux du journal historique.

**Amendements** : **correction** (une seule valeur possible), **candidats** (valeurs proposées) ou **agent** (décision ou saisie de l'agent AIM). Aucun n'est appliqué automatiquement.

**Règles propres à l'exploitation** :
- tout écart avec les Doc 8643, 7910 et 8585 est une erreur ;
- le BE20 admet deux catégories de sillage, L ou M ;
- FCBI et FCBG sont fermés ;
- les préfixes des vols d'État sont dans `indicatifs_etat.csv` ;
- `fir_eet.csv` contient la liste initiale des FIR proposées pour `EET/`. Une FIR absente de cette liste est « à vérifier », jamais rejetée.

**Ajouter une règle** :
1. écrire une fonction décorée `@rule` dans `app/rules/<module>.py` ;
2. ajouter son entrée dans `CATALOG` (`catalog.py`), avec la gravité, la nature, la référence précise et l'amendement ;
3. écrire un cas accepté et un cas rejeté dans les tests.

## 5. Référentiels OACI : mise à jour

Les référentiels sont produits par un pipeline hors ligne. L'API ne fait que les lire.

1. Modifier les fichiers de `backend/data/` (Excel OACI ou CSV complémentaires).
2. `python -m app.reference.ingest` : contrôle les données (codes à 4 lettres, sillage dans L/M/H/J, pas de doublon) et remplace `reference.duckdb` de façon atomique.
3. `POST /ref/reload` : recharge les référentiels dans l'API sans la redémarrer.

En Docker : `docker compose --profile tools run --rm ref-ingest`, puis `curl -X POST localhost:8000/ref/reload`.

Pour contrôler un journal entier : `python -m scripts.check_journal data/raw/journal_fpl.pdf`. Sur le journal fourni (449 messages), 8 erreurs ressortent :

- 3 vols vers ou depuis FCBI, fermé ;
- `FCOD 0040`, erreur de format en case 16 ;
- `C208/M`, au lieu de `L` ;
- `E75B`, type absent du Doc 8643 ;
- `BYB101` : règles I alors que la route contient VFR ;
- `3BNCI` : règles Y alors que le vol débute en VFR (Z attendu).

## 6. RAG (Qdrant + bge-m3 + Claude)

Le RAG est **optionnel**. Désactivé (`RAG_ENABLED=false`), les explications viennent du catalogue des règles.

| Étape | Outil |
|---|---|
| Extraction | PyMuPDF |
| Découpage | un passage par case de l'Appendice 2 ; la case 18 est découpée par indicateur (`PBN/`, `STS/`…) |
| Embedding | `BAAI/bge-m3`, en local (dense 1024 + sparse) |
| Recherche | Qdrant, hybride dense + sparse, fusion RRF, filtre sur la case |
| Reranking | `BAAI/bge-reranker-v2-m3`, en local |
| Rédaction | Claude Haiku 5.5 (`claude-haiku-5-5`), sur les seuls passages fournis, avec citation |

Activation :

```bash
pip install -r requirements-rag.txt           # PyTorch + FlagEmbedding (~2 Go, modèles téléchargés au 1er usage)
# dans .env :
#   RAG_ENABLED=true
#   QDRANT_URL=http://localhost:6333     (Qdrant local : docker run -d -p 6333:6333 qdrant/qdrant)
#   ANTHROPIC_API_KEY=...                                     (optionnel : reformulation)
python -m app.rag.ingest_docs                 # indexe les documents de app/rag/docs.yaml
```

L'ingestion est **séparée de l'API** :

- chaque exécution crée une collection versionnée (`aviation_docs_AAAAMMJJ_HHMMSS`) ;
- des requêtes de contrôle vérifient qu'elle retrouve les bons passages ;
- l'alias `aviation_docs`, interrogé par l'API, ne bascule sur la nouvelle collection que si ces contrôles passent ;
- les anciennes versions sont purgées (`--keep 2`).

Options : `--dry-run` découpe seulement et affiche les passages ; `--skip-checks` saute les contrôles. Pour ajouter un document, ajoutez une entrée dans `app/rag/docs.yaml` (`chunking: fenetre` pour un document qui n'est pas l'Appendice 2).

Sans clé Anthropic, l'explication reprend le passage officiel le plus pertinent, avec sa référence. Si Qdrant est injoignable, l'API repasse automatiquement aux explications statiques.

## 7. Tests

```bash
cd backend && python -m pytest -q      # 224 tests
cd frontend && npm test               # 28 tests (parseur et normaliseur des durées)
```

- `test_roundtrip.py` : les 449 messages du journal → `FlightPlan` → message identique, à la mise en page près. Les retours à la ligne du journal viennent de Word et ne sont pas reproductibles au caractère près ; le générateur coupe les lignes à 69 caractères.
- `test_journal.py` : les 8 erreurs réelles du journal sont détectées, sans aucune fausse alerte ni erreur bloquante, et les bons amendements sont proposés. Les données hors listes locales sont « à vérifier », jamais en erreur.
- `test_amendements_261207.py` : cahier des charges du 07/12/2026, avec omissions, cases 10a et 10b, PBN (L2, S3, D5), STS, EET, ZZZZ selon le rôle, RALT/TALT, chef d'État, et les limites exactes de 30 min et de 120 h, le passage de minuit UTC, DOF absent et la case « jour même ».
- `test_rules.py` : un cas rejeté et un cas accepté par règle (vols d'État, BE20, transitions VFR/IFR…).
- `test_workflow.py` : cycle complet via l'API (soumission avec erreurs, amendement, nouveau contrôle, motif obligatoire, approbation, renvoi, resoumission).

## 8. Déploiement Docker (production)

```bash
cp .env.example .env          # changer au minimum POSTGRES_PASSWORD
docker compose up -d --build
# Application : http://localhost:8080      API : http://localhost:8000/docs
```

| Service | Rôle |
|---|---|
| `postgres` | plans, erreurs, amendements, décisions de l'agent, messages FPL, candidats aux référentiels |
| `qdrant` | index des textes réglementaires (volume `qdrant_storage`) |
| `api` | FastAPI (image `backend/Dockerfile`) ; les référentiels sont construits au build, puis gardés dans le volume `appvar` |
| `frontend` | build Vite servi par nginx ; `/api/*` est redirigé vers l'API |
| `ref-ingest`, `rag-ingest` | outils ponctuels, à lancer avec `--profile tools` |

Pour la RAG en production : `INSTALL_RAG=true` et `RAG_ENABLED=true` dans `.env`, puis `docker compose build api` et `docker compose --profile tools run --rm rag-ingest`.

Avant une mise en production réelle :

- fixer `QDRANT_VERSION` sur une version précise ;
- remplacer `init_db()` par des migrations Alembic ;
- placer un reverse proxy HTTPS devant le service `frontend` ;
- ajouter l'authentification et les rôles (voir §11).

### Déploiement sur Render

Render ne lance pas Docker Compose : `render.yaml` (Blueprint) crée quatre éléments séparés.

| Élément Render | Contenu | Accès |
|---|---|---|
| PostgreSQL géré `fpl-db` | plans, amendements, décisions, messages | interne |
| Service privé `fpl-qdrant` | Qdrant v1.20.3, disque persistant de 1 Go | réseau privé seulement |
| Web Service `fpl-api` (plan `2c-4g`, 4 Go) | API + modèles bge-m3 et reranker, référentiels | `https://fpl-api.onrender.com` |
| Static Site `fpl-frontend` | interface React | `https://fpl.mondomaine.com` |

**Fonctionnement du RAG sur Render**
- `INSTALL_RAG=true` est transmis au build Docker : les modèles sont installés et **téléchargés pendant le build**. Il n'y a donc ni téléchargement au démarrage ni disque nécessaire pour l'API.
- `RAG_AUTO_INGEST=true` : au premier démarrage, l'API indexe l'Appendice 2 dans Qdrant si l'index n'existe pas. Si l'indexation échoue, l'API démarre quand même avec les explications statiques.
- `UVICORN_WORKERS=1` : les modèles ne sont chargés qu'une fois en mémoire.
- L'API joint Qdrant par son nom interne (`QDRANT_HOST`), renseigné automatiquement par le Blueprint.

**Sans Qdrant** : `render-sans-qdrant.yaml` déploie seulement PostgreSQL, l'API (plan `1c-2g`, RAG désactivé) et le frontend. La détection des erreurs est identique ; les explications viennent du catalogue des règles. Renommer ce fichier en `render.yaml` avant de créer le Blueprint.

**Étapes**
1. Pousser le projet sur GitHub, sans le `.env`.
2. Render → **New** → **Blueprint** → choisir le dépôt.
3. Renseigner `CORS_ORIGINS=https://fpl.mondomaine.com` pour `fpl-api` (sans `/` final) et `VITE_API_URL=https://fpl-api.onrender.com` pour `fpl-frontend`. `ANTHROPIC_API_KEY` est facultative.
4. Domaine personnalisé : `fpl-frontend` → **Settings** → **Custom Domains**. Le certificat HTTPS est automatique.
5. Si `VITE_API_URL` change, redéployer le frontend : la valeur est intégrée au build.

**Remarques**
- `DATABASE_URL` (`postgres://…`) est convertie automatiquement. L'API écoute sur le `PORT` fourni par Render.
- Les référentiels OACI sont reconstruits à chaque déploiement, à partir de `backend/data/`. Pour réindexer les textes après l'ajout d'un document, supprimer l'alias dans Qdrant ou lancer `python -m app.rag.ingest_docs` depuis le shell de `fpl-api`.
- Les offres gratuites ont des limites : prendre des offres payantes pour la production. Le plan `2c-4g` de l'API est payant ; c'est le minimum pour les modèles locaux.

## 9. Configuration (.env)

| Variable | Défaut | Rôle |
|---|---|---|
| `DATABASE_URL` | SQLite `backend/fpl.db` | `postgresql+psycopg://user:mdp@hote:5432/base` en production |
| `REFERENCE_DB` | `backend/reference.duckdb` | référentiels OACI |
| `CORS_ORIGINS` | `http://localhost:5173,…` | origines autorisées pour l'API (Render : `https://fpl.mondomaine.com`) |
| `VITE_API_URL` | vide (`/api`) | frontend seulement, au build : adresse de l'API quand elle est sur un autre domaine (Render) |
| `POSTGRES_USER` / `_PASSWORD` / `_DB` | `fpl` / — / `fpl` | utilisés par docker compose |
| `RAG_ENABLED` | `false` | active les explications RAG |
| `INSTALL_RAG` | `false` | image API avec PyTorch et FlagEmbedding |
| `QDRANT_URL` | `http://localhost:6333` | URL du cluster Qdrant hébergé (`https://…:6333`) ; `:memory:` ou un chemin local pour les tests |
| `QDRANT_API_KEY` | vide | clé d'API du cluster (Qdrant Cloud ou serveur protégé) |
| `QDRANT_HOST` / `QDRANT_PORT` | vide / `6333` | Render : nom interne du service Qdrant (remplace `QDRANT_URL`) |
| `RAG_AUTO_INGEST` | `false` | indexe les textes au démarrage si l'index est absent (Render) |
| `QDRANT_COLLECTION` | `aviation_docs` | alias interrogé par l'API |
| `EMBEDDING_MODEL` / `RERANKER_MODEL` | `BAAI/bge-m3` / `BAAI/bge-reranker-v2-m3` | `hash` / `none` pour des tests sans modèle |
| `ANTHROPIC_API_KEY` | vide | reformulation des explications par Claude |
| `ANTHROPIC_MODEL` | `claude-haiku-5-5` | `claude-sonnet-5-5` si la qualité ne suffit pas |

## 10. API

Documentation interactive : `http://localhost:8000/docs`.

| Méthode | Endpoint | Rôle |
|---|---|---|
| GET | `/ref/aerodromes?q=`, `/ref/aircraft-types?q=`, `/ref/operators?q=` | autocomplétion |
| POST | `/ref/reload` · GET `/ref/candidates` | rechargement des référentiels · données à ajouter |
| GET | `/rules` · `/rules/settings` | catalogue des règles (avec fréquence) · paramètres de l'exploitation |
| GET | `/help/{case}` | instruction officielle d'une case |
| POST | `/flight-plans/validate` | contrôle sans enregistrer (erreurs, amendements, aperçu du message) |
| POST | `/fpl-message/parse` | message FPL texte → plan structuré |
| POST | `/flight-plans` · PUT `/flight-plans/{id}` | soumission · resoumission après renvoi |
| GET | `/agent/queue` · `/flight-plans` · `/flight-plans/{id}` | file de l'agent · liste · détail |
| POST | `/flight-plans/{id}/findings/{fid}/decision` | `accepte` (option) · `modifie` (valeur) · `rejete` (motif) |
| POST | `/flight-plans/{id}/approve` · `/flight-plans/{id}/return` | décision finale de l'agent |
| GET | `/flight-plans/{id}/messages` | historique des messages traités et définitifs |

## 11. Amendement ASECNA/SOFIA du 09/12/2026

- **Interface** : organisation reprise de SOFIA-Briefing (blocs *Aéronef* et *Vol*, une colonne, astérisque des champs obligatoires, aide « ? » sous chaque champ, boutons L/M/H/J, I/V/Y/Z, S/N/G/M/X, unités de vitesse et de niveau, nombre d'aéronefs −/+, durée en h et min, 10a et 10b repliables et distinctes, PBN/ et STS/ en cases à cocher, récapitulatif avant soumission). SOFIA sert de référence visuelle uniquement : aucune règle française n'est appliquée. Identité ASECNA (logo non modifié, bleu, cyan, or), affichage adapté au mobile.
- **Retirés** : `ZZZZ_ALTN_MANQUANT`, `DEGAGEMENT_EGAL_DEST`, contrôles de référentiel des dégagements, `AUTONOMIE_INSUFFISANTE`, déplacement automatique STS/ → RMK/. Aucune fonction du §8 n'existe (retard > 30 min, nuit aéronautique, lever/coucher du soleil, survol maritime, VFR de nuit, transmission sous 20 min, DLA, seuils d'autonomie).
- **Modifiés** : absence d'une liste locale (aérodrome, type, exploitant) → « à vérifier » ; fenêtre 30 min – 120 h comptée depuis la **réception** ; DOF/ absent → convention exposée et confirmation demandée ; EET/ non comparé si un élément est mal formé.
- **Ajoutés** : `CODES_10_DOUBLON`, `FORMAT_ROUTE`, `FORMAT_E19` (format seul), `RVSM_SANS_W` (piste FL280), `FL420_A_VERIFIER`, `VFR_AU_DESSUS_FL145`, codes PBN/ répétés.
- **Workflow** : valeurs d'origine conservées (`original_flight_plan`), arbitrage documenté d'une anomalie bloquante (décision `arbitre`, motif + pièce justificative), statut du contrôle (`control_status`) distinct de la décision (`status`). Explication sans preuve documentaire : « À vérifier par l'agent AIM ».

### Catalogue amendé V1.3 (10/12/2026)

Le catalogue intégré contient exactement les 47 règles du PDF « Moteur de règles FPL Checker – catalogue amendé V1.3 », avec leur case et leur gravité (`tests/test_catalogue_v13.py` le vérifie). Nouveautés : `FORMAT_CASE10A`, `FORMAT_CASE10B`, `FORMAT_E` (E/ strictement supérieur à la durée de la case 16), `FPL_DEPOT_FENETRE_MANEX` (fenêtre 30 min – 120 h quand DOF/ est absent), règles locales MANEX AL (`RVSM_W_MANQUANT`, `FL420_HORS_RVSM`, `VFR_AU_DESSUS_FL145`) dans une catégorie « local ». STS/HEAD n'est plus déduit de l'indicatif.

Les durées HHMM (case 16, E/, EET/, DLE/) utilisent le composant `DurationInput` : champs HH et MM ou saisie guidée (« 1h30 », « 1:30 », « 01 30 », « 0130 », « 130 »), saisies ambiguës à confirmer, minutes ≥ 60 signalées avec une proposition à valider.

### Explications documentées à la demande (22/12/2026)

Le contrôle en direct (`/flight-plans/validate`) n'appelle plus le RAG : il joint l'explication du catalogue et répond en quelques millisecondes. L'explication documentée (Qdrant + bge-m3 + reranker + Claude) est calculée anomalie par anomalie, au clic sur « Explication documentée », via `POST /findings/explain`.

## 12. Limites connues et suites

- **Authentification** : non incluse. L'opérateur et l'agent se nomment dans l'interface. À ajouter avant la production, avec des rôles (opérateur, agent, administrateur des référentiels).
- **Transmission** : le message définitif est affiché et copiable. L'envoi automatique vers l'AFTN ou l'AMHS reste à décider.
- **Messages de mise à jour** : modification (CHG), annulation (CNL) et retard (DLA) ne sont pas couverts par la version 1.
- **RAG** : le pipeline a été testé avec un embedder de substitution (`EMBEDDING_MODEL=hash`) et Qdrant en local. Avec `bge-m3`, lancez `python -m app.rag.ingest_docs` et vérifiez que les contrôles de qualité passent.
- **Routes et points de report** : la case 15 est contrôlée dans sa syntaxe (éléments de route), pour les transitions VFR/IFR et les règles locales de niveau. La validation opérationnelle des routes exige des données AIRAC.
- **Migration** : `init_db()` ajoute automatiquement les colonnes `flight_plans.original_payload` et `amendments.reference` à une base existante (Render compris). Pour les évolutions suivantes, passer par des migrations Alembic.
- **Questions ouvertes** :
  - la liste `fir_eet.csv` contient `FYWH` et `FVHA`, alors que le journal utilise `FYWF` (Windhoek) et `FVHF` (Harare) : sont-ce des fautes de frappe ?
  - la section 1 du cahier des charges du 07/12/2026 était absente du document reçu ;
  - `FCOM` (Makoua) a été retiré du Doc 7910 en version 3 : est-ce volontaire ?
  - MANEX AL (non fourni) : confirmer la formulation exacte de la fenêtre 30 min / 120 h, du contrôle RVSM/W, de FL420 et du VFR au-dessus du FL145, ainsi que leur gravité ;
  - il faut la liste complète des préfixes de vols d'État.
