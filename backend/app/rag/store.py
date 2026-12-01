"""Store chunks with embeddings and search them (GA-024).

Search uses MongoDB Atlas Vector Search (index `chunks_vector`). Where that isn't available (local
MongoDB in CI, or the index is still building) it falls back to exact cosine similarity in Python,
which is fine for a few thousand chunks.
"""

from datetime import UTC, datetime

from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import OperationFailure

from app.rag.chunking import Chunk

VECTOR_INDEX = "chunks_vector"
FALLBACK_LIMIT = 5000


def score(a: list[float], b: list[float]) -> float:
    """Same scale as Atlas cosine vectorSearchScore: (1 + cosine) / 2, for normalised vectors."""
    return (1 + sum(x * y for x, y in zip(a, b, strict=True))) / 2


async def replace_service_chunks(
    db: AsyncDatabase, slug: str, chunks: list[Chunk], vectors: list[list[float]]
) -> None:
    now = datetime.now(UTC)
    docs = [
        {
            "service_slug": c.service_slug,
            "lang": c.lang,
            "title": c.title,
            "text": c.text,
            "source_url": c.source_url,
            "sources": c.sources,
            "hash": c.hash,
            "embedding": v,
            "indexed_at": now,
        }
        for c, v in zip(chunks, vectors, strict=True)
    ]
    await db.chunks.delete_many({"service_slug": slug})
    if docs:
        await db.chunks.insert_many(docs)


async def existing_hashes(db: AsyncDatabase, slug: str) -> set[str]:
    return {d["hash"] async for d in db.chunks.find({"service_slug": slug}, {"hash": 1})}


async def search(
    db: AsyncDatabase, vector: list[float], k: int = 5, service_slug: str | None = None
) -> list[dict]:
    """Top-k chunks by similarity, each with a `score` between 0 and 1."""
    query = {"service_slug": service_slug} if service_slug else {}
    try:
        stage = {
            "index": VECTOR_INDEX,
            "path": "embedding",
            "queryVector": vector,
            "numCandidates": max(50, k * 10),
            "limit": k,
        }
        if query:
            stage["filter"] = query
        pipeline = [
            {"$vectorSearch": stage},
            {"$project": {"embedding": 0, "score": {"$meta": "vectorSearchScore"}}},
        ]
        results = [d async for d in await db.chunks.aggregate(pipeline)]
        if results:
            return results
    except OperationFailure:
        pass  # no vector search here (local MongoDB) or index not ready yet

    candidates = [d async for d in db.chunks.find(query).limit(FALLBACK_LIMIT)]
    for d in candidates:
        d["score"] = score(vector, d.pop("embedding"))
    return sorted(candidates, key=lambda d: d["score"], reverse=True)[:k]
