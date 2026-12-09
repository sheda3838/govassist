"""Index official facts for document search (GA-024).

Reads data/raw/<slug>.md for every service in the database, splits it into citable chunks,
embeds them with Gemini and stores them in the `chunks` collection. A service whose chunks haven't
changed is skipped, so re-running is cheap.

    python -m app.index_documents              # all services
    python -m app.index_documents passport     # one service
"""

import asyncio
import sys
from pathlib import Path

from pymongo.asynchronous.database import AsyncDatabase

from app.config import REPO_ROOT
from app.rag.chunking import chunk_markdown
from app.rag.embeddings import Embedder
from app.rag.store import existing_hashes, replace_service_chunks

RAW_DIR = REPO_ROOT / "data" / "raw"


async def index_service(
    db: AsyncDatabase, embedder: Embedder, slug: str, raw_dir: Path = RAW_DIR
) -> str:
    path = raw_dir / f"{slug}.md"
    if not path.exists():
        return "no raw file"
    chunks = chunk_markdown(path.read_text(encoding="utf-8"), slug)
    if {c.hash for c in chunks} == await existing_hashes(db, slug):
        return f"unchanged ({len(chunks)} chunks)"
    vectors = await embedder.embed_documents([c.text for c in chunks])
    await replace_service_chunks(db, slug, chunks, vectors)
    return f"indexed {len(chunks)} chunks"


async def index_all(
    db: AsyncDatabase, embedder: Embedder, slugs: list[str] | None = None, raw_dir: Path = RAW_DIR
) -> dict[str, str]:
    slugs = slugs or [d["_id"] async for d in db.services.find({}, {"_id": 1})]
    return {slug: await index_service(db, embedder, slug, raw_dir) for slug in sorted(slugs)}


async def _main(slugs: list[str]) -> None:
    from app.db import close, get_db
    from app.rag.embeddings import get_embedder

    try:
        for slug, result in (await index_all(get_db(), get_embedder(), slugs)).items():
            print(f"{slug}: {result}")
    finally:
        await close()


if __name__ == "__main__":
    asyncio.run(_main(sys.argv[1:]))
