"""Text -> vector with Gemini embeddings (GA-024)."""

import hashlib
import math
import re
from typing import Protocol

from app.config import settings

BATCH = 50


class Embedder(Protocol):
    async def embed_documents(self, texts: list[str]) -> list[list[float]]: ...
    async def embed_query(self, text: str) -> list[float]: ...


def normalise(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vector)) or 1.0
    return [x / norm for x in vector]


class GeminiEmbedder:
    def __init__(self, model: str | None = None, dims: int | None = None) -> None:
        from google import genai

        self.client = genai.Client(api_key=settings.gemini_api_key.get_secret_value())
        self.model = model or settings.gemini_embedding_model
        self.dims = dims or settings.embedding_dims

    async def _embed(self, texts: list[str], task: str) -> list[list[float]]:
        from google.genai import types

        config = types.EmbedContentConfig(output_dimensionality=self.dims, task_type=task)
        vectors: list[list[float]] = []
        for start in range(0, len(texts), BATCH):
            batch = texts[start : start + BATCH]
            # One Content per text: gemini-embedding-2 merges a plain list of strings into a
            # single embedding, which would silently give every chunk the same vector.
            contents = [types.Content(parts=[types.Part(text=t)]) for t in batch]
            result = await self.client.aio.models.embed_content(
                model=self.model, contents=contents, config=config
            )
            if len(result.embeddings) != len(batch):
                raise RuntimeError(
                    f"Expected {len(batch)} embeddings, got {len(result.embeddings)}"
                )
            vectors += [normalise(e.values) for e in result.embeddings]
        return vectors

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return await self._embed(texts, "RETRIEVAL_DOCUMENT")

    async def embed_query(self, text: str) -> list[float]:
        return (await self._embed([text], "RETRIEVAL_QUERY"))[0]


class HashingEmbedder:
    """Deterministic offline embedder for tests: texts sharing words get similar vectors."""

    def __init__(self, dims: int = 768) -> None:
        self.dims = dims

    def _vector(self, text: str) -> list[float]:
        v = [0.0] * self.dims
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            if len(word) > 2:
                v[int(hashlib.md5(word.encode()).hexdigest(), 16) % self.dims] += 1.0
        return normalise(v)

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(t) for t in texts]

    async def embed_query(self, text: str) -> list[float]:
        return self._vector(text)


_embedder: Embedder | None = None


def get_embedder() -> Embedder:
    global _embedder
    if _embedder is None:
        _embedder = GeminiEmbedder()
    return _embedder
