"""Vector store foundation: ChromaDB + sentence-transformers embeddings."""

from __future__ import annotations

import json
from typing import Any

import chromadb

from core.config import CHROMA_DIR, EMBED_MODEL_NAME

_embed_model = None
_client: chromadb.PersistentClient | None = None


def _get_embed_model():
    """Lazy-load and cache the sentence-transformers model."""
    global _embed_model
    if _embed_model is None:
        from sentence_transformers import SentenceTransformer

        _embed_model = SentenceTransformer(EMBED_MODEL_NAME)
    return _embed_model


def _coerce_metadata(meta: dict[str, Any]) -> dict[str, str | int | float | bool]:
    """Coerce metadata values to types ChromaDB accepts."""
    out: dict[str, str | int | float | bool] = {}
    for key, value in meta.items():
        if isinstance(value, (str, int, float, bool)):
            out[key] = value
        elif isinstance(value, list):
            out[key] = "; ".join(str(item) for item in value)
        elif value is None:
            out[key] = ""
        elif isinstance(value, dict):
            out[key] = json.dumps(value, ensure_ascii=False)
        else:
            out[key] = str(value)
    return out


def get_client() -> chromadb.PersistentClient:
    """Return the shared ChromaDB persistent client."""
    global _client
    if _client is None:
        CHROMA_DIR.mkdir(parents=True, exist_ok=True)
        _client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    return _client


def get_jobs_collection() -> chromadb.Collection:
    """Return the jobs collection, creating it if needed."""
    return get_client().get_or_create_collection(
        name="jobs", metadata={"hnsw:space": "cosine"}
    )


def get_cvs_collection() -> chromadb.Collection:
    """Return the cvs collection, creating it if needed."""
    return get_client().get_or_create_collection(
        name="cvs", metadata={"hnsw:space": "cosine"}
    )


def embed_text(text: str) -> list[float]:
    """Embed a single text string, returning a 384-d float vector."""
    model = _get_embed_model()
    return model.encode(text, normalize_embeddings=True).tolist()


def add_job(job_id: str, text: str, metadata: dict) -> None:
    """Upsert a single job into the jobs collection."""
    get_jobs_collection().upsert(
        ids=[job_id],
        embeddings=[embed_text(text)],
        documents=[text],
        metadatas=[_coerce_metadata(metadata)],
    )


def add_cv(cv_id: str, text: str, metadata: dict) -> None:
    """Upsert a single CV into the cvs collection."""
    get_cvs_collection().upsert(
        ids=[cv_id],
        embeddings=[embed_text(text)],
        documents=[text],
        metadatas=[_coerce_metadata(metadata)],
    )


def query_jobs_by_cv(cv_text: str, top_k: int = 20) -> list[dict]:
    """Query jobs collection with CV text."""
    col = get_jobs_collection()
    if col.count() == 0:
        return []
    results = col.query(
        query_embeddings=[embed_text(cv_text)],
        n_results=min(top_k, col.count()),
        include=["distances", "metadatas", "documents"],
    )
    return _unpack_results(results)


def query_cvs_by_job(job_text: str, top_k: int = 20) -> list[dict]:
    """Query cvs collection with job text."""
    col = get_cvs_collection()
    if col.count() == 0:
        return []
    results = col.query(
        query_embeddings=[embed_text(job_text)],
        n_results=min(top_k, col.count()),
        include=["distances", "metadatas", "documents"],
    )
    return _unpack_results(results)


def _unpack_results(results: dict) -> list[dict]:
    """Convert ChromaDB query results into a flat list of dicts."""
    out = []
    ids = results["ids"][0]
    dists = results["distances"][0]
    metas = results["metadatas"][0]
    docs = results["documents"][0]
    for idx in range(len(ids)):
        out.append(
            {
                "id": ids[idx],
                "score": 1.0 - dists[idx],
                "metadata": metas[idx],
                "document": docs[idx],
            }
        )
    return out


def count_jobs() -> int:
    """Return the number of documents in the jobs collection."""
    return get_jobs_collection().count()


def count_cvs() -> int:
    """Return the number of documents in the cvs collection."""
    return get_cvs_collection().count()


def reset_client() -> None:
    """Discard the cached ChromaDB client so the next call recreates it.

    Call this after deleting or replacing the Chroma directory (e.g. in rebuild
    scripts) so stale handles do not survive into the new database.
    """
    global _client
    _client = None


if __name__ == "__main__":
    print(f"Chroma path: {CHROMA_DIR}")
    collections = get_client().list_collections()
    for col in collections:
        print(f"  collection '{col.name}': {col.count()} docs")
    if not collections:
        print("  (no collections yet)")

    sample = "Python developer with machine learning - مطور بايثون"
    vec = embed_text(sample)
    print(f"Embedding dim: {len(vec)}")
    print(f"First 5 values: {vec[:5]}")
