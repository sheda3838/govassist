"""Anonymous sessions (GA-016) and the automation key for n8n (GA-047).

- A session token is shown to the browser once; only its SHA-256 hash is stored, so a database
  leak does not leak usable tokens.
- Sessions slide: each use extends them to 30 days from now. MongoDB's TTL index deletes them
  after expiry.
"""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pymongo import ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase

from app.api.errors import ApiError
from app.config import settings
from app.db import database
from app.schemas.applications import Session

SESSION_DAYS = 30
TOKEN_PREFIX = "gas_"

_bearer = HTTPBearer(auto_error=False, description="Token from POST /api/sessions")


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _unauthorized(message: str = "Session token is missing or expired.") -> ApiError:
    return ApiError(401, "unauthorized", message)


async def create_session(db: AsyncDatabase) -> Session:
    token = TOKEN_PREFIX + secrets.token_urlsafe(32)
    now = datetime.now(UTC)
    expires = now + timedelta(days=SESSION_DAYS)
    await db.sessions.insert_one(
        {"token_hash": _hash(token), "created_at": now, "expires_at": expires}
    )
    return Session(token=token, expires_at=expires)


async def current_session(
    db: Annotated[AsyncDatabase, Depends(database)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> dict:
    """Dependency: the caller's session document, or 401."""
    if credentials is None or not credentials.credentials.startswith(TOKEN_PREFIX):
        raise _unauthorized()
    now = datetime.now(UTC)
    session = await db.sessions.find_one_and_update(
        # TTL cleanup can lag by up to a minute, so check expiry ourselves too.
        {"token_hash": _hash(credentials.credentials), "expires_at": {"$gt": now}},
        {"$set": {"expires_at": now + timedelta(days=SESSION_DAYS)}},
        return_document=ReturnDocument.AFTER,
    )
    if session is None:
        raise _unauthorized()
    return session


def require_automation_key(
    x_automation_key: Annotated[str | None, Header()] = None,
) -> None:
    """Dependency for /api/automation/*: only the n8n workflow knows AUTOMATION_KEY."""
    expected = settings.automation_key.get_secret_value()
    # An empty key disables automation entirely rather than letting anyone in.
    if (
        not expected
        or not x_automation_key
        or not secrets.compare_digest(x_automation_key, expected)
    ):
        raise _unauthorized("Automation key is missing or wrong.")
