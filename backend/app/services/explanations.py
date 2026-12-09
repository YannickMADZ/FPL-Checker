"""Explications des erreurs et aide contextuelle.

- RAG activé (RAG_ENABLED=true) : passage officiel retrouvé dans Qdrant + reformulation Claude.
- RAG désactivé ou indisponible : explication de repli du catalogue des règles.
Dans tous les cas, l'explication n'influence jamais la détection des erreurs.
"""
from __future__ import annotations

import logging
from functools import lru_cache

from ..config import get_settings
from ..rules import CATALOG, Finding

log = logging.getLogger(__name__)


class StaticExplainer:
    name = "statique"

    def explain(self, f: Finding) -> str:
        info = CATALOG.get(f.code)
        text = info.explanation if info else f.detail
        if f.severity == "a_verifier":
            text += " Les documents disponibles ne permettent pas de conclure : vérification humaine nécessaire."
        return text

    def help(self, case: str) -> dict:
        rules = [{"code": c, "explanation": i.explanation, "source": i.source, "severity": i.severity}
                 for c, i in CATALOG.items()
                 if case in i.case.split("/") or (case == "10" and any(x.startswith("10") for x in i.case.split("/")))]
        return {"case": case, "passages": [], "rules": rules, "engine": self.name}


@lru_cache
def get_explainer():
    s = get_settings()
    if s.rag_enabled:
        try:
            from ..rag.explain import RagExplainer
            return RagExplainer(fallback=StaticExplainer())
        except Exception as exc:  # dépendances absentes, Qdrant injoignable…
            log.warning("RAG indisponible, explications statiques utilisées : %s", exc)
    return StaticExplainer()
