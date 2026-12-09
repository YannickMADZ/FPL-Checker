"""Accès Qdrant : collection versionnée + alias, recherche hybride dense/sparse (RRF)."""
from __future__ import annotations

from functools import lru_cache

from qdrant_client import QdrantClient, models

from ..config import get_settings


@lru_cache
def get_client() -> QdrantClient:
    s = get_settings()
    url = f"http://{s.qdrant_host}:{s.qdrant_port}" if s.qdrant_host else s.qdrant_url
    # ":memory:" ou un chemin local permettent de tester sans serveur Qdrant
    if url == ":memory:":
        return QdrantClient(location=":memory:")
    if not url.startswith("http"):
        return QdrantClient(path=url)
    # Qdrant Cloud ou serveur distant : URL https + clé d'API
    return QdrantClient(url=url, api_key=s.qdrant_api_key or None, timeout=30)


def create_collection(client: QdrantClient, name: str, dim: int) -> None:
    client.create_collection(
        collection_name=name,
        vectors_config={"dense": models.VectorParams(size=dim, distance=models.Distance.COSINE)},
        sparse_vectors_config={"sparse": models.SparseVectorParams()},
    )
    for f in ("document", "case", "indicator"):
        client.create_payload_index(name, field_name=f, field_schema=models.PayloadSchemaType.KEYWORD)


def point(chunk, enc) -> models.PointStruct:
    return models.PointStruct(
        id=chunk.id,
        vector={"dense": enc.dense,
                "sparse": models.SparseVector(indices=list(enc.sparse.keys()), values=list(enc.sparse.values()))},
        payload=chunk.payload())


def alias_target(client: QdrantClient, alias: str) -> str | None:
    for a in client.get_aliases().aliases:
        if a.alias_name == alias:
            return a.collection_name
    return None


def switch_alias(client: QdrantClient, alias: str, collection: str) -> None:
    ops = []
    if alias_target(client, alias):
        ops.append(models.DeleteAliasOperation(delete_alias=models.DeleteAlias(alias_name=alias)))
    ops.append(models.CreateAliasOperation(create_alias=models.CreateAlias(collection_name=collection,
                                                                             alias_name=alias)))
    client.update_collection_aliases(change_aliases_operations=ops)


def hybrid_search(client: QdrantClient, collection: str, enc, cases: list[str] | None = None,
                  indicator: str | None = None, limit: int = 20):
    must = []
    if cases:
        must.append(models.FieldCondition(key="case", match=models.MatchAny(any=cases)))
    if indicator:
        must.append(models.FieldCondition(key="indicator", match=models.MatchValue(value=indicator)))
    flt = models.Filter(must=must) if must else None
    sparse = models.SparseVector(indices=list(enc.sparse.keys()), values=list(enc.sparse.values()))
    res = client.query_points(
        collection_name=collection,
        prefetch=[models.Prefetch(query=enc.dense, using="dense", filter=flt, limit=limit),
                  models.Prefetch(query=sparse, using="sparse", filter=flt, limit=limit)],
        query=models.FusionQuery(fusion=models.Fusion.RRF),
        limit=limit, with_payload=True,
    )
    return res.points
