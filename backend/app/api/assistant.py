"""POST /api/assistant/ask (GA-042, GA-027): JSON or Server-Sent Events.

SSE events, in order: `token` (repeated) -> `citations` -> `done`; or `error` if something fails
after streaming started (the partial text stays on screen and the frontend offers Retry).
"""

import json
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, Header
from fastapi.responses import StreamingResponse
from pymongo.asynchronous.database import AsyncDatabase

from app.agents.assistant import Assistant, StreamEvent, get_assistant
from app.api.errors import ApiError
from app.db import database
from app.language import answer_language
from app.schemas.assistant import AssistantAnswer, AssistantQuestion

router = APIRouter(tags=["assistant"])


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _payload(kind: str, value) -> dict:
    if kind == "token":
        return {"text": value}
    if kind == "citations":
        return {"citations": [c.model_dump(exclude_none=True) for c in value]}
    return value.model_dump(exclude_none=True)  # done


@router.post("/assistant/ask", response_model=AssistantAnswer, response_model_exclude_none=True)
async def ask(
    body: AssistantQuestion,
    db: Annotated[AsyncDatabase, Depends(database)],
    assistant: Annotated[Assistant, Depends(get_assistant)],
    accept: Annotated[str, Header()] = "application/json",
):
    # A question in Sinhala or Tamil script is answered in that language, whatever the site says.
    body = body.model_copy(update={"lang": answer_language(body.question, body.lang)})
    events = assistant.ask(body, db)

    if "text/event-stream" not in accept:
        async for kind, value in events:
            if kind == "done":
                return value
        raise ApiError(503, "upstream_unavailable", "The assistant gave no answer.")

    # Wait for the first event before answering, so setup errors (no key, rate limit) still get
    # a proper HTTP status instead of a broken stream.
    first = await anext(events)

    async def stream() -> AsyncIterator[str]:
        current: StreamEvent | None = first
        try:
            while current is not None:
                yield _sse(current[0], _payload(*current))
                current = await anext(events, None)
        except ApiError as e:
            yield _sse("error", {"error": {"code": e.code, "message": e.message}})
        except Exception:
            yield _sse(
                "error",
                {"error": {"code": "internal_error", "message": "Something went wrong."}},
            )

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
