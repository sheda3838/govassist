"""Runs the ADK agent for one question and turns its events into our stream (GA-042).

The stream yields ("token", str) while the answer is written, then ("citations", list[Citation]),
then ("done", AssistantAnswer). Citations and the fallback contact come from tool results, not from
the model's text, so every source shown is a real record from our database.
"""

import logging
import os
import uuid
from collections.abc import AsyncIterator
from typing import Any, Protocol

from google.adk.agents.run_config import RunConfig, StreamingMode
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import errors as genai_errors
from google.genai import types

from app.agents import tools
from app.agents.orchestrator import build_agent
from app.api.errors import ApiError
from app.config import settings
from app.schemas.assistant import AssistantAnswer, AssistantQuestion, Citation, Office

APP_NAME = "govassist"
log = logging.getLogger(__name__)
StreamEvent = tuple[str, Any]


class Assistant(Protocol):
    def ask(self, question: AssistantQuestion, db) -> AsyncIterator[StreamEvent]: ...


def build_prompt(q: AssistantQuestion) -> str:
    lines = [f"[Language: {q.lang}]"]
    if q.service_slug:
        lines.append(f"[The citizen is looking at the '{q.service_slug}' service]")
    if q.history:
        lines.append("Conversation so far:")
        lines += [f"{t.role.capitalize()}: {t.content}" for t in q.history]
    lines.append(f"Citizen: {q.question}")
    return "\n".join(lines)


def collect_tool_output(event, citations: dict[str, Citation], contact: list) -> None:
    """Pick citations and the office contact out of tool responses."""
    for part in (event.content.parts if event.content else None) or []:
        response = part.function_response.response if part.function_response else None
        if not isinstance(response, dict):
            continue
        if c := response.get("citation"):
            citations.setdefault(c["url"] + c.get("service_slug", ""), Citation(**c))
        if response.get("contact"):
            contact[:] = [response["contact"]]


def _text(event) -> str:
    parts = (event.content.parts if event.content else None) or []
    return "".join(p.text for p in parts if p.text and not p.thought)


def upstream_error(exc: BaseException) -> genai_errors.APIError | None:
    """Find the Gemini API error inside ADK's wrapper exceptions (e.g. DynamicNodeFailError)."""
    seen: set[int] = set()
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        if isinstance(exc, genai_errors.APIError):
            return exc
        exc = getattr(exc, "error", None) or exc.__cause__ or exc.__context__
    return None


def to_api_error(exc: BaseException) -> ApiError:
    api = upstream_error(exc)
    if api is not None and api.code == 429:
        return ApiError(429, "rate_limited", "Too many questions. Please try again soon.")
    return ApiError(503, "upstream_unavailable", "The assistant is unavailable right now.")


def is_overloaded(exc: BaseException) -> bool:
    api = upstream_error(exc)
    return api is not None and api.code in (500, 503, 504)


class GeminiAssistant:
    """The real assistant: Google ADK orchestrator on Gemini.

    If the main model is overloaded before any text was sent, the question is retried once on
    the fallback model, so a busy model doesn't become an error for the citizen.
    """

    def __init__(self) -> None:
        # ADK reads the key from the environment; our setting is the single source of truth.
        os.environ.setdefault("GOOGLE_API_KEY", settings.gemini_api_key.get_secret_value())
        os.environ.setdefault("GOOGLE_GENAI_USE_VERTEXAI", "FALSE")
        self.sessions = InMemorySessionService()
        models = dict.fromkeys(
            m for m in (settings.gemini_model, settings.gemini_fallback_model) if m
        )
        self.runners = [
            Runner(app_name=APP_NAME, agent=build_agent(m), session_service=self.sessions)
            for m in models
        ]

    async def ask(self, question: AssistantQuestion, db) -> AsyncIterator[StreamEvent]:
        if not settings.gemini_api_key.get_secret_value():
            raise ApiError(503, "upstream_unavailable", "The assistant is not configured.")
        for attempt, runner in enumerate(self.runners):
            sent_text = False
            try:
                async for kind, value in self._run(runner, question, db):
                    sent_text = sent_text or kind == "token"
                    yield (kind, value)
                return
            except ApiError:
                raise
            except Exception as e:
                last_runner = attempt == len(self.runners) - 1
                if sent_text or last_runner or not is_overloaded(e):
                    log.warning("assistant failed: %s", type(e).__name__)
                    raise to_api_error(e) from e
                log.warning("model overloaded, retrying on fallback model")

    async def _run(self, runner: Runner, question: AssistantQuestion, db):
        db_token, lang_token = tools.current_db.set(db), tools.current_lang.set(question.lang)
        session = await self.sessions.create_session(
            app_name=APP_NAME, user_id="citizen", session_id=uuid.uuid4().hex
        )
        citations: dict[str, Citation] = {}
        contact: list = []
        streamed, final = [], ""
        try:
            message = types.Content(role="user", parts=[types.Part(text=build_prompt(question))])
            async for event in runner.run_async(
                user_id="citizen",
                session_id=session.id,
                new_message=message,
                run_config=RunConfig(streaming_mode=StreamingMode.SSE, max_llm_calls=12),
            ):
                collect_tool_output(event, citations, contact)
                text = _text(event)
                if not text:
                    continue
                if event.partial:
                    streamed.append(text)
                    yield ("token", text)
                elif event.is_final_response():
                    final = text
        finally:
            tools.current_db.reset(db_token)
            tools.current_lang.reset(lang_token)
            await self.sessions.delete_session(
                app_name=APP_NAME, user_id="citizen", session_id=session.id
            )

        answer_text = (final or "".join(streamed)).strip()
        cited = list(citations.values())
        yield ("citations", cited)
        yield ("done", make_answer(answer_text, question.lang, cited, contact))


def make_answer(text: str, lang: str, cited: list[Citation], contact: list) -> AssistantAnswer:
    """A confident answer must cite an official source; otherwise it is a fallback (GA-026)."""
    fallback = not cited
    if not text:
        text = "Sorry, I couldn't answer that. Please contact the relevant government office."
        fallback = True
    office = (
        Office(**{k: v for k, v in contact[0].items() if k in Office.model_fields})
        if (contact and fallback)
        else None
    )
    return AssistantAnswer(
        answer=text, lang=lang, fallback=fallback, citations=cited, contact=office
    )


_assistant: Assistant | None = None


def get_assistant() -> Assistant:
    """FastAPI dependency, built lazily so the app starts without a Gemini key.

    Tests override it with a fake assistant.
    """
    global _assistant
    if _assistant is None:
        _assistant = GeminiAssistant()
    return _assistant
