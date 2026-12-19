"""Modèles locaux : embedding `BAAI/bge-m3` (dense + sparse) et reranker `bge-reranker-v2-m3`.

Le même Embedder sert à l'ingestion et aux requêtes de l'API : les vecteurs restent
comparables. `HashEmbedder` est un substitut léger pour les tests (aucun modèle à télécharger).
"""
from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass
from functools import lru_cache

from ..config import get_settings


@dataclass
class Encoded:
    dense: list[float]
    sparse: dict[int, float]


class BgeM3Embedder:
    def __init__(self, model_name: str):
        try:
            from FlagEmbedding import BGEM3FlagModel  # dépendance lourde, chargée à la demande
        except ModuleNotFoundError as e:
            raise SystemExit(
                "FlagEmbedding absent : l'image a été construite sans INSTALL_RAG=true. Reconstruire avec "
                "« docker compose build --no-cache --build-arg INSTALL_RAG=true api ».") from e
        self.model = BGEM3FlagModel(model_name, use_fp16=False)

    def encode(self, texts: list[str], batch_size: int = 8) -> list[Encoded]:
        out = self.model.encode(texts, batch_size=batch_size, max_length=8192,
                                return_dense=True, return_sparse=True, return_colbert_vecs=False)
        return [Encoded(dense=[float(x) for x in d],
                        sparse={int(k): float(v) for k, v in lw.items()})
                for d, lw in zip(out["dense_vecs"], out["lexical_weights"])]


class HashEmbedder:
    """Embedding déterministe sans modèle (tests et démonstrations hors ligne)."""
    dim = 256

    def encode(self, texts: list[str], batch_size: int = 8) -> list[Encoded]:
        res = []
        for t in texts:
            toks = re.findall(r"[A-Za-zÀ-ÿ0-9/]+", t.upper())
            dense = [0.0] * self.dim
            sparse: dict[int, float] = {}
            for tok in toks:
                h = int(hashlib.md5(tok.encode()).hexdigest(), 16)
                dense[h % self.dim] += 1.0
                sparse[h % 100_000] = sparse.get(h % 100_000, 0.0) + 1.0
            norm = math.sqrt(sum(x * x for x in dense)) or 1.0
            res.append(Encoded(dense=[x / norm for x in dense], sparse=sparse))
        return res


class BgeReranker:
    def __init__(self, model_name: str):
        from FlagEmbedding import FlagReranker
        self.model = FlagReranker(model_name, use_fp16=False)

    def scores(self, query: str, passages: list[str]) -> list[float]:
        if not passages:
            return []
        s = self.model.compute_score([[query, p] for p in passages], normalize=True)
        return [float(x) for x in (s if isinstance(s, list) else [s])]


class NoReranker:
    def scores(self, query: str, passages: list[str]) -> list[float]:
        return [1.0 / (i + 1) for i in range(len(passages))]  # garde l'ordre de la fusion RRF


@lru_cache
def get_embedder():
    s = get_settings()
    return HashEmbedder() if s.embedding_model == "hash" else BgeM3Embedder(s.embedding_model)


@lru_cache
def get_reranker():
    s = get_settings()
    return NoReranker() if s.reranker_model in ("", "none") else BgeReranker(s.reranker_model)
