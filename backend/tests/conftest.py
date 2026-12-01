"""Shared test fixtures.

Temporary MongoDB databases (CI: throwaway container; locally: your Atlas cluster) are dropped
after use. Tests that need MongoDB are skipped when none is reachable.

- `db`: empty temporary database per test (for tests that write).
- `seeded_db` / `api`: one seeded database per test module (read-only API tests), which keeps
  the suite fast against a remote Atlas cluster.
"""

import uuid
from pathlib import Path

import httpx
import pytest
from pymongo import AsyncMongoClient
from pymongo.errors import PyMongoError

from app.config import settings
from app.db import database
from app.db_setup import setup
from app.load_services import load
from app.main import app

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="session")
async def mongo():
    client = AsyncMongoClient(
        settings.mongodb_uri.get_secret_value(), serverSelectionTimeoutMS=5000, tz_aware=True
    )
    try:
        await client.admin.command("ping")
    except PyMongoError:
        await client.close()
        pytest.skip("MongoDB not reachable (set MONGODB_URI)")
    yield client
    await client.close()


async def _temp_db(mongo):
    name = f"govassist_test_{uuid.uuid4().hex[:8]}"
    yield mongo[name]
    await mongo.drop_database(name)


@pytest.fixture
async def db(mongo):
    async for database_ in _temp_db(mongo):
        yield database_


@pytest.fixture(scope="module")
async def seeded_db(mongo):
    """Temporary database with the schema and the sample fixtures loaded. Do not write to it."""
    async for database_ in _temp_db(mongo):
        await setup(database_)
        await load(database_, FIXTURES)
        yield database_


@pytest.fixture(scope="module")
async def api(seeded_db):
    """HTTP client for the app, wired to the seeded temporary database."""
    app.dependency_overrides[database] = lambda: seeded_db
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()
