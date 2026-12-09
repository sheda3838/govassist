"""Create collections, validators and indexes (GA-013).

MongoDB has no SQL-style migrations, so this script is our schema: it is idempotent and safe to
run any number of times. Bump SCHEMA_VERSION whenever you change it.

    python -m app.db_setup            # uses MONGODB_URI / MONGODB_DB from .env
"""

import asyncio
from datetime import UTC, datetime

from pymongo import ASCENDING, IndexModel
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import CollectionInvalid

SCHEMA_VERSION = 3  # 2: categories (GA-014); 3: chunk fields for document search (GA-024)
LANGS = ["en", "si", "ta"]

_str = {"bsonType": "string"}
_slug = {"bsonType": "string", "pattern": "^[a-z0-9]+(?:-[a-z0-9]+)*$"}
_date = {"bsonType": "date"}

# $jsonSchema validators enforce only the fields other code relies on, so the data model can
# grow (GA-011) without a migration. Full document shapes are in docs/data-model.md.
VALIDATORS: dict[str, dict] = {
    "services": {
        "bsonType": "object",
        "required": ["_id", "category", "source_url", "last_verified", "content"],
        "properties": {
            "_id": _slug,  # the service slug, e.g. "passport"
            "category": _slug,
            "source_url": _str,
            "last_verified": _str,
            "related": {"bsonType": "array", "items": _slug},
            "content": {
                "bsonType": "object",
                "required": ["en"],
                "properties": {
                    lang: {"bsonType": "object", "required": ["name", "summary", "agency"]}
                    for lang in LANGS
                },
            },
        },
    },
    "categories": {
        "bsonType": "object",
        "required": ["_id", "names"],
        "properties": {
            "_id": _slug,
            "names": {"bsonType": "object", "required": ["en"]},
        },
    },
    "chunks": {
        "bsonType": "object",
        "required": ["service_slug", "lang", "title", "text", "source_url", "hash", "embedding"],
        "properties": {
            "service_slug": _slug,
            "lang": {"enum": LANGS},
            "title": _str,
            "text": _str,
            "source_url": _str,
            "sources": {"bsonType": "array", "items": _str},
            "hash": _str,
            "embedding": {"bsonType": "array", "minItems": 768, "maxItems": 768},
        },
    },
    "sessions": {
        "bsonType": "object",
        "required": ["token_hash", "created_at", "expires_at"],
        "properties": {"token_hash": _str, "created_at": _date, "expires_at": _date},
    },
    "applications": {
        "bsonType": "object",
        "required": [
            "_id",
            "session_id",
            "service_slug",
            "answers",
            "completed_documents",
            "completed_steps",
            "status",
            "reminders",
            "created_at",
            "updated_at",
        ],
        "properties": {
            "_id": _str,  # UUID string, exposed as `id` in the API
            "session_id": {"bsonType": "objectId"},
            "service_slug": _slug,
            "answers": {"bsonType": "object"},
            "completed_documents": {"bsonType": "array", "items": _slug},
            "completed_steps": {"bsonType": "array", "items": _slug},
            "status": {"enum": ["not_started", "in_progress", "submitted", "completed"]},
            "notify_email": {"bsonType": ["string", "null"]},
            "reminders_enabled": {"bsonType": "bool"},
            "reminders": {
                "bsonType": "array",
                "items": {
                    "bsonType": "object",
                    "required": ["id", "kind", "title", "due_at", "status"],
                    "properties": {
                        "kind": {
                            "enum": ["appointment", "pending_document", "pending_step", "custom"]
                        },
                        "due_at": _date,
                        "status": {"enum": ["scheduled", "sent", "cancelled", "skipped", "failed"]},
                        "lang": {"enum": ["en", "si", "ta"]},
                        "timezone": _str,
                        "claimed_until": {"bsonType": ["date", "null"]},
                        "sent_at": _date,
                        "attempts": {"bsonType": "int"},
                        "skip_reason": {
                            "enum": ["no_email", "reminders_off", "step_completed", "step_locked"]
                        },
                    },
                },
            },
            "created_at": _date,
            "updated_at": _date,
        },
    },
}

INDEXES: dict[str, list[IndexModel]] = {
    "services": [IndexModel([("category", ASCENDING)], name="category")],
    "chunks": [
        IndexModel([("service_slug", ASCENDING), ("lang", ASCENDING)], name="service_lang"),
    ],
    "sessions": [
        IndexModel([("token_hash", ASCENDING)], name="token_hash", unique=True),
        # TTL: MongoDB deletes a session automatically once expires_at has passed.
        IndexModel([("expires_at", ASCENDING)], name="expires_ttl", expireAfterSeconds=0),
    ],
    "applications": [
        IndexModel([("session_id", ASCENDING), ("updated_at", ASCENDING)], name="by_session"),
        # Lets the n8n workflow find due reminders quickly (GA-046).
        IndexModel(
            [("reminders.status", ASCENDING), ("reminders.due_at", ASCENDING)],
            name="due_reminders",
        ),
    ],
}


async def setup(db: AsyncDatabase) -> dict:
    """Create or update every collection. Returns a summary for logging and tests."""
    existing = set(await db.list_collection_names())
    for name, schema in VALIDATORS.items():
        options = {"validator": {"$jsonSchema": schema}, "validationLevel": "moderate"}
        if name in existing:
            await db.command({"collMod": name, **options})
        else:
            try:
                await db.create_collection(name, **options)
            except CollectionInvalid:  # created concurrently by another process
                await db.command({"collMod": name, **options})
        if INDEXES.get(name):  # MongoDB rejects an empty index list
            await db[name].create_indexes(INDEXES[name])

    await db["meta"].update_one(
        {"_id": "schema"},
        {"$set": {"version": SCHEMA_VERSION, "applied_at": datetime.now(UTC)}},
        upsert=True,
    )
    return {"version": SCHEMA_VERSION, "collections": sorted(VALIDATORS)}


VECTOR_INDEX_DEFINITION = {
    "fields": [
        {"type": "vector", "path": "embedding", "numDimensions": 768, "similarity": "cosine"},
        {"type": "filter", "path": "service_slug"},
        {"type": "filter", "path": "lang"},
    ]
}


async def ensure_vector_index(db: AsyncDatabase) -> str:
    """Create the Atlas Vector Search index for document search (GA-024).

    Only for the real database: the free Atlas tier allows 3 search indexes, so tests don't create
    them (search falls back to exact similarity there). Local MongoDB has no vector search at all.
    """
    from pymongo.errors import OperationFailure
    from pymongo.operations import SearchIndexModel

    from app.rag.store import VECTOR_INDEX

    try:
        names = [i["name"] async for i in await db.chunks.list_search_indexes()]
        if VECTOR_INDEX in names:
            return "vector index exists"
        model = SearchIndexModel(
            definition=VECTOR_INDEX_DEFINITION, name=VECTOR_INDEX, type="vectorSearch"
        )
        await db.chunks.create_search_index(model)
        return "vector index created (takes a minute to build)"
    except OperationFailure as e:
        return f"vector search not available here ({e.code}); using exact search"


async def _main() -> None:
    from app.config import settings
    from app.db import close, get_db

    try:
        summary = await setup(get_db())
        print(f"Database '{settings.mongodb_db}' ready: {summary}")
        print(await ensure_vector_index(get_db()))
    finally:
        await close()


if __name__ == "__main__":
    asyncio.run(_main())
