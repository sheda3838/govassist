"""Database schema tests (GA-013).

Runs against MONGODB_URI. In CI that is a throwaway MongoDB service container; locally it uses
your Atlas cluster but only touches a temporary `govassist_test_*` database, dropped afterwards.
Skipped if no MongoDB is reachable.
"""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from bson import ObjectId
from pymongo import AsyncMongoClient
from pymongo.errors import DuplicateKeyError, PyMongoError, WriteError

from app.config import settings
from app.db_setup import SCHEMA_VERSION, setup


@pytest.fixture
async def db():
    client = AsyncMongoClient(
        settings.mongodb_uri.get_secret_value(), serverSelectionTimeoutMS=5000, tz_aware=True
    )
    try:
        await client.admin.command("ping")
    except PyMongoError:
        await client.close()
        pytest.skip("MongoDB not reachable (set MONGODB_URI)")
    name = f"govassist_test_{uuid.uuid4().hex[:8]}"
    yield client[name]
    await client.drop_database(name)
    await client.close()


def _application(**overrides) -> dict:
    now = datetime.now(UTC)
    doc = {
        "_id": str(uuid.uuid4()),
        "session_id": ObjectId(),
        "service_slug": "passport",
        "answers": {"is_renewal": True},
        "completed_documents": ["nic"],
        "completed_steps": ["photo"],
        "status": "in_progress",
        "notify_email": None,
        "reminders": [],
        "created_at": now,
        "updated_at": now,
    }
    return doc | overrides


async def test_setup_is_idempotent(db):
    first = await setup(db)
    second = await setup(db)  # running twice must not fail
    assert first == second
    names = set(await db.list_collection_names())
    assert {"services", "chunks", "sessions", "applications"} <= names
    assert (await db.meta.find_one({"_id": "schema"}))["version"] == SCHEMA_VERSION


async def test_valid_documents_are_accepted(db):
    await setup(db)
    await db.services.insert_one(
        {
            "_id": "passport",
            "category": "identity",
            "source_url": "https://www.immigration.gov.lk/",
            "last_verified": "2026-12-01",
            "content": {"en": {"name": "Apply for a passport", "summary": "...", "agency": "DIE"}},
        }
    )
    await db.applications.insert_one(_application())
    assert await db.applications.count_documents({}) == 1


@pytest.mark.parametrize(
    "bad",
    [
        {"completed_steps": [1, 2]},  # positions instead of step ids (GA-009 review fix)
        {"status": "approved"},  # not an allowed status
        {"service_slug": "Passport Service"},  # not a slug
    ],
)
async def test_invalid_applications_are_rejected(db, bad):
    await setup(db)
    with pytest.raises(WriteError):
        await db.applications.insert_one(_application(**bad))


async def test_service_needs_english_content(db):
    await setup(db)
    with pytest.raises(WriteError):
        await db.services.insert_one(
            {
                "_id": "nic",
                "category": "identity",
                "source_url": "https://drp.gov.lk/",
                "last_verified": "2026-12-01",
                "content": {"si": {"name": "x", "summary": "x", "agency": "x"}},
            }
        )


async def test_session_tokens_are_unique_and_expire(db):
    await setup(db)
    now = datetime.now(UTC)
    session = {"token_hash": "abc", "created_at": now, "expires_at": now + timedelta(days=30)}
    await db.sessions.insert_one(dict(session))
    with pytest.raises(DuplicateKeyError):
        await db.sessions.insert_one(dict(session))
    ttl = (await db.sessions.index_information())["expires_ttl"]
    assert ttl["expireAfterSeconds"] == 0
