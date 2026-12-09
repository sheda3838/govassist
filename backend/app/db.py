"""MongoDB connection (GA-013).

One AsyncMongoClient per process, opened in the FastAPI lifespan and shared by all requests.
"""

from pymongo import AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase

from app.config import settings

_client: AsyncMongoClient | None = None


def connect(uri: str | None = None) -> AsyncMongoClient:
    """Create the client. Connecting is lazy, so this never blocks or fails at startup."""
    global _client
    if _client is None:
        _client = AsyncMongoClient(
            uri or settings.mongodb_uri.get_secret_value(),
            serverSelectionTimeoutMS=5000,
            tz_aware=True,
            appname="govassist-api",
        )
    return _client


async def close() -> None:
    global _client
    if _client is not None:
        await _client.close()
        _client = None


def get_db(name: str | None = None) -> AsyncDatabase:
    """Helper returning the app database (or another database by name)."""
    return connect()[name or settings.mongodb_db]


def database() -> AsyncDatabase:
    """FastAPI dependency. Tests override it to use a temporary database."""
    return get_db()
