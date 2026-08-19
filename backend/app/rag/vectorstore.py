"""ChromaDB vector store for policy chunks."""

from __future__ import annotations

import logging
from typing import Any

import numpy as np

from app.config import get_settings
from app.rag.embeddings import HashingTfidfEmbedding

logger = logging.getLogger(__name__)

COLLECTION_NAME = "omnicare_policy"

_embedding = HashingTfidfEmbedding()
_client: Any | None = None
_collection: Any | None = None
_fallback_chunks: list[dict[str, Any]] = []


def _prepare_sqlite() -> None:
    """Work around older system SQLite versions in slim Docker images."""
    try:
        import pysqlite3  # type: ignore

        import sys

        sys.modules["sqlite3"] = pysqlite3
    except ImportError:
        return


def get_client() -> Any:
    global _client
    if _client is not None:
        return _client

    try:
        _prepare_sqlite()
        import chromadb
        from chromadb.config import Settings as ChromaSettings
    except Exception as exc:
        logger.warning("ChromaDB is unavailable (%s); using in-memory retrieval", exc)
        return None

    chroma_dir = get_settings().resolved_chroma_dir
    chroma_settings = ChromaSettings(anonymized_telemetry=False, allow_reset=True)
    if chroma_dir is not None:
        chroma_dir.mkdir(parents=True, exist_ok=True)
        _client = chromadb.PersistentClient(path=str(chroma_dir), settings=chroma_settings)
        logger.info("Using persistent ChromaDB at %s", chroma_dir)
    else:
        _client = chromadb.Client(settings=chroma_settings)
        logger.info("Using in-memory ChromaDB client")
    return _client


def get_collection() -> Any:
    global _collection
    if _collection is None:
        client = get_client()
        if client is None:
            return None
        _collection = client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )
    return _collection


def reset_vectorstore() -> None:
    global _client, _collection, _fallback_chunks
    _fallback_chunks = []
    if _client is not None:
        try:
            _client.delete_collection(COLLECTION_NAME)
        except Exception:
            pass
    _collection = None
    _client = None


def upsert_chunks(chunks: list[dict[str, str]]) -> None:
    """Store policy sections in ChromaDB (with an in-memory fallback)."""
    global _fallback_chunks
    _fallback_chunks = [
        {
            **chunk,
            "embedding": _embedding.embed_query(f"{chunk['section']}\n{chunk['content']}"),
        }
        for chunk in chunks
    ]

    ids = [f"policy-{index}" for index in range(len(chunks))]
    documents = [chunk["content"] for chunk in chunks]
    metadatas = [{"section": chunk["section"], "source": chunk["source"]} for chunk in chunks]
    embeddings = _embedding.embed_documents(
        [f"{chunk['section']}\n{chunk['content']}" for chunk in chunks]
    )

    try:
        collection = get_collection()
        if collection is None:
            logger.warning("ChromaDB collection unavailable; using in-memory retrieval")
            return
        existing = collection.get()
        if existing and existing.get("ids"):
            collection.delete(ids=existing["ids"])
        collection.add(ids=ids, documents=documents, metadatas=metadatas, embeddings=embeddings)
        logger.info("Indexed %s policy chunks in ChromaDB", len(chunks))
    except Exception:
        logger.exception("ChromaDB upsert failed; lexical fallback retrieval will be used")


def query_chunks(query: str, k: int = 3) -> list[dict[str, Any]]:
    if not query.strip():
        return []

    query_embedding = _embedding.embed_query(query)
    try:
        collection = get_collection()
        result = collection.query(
            query_embeddings=[query_embedding],
            n_results=min(k, max(collection.count(), 1)),
            include=["documents", "metadatas", "distances"],
        )
        documents = (result.get("documents") or [[]])[0]
        metadatas = (result.get("metadatas") or [[]])[0]
        distances = (result.get("distances") or [[]])[0]
        hits: list[dict[str, Any]] = []
        for document, metadata, distance in zip(documents, metadatas, distances):
            metadata = metadata or {}
            score = 1.0 - float(distance) if distance is not None else None
            hits.append(
                {
                    "section": metadata.get("section", "Unknown section"),
                    "content": document or "",
                    "source": metadata.get("source", "OmniCare General Insurance Policy 2026"),
                    "score": score,
                }
            )
        if hits:
            return hits
    except Exception:
        logger.exception("ChromaDB query failed; using in-memory fallback")

    return _fallback_query(query_embedding, k)


def _fallback_query(query_embedding: list[float], k: int) -> list[dict[str, Any]]:
    if not _fallback_chunks:
        return []
    query_vec = np.array(query_embedding, dtype=np.float32)
    ranked: list[dict[str, Any]] = []
    for chunk in _fallback_chunks:
        stored = np.array(chunk["embedding"], dtype=np.float32)
        denom = float(np.linalg.norm(query_vec) * np.linalg.norm(stored))
        score = float(np.dot(query_vec, stored) / denom) if denom else 0.0
        ranked.append(
            {
                "section": chunk["section"],
                "content": chunk["content"],
                "source": chunk["source"],
                "score": score,
            }
        )
    ranked.sort(key=lambda item: item["score"], reverse=True)
    return ranked[:k]
