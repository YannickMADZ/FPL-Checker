"""Explication des erreurs par RAG : passages officiels (Qdrant) + reformulation par Claude.

Le RAG n'intervient qu'APRÈS la détection : il explique et cite, il ne décide jamais.
Sans clé API Anthropic, l'explication reprend le passage officiel le plus pertinent.
"""
from __future__ import annotations

import logging

from ..config import get_settings
from ..rules import CATALOG, Finding
from .embedder import get_embedder, get_reranker
from .store import get_client, hybrid_search

log = logging.getLogger(__name__)

SYSTEM = (
    "Tu aides des agents AIM à comprendre une anomalie détectée dans un plan de vol OACI. "
    "Réponds en français, en deux phrases au plus, UNIQUEMENT à partir des passages fournis. "
    "N'invente jamais de disposition, de code, de référence ni de correction. "
    "Termine par la référence entre parenthèses : (document, section, page). "
    "Si les passages ne permettent pas de conclure, écris exactement : « Les documents disponibles ne "
    "permettent pas de conclure : vérification humaine nécessaire. »"
)


class RagExplainer:
    name = "rag"

    def __init__(self, fallback):
        s = get_settings()
        self.settings = s
        self.fallback = fallback
        self.client = get_client()
        self.client.get_collection(s.qdrant_collection)  # échoue tôt si l'index n'existe pas
        self.embedder = get_embedder()
        self.reranker = get_reranker()
        self.llm = None
        if s.anthropic_api_key:
            import anthropic
            self.llm = anthropic.Anthropic(api_key=s.anthropic_api_key)
        self._cache: dict[tuple, str] = {}

    # --------------------------------------------------------------------- recherche
    def search(self, query: str, cases: list[str] | None = None, indicator: str | None = None, top: int = 3):
        enc = self.embedder.encode([query])[0]
        points = hybrid_search(self.client, self.settings.qdrant_collection, enc, cases, indicator, limit=20)
        if indicator and not points:  # repli : toute la case
            points = hybrid_search(self.client, self.settings.qdrant_collection, enc, cases, None, limit=20)
        texts = [p.payload["text"] for p in points]
        scores = self.reranker.scores(query, texts)
        ranked = sorted(zip(points, scores), key=lambda x: x[1], reverse=True)[:top]
        return [{**p.payload, "score": round(s, 4)} for p, s in ranked]

    @staticmethod
    def _cite(p: dict) -> str:
        return f"{p['title']}, {p['section']}, p. {p['page']}"

    # --------------------------------------------------------------------- API publique
    def explain(self, f: Finding) -> str:
        key = (f.code, f.detail)
        if key in self._cache:
            return self._cache[key]
        try:
            info = CATALOG.get(f.code)
            cases = ["".join(ch for ch in c if ch.isdigit()) for c in f.case.split("/")] + ["18"]
            cases = [c for c in cases if c]
            indicator = f.field.split(".", 1)[1] if f.field.startswith("case18.") else None
            query = f"{info.explanation if info else ''} {f.detail}"
            passages = self.search(query, cases, indicator)
            if not passages:
                return self.fallback.explain(f) + (
                    " Aucun passage des documents indexés ne permet de conclure : vérification humaine nécessaire.")
            if self.llm:
                ctx = "\n\n".join(f"[{self._cite(p)}]\n{p['text']}" for p in passages)
                resp = self.llm.messages.create(
                    model=self.settings.anthropic_model, max_tokens=300, system=SYSTEM,
                    messages=[{"role": "user", "content":
                               f"Erreur détectée : {f.detail} (règle {f.code}).\n\nPassages :\n{ctx}"}])
                text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text").strip()
            else:
                best = passages[0]
                excerpt = " ".join(best["text"].split())[:400]
                text = f"{info.explanation if info else f.detail} Extrait : « {excerpt}… » ({self._cite(best)})"
            self._cache[key] = text
            return text
        except Exception as exc:
            log.warning("Explication RAG impossible pour %s : %s", f.code, exc)
            return self.fallback.explain(f)

    def help(self, case: str) -> dict:
        base = self.fallback.help(case)
        try:
            passages = self.search(f"Instructions pour remplir la case {case}", [case], top=3)
        except Exception as exc:
            log.warning("Aide RAG impossible pour la case %s : %s", case, exc)
            passages = []
        return {**base, "passages": passages, "engine": self.name}
