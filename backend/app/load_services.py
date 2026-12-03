"""Load structured service data into MongoDB (used by GA-011).

Reads data/structured/categories.json and data/structured/services/*.json, validates every file
against the stored-document models, and upserts them. Nothing is written if any file is invalid.

    python -m app.load_services                 # from data/structured
    python -m app.load_services path/to/dir     # another folder with the same layout
"""

import asyncio
import json
import sys
from pathlib import Path

from pydantic import ValidationError
from pymongo import ReplaceOne
from pymongo.asynchronous.database import AsyncDatabase

from app.config import REPO_ROOT
from app.schemas.catalogue import CategoryDoc, ServiceDoc

DEFAULT_DIR = REPO_ROOT / "data" / "structured"


class DataError(Exception):
    pass


def _prerequisite_loops(raws: list[dict]) -> list[str]:
    """A journey must have an order: service A can't (indirectly) need service B and B need A."""
    needs = {r["_id"]: [p.get("service") for p in r.get("prerequisites", [])] for r in raws}
    errors, done = [], set()

    def visit(slug: str, path: list[str]) -> None:
        if slug in path:
            errors.append("prerequisites loop: " + " -> ".join([*path[path.index(slug) :], slug]))
            return
        if slug in done or slug not in needs:
            return
        for nxt in needs[slug]:
            visit(nxt, [*path, slug])
        done.add(slug)

    for slug in needs:
        visit(slug, [])
    return errors


def read(folder: Path) -> tuple[list[dict], list[dict]]:
    """Validate the folder and return (categories, services) as MongoDB documents."""
    errors: list[str] = []
    categories, services = [], []

    cat_file = folder / "categories.json"
    if cat_file.exists():
        for i, raw in enumerate(json.loads(cat_file.read_text(encoding="utf-8"))):
            try:
                categories.append(CategoryDoc.model_validate(raw).model_dump(by_alias=True))
            except ValidationError as e:
                errors.append(f"categories.json[{i}]: {e}")

    raws: list[dict] = []  # parsed files, valid or not, for the cross-file checks below
    for path in sorted((folder / "services").glob("*.json")):
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            errors.append(f"{path.name}: not valid JSON: {e}")
            continue
        raw.setdefault("_id", path.stem)
        raws.append(raw)
        if path.stem != raw["_id"]:
            errors.append(f"{path.name}: file name must equal _id '{raw['_id']}'")
        try:
            doc = ServiceDoc.model_validate(raw)
        except ValidationError as e:
            errors.append(f"{path.name}: {e}")
            continue
        services.append(doc.model_dump(by_alias=True, mode="json", exclude_none=True))

    # Cross-file checks use every parsed file, so one broken file doesn't cause false errors
    # in the others (e.g. "related service 'nic' is not in the data").
    known = {c["_id"] for c in categories}
    slugs = {r["_id"] for r in raws}
    for r in raws:
        if known and r.get("category") not in known:
            errors.append(f"{r['_id']}: unknown category '{r.get('category')}'")
        for rel in r.get("related", []):
            if rel not in slugs:
                errors.append(f"{r['_id']}: related service '{rel}' is not in the data")
        for p in r.get("prerequisites", []):
            if p.get("service") not in slugs:
                errors.append(
                    f"{r['_id']}: prerequisite service '{p.get('service')}' is not in the data"
                )
    errors += _prerequisite_loops(raws)
    if errors:
        raise DataError("\n".join(errors))
    return categories, services


async def load(db: AsyncDatabase, folder: Path = DEFAULT_DIR) -> dict:
    categories, services = read(folder)
    if categories:
        await db.categories.bulk_write(
            [ReplaceOne({"_id": c["_id"]}, c, upsert=True) for c in categories]
        )
    if services:
        await db.services.bulk_write(
            [ReplaceOne({"_id": s["_id"]}, s, upsert=True) for s in services]
        )
    return {"categories": len(categories), "services": [s["_id"] for s in services]}


async def _main(folder: Path) -> None:
    from app.db import close, get_db

    try:
        print("Loaded:", await load(get_db(), folder))
    except DataError as e:
        print("Data is invalid, nothing was loaded:\n" + str(e))
        sys.exit(1)
    finally:
        await close()


if __name__ == "__main__":
    asyncio.run(_main(Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_DIR))
