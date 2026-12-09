"""Runs the ADK agent for one question and turns its events into our stream (GA-042).

The stream yields ("token", str) while the answer is written, then ("citations", list[Citation]),
then ("done", AssistantAnswer). Citations and the fallback contact come from tool results, not from
the model's text, so every source shown is a real record from our database. Tools also record them
in the request context, which is how citations from a specialist (GA-043) reach the answer.
"""

import asyncio
import logging
import os
import re
import uuid
from collections.abc import AsyncIterator, Callable
from contextvars import ContextVar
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
from app.schemas.assistant import (
    AssistantAnswer,
    AssistantQuestion,
    ChecklistOffer,
    Citation,
    Office,
)
from app.schemas.journeys import PlanRequest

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
    """Pick the service page citation and the office contact out of tool responses."""
    for part in (event.content.parts if event.content else None) or []:
        response = part.function_response.response if part.function_response else None
        if not isinstance(response, dict):
            continue
        if response.get("citation"):
            c = response["citation"]
            citations.setdefault(c["url"], Citation(**c))  # one entry per official page
        if response.get("contact"):
            contact[:] = [response["contact"]]


# Passage refs the model writes after a sentence: [S1] or [S1, S2].
REFS = re.compile(r"\s?\[(S\d+(?:\s*,\s*S\d+)*)\]")


# An id copied from the tool data, written like a ref: a tool name ("[get_service_details]",
# seen live in GA-032) or a document or step id ("[birth-cert]", "[nic, studio-ack]", seen in a
# Tamil answer on 9 Dec). Ids are lowercase with - or _; passage refs ([S1]) and form numbers in
# brackets ("[K-35A]") are not.
_ID = r"[a-z0-9]+(?:[-_][a-z0-9]+)*"
TOOL_TAG = re.compile(rf"\s?\[{_ID}(?:\s*,\s*{_ID})*\]")


# The language line we send to the model ([Language: en]); seen live copied into a reply once.
LANG_TAG = re.compile(r"^\s*\[Language:\s*[a-z]{2}\]\s*", re.IGNORECASE)


def apply_refs(text: str, sources: dict[str, dict], citations: dict[str, Citation]) -> str:
    """Add a citation for each passage the model cited, and remove the refs from the text.

    Passages the model saw but did not cite are not sources: search finds similar wording, the
    model decides whether it actually answers the question.
    """
    for match in REFS.finditer(text):
        for ref in re.split(r"\s*,\s*", match.group(1)):
            if ref in sources:
                citations.setdefault(sources[ref]["url"], Citation(**sources[ref]))
    return TOOL_TAG.sub("", REFS.sub("", text)).strip()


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


def set_context(values: dict[ContextVar, object]) -> Callable[[], None]:
    """Set the tools' ContextVars for one question; returns a function that puts the previous
    values back.

    Not ContextVar.reset(token): over SSE the first event is read in the request's task and the
    rest in Starlette's streaming task, and a token can only be reset in the context that made
    it (seen live on 5 Dec: every streamed answer ended with a ValueError). Setting values back
    works in any context.
    """
    previous = {var: var.get() for var in values}
    for var, value in values.items():
        var.set(value)

    def restore() -> None:
        for var, value in previous.items():
            var.set(value)

    return restore


def cut_off(error: ApiError) -> ApiError:
    """The error to show when the answer's text is already on screen: it may be incomplete,
    which matters more to the citizen than why (busy, rate-limited or a dropped connection)."""
    return ApiError(
        error.status,
        error.code,
        "The connection to the AI service dropped before the answer was finished. "
        "The text above may be incomplete: please ask again.",
    )


async def with_deadline(
    events: AsyncIterator, deadline: float, idle: float | None = None
) -> AsyncIterator:
    """Pass events through, raising TimeoutError once the loop clock passes `deadline`.

    `idle` limits each wait until the first ("token", ...) event: a model that goes that long
    without any sign of progress before it starts answering is treated as busy. Tool activity
    (("progress", None) events) is progress, so an agent working through its tools, or waiting
    for a specialist, isn't mistaken for a busy model.
    """
    loop = asyncio.get_running_loop()
    answering = idle is None
    try:
        while True:
            limit = deadline if answering else min(deadline, loop.time() + idle)
            remaining = limit - loop.time()
            if remaining <= 0:
                raise TimeoutError
            try:
                item = await asyncio.wait_for(anext(events), timeout=remaining)
            except StopAsyncIteration:
                return
            answering = answering or item[0] == "token"  # it started answering: full time
            yield item
    finally:
        await events.aclose()  # runs the inner generator's cleanup (session, context)


def can_try_next_model(exc: BaseException) -> bool:
    """Overloaded (500/503/504) or rate-limited (429): another model may still answer.

    Gemini's limits are per model (free tier: 15 requests a minute each), so a 429 on one model
    says nothing about the next. Other errors (e.g. a bad request) would fail on every model.
    """
    api = upstream_error(exc)
    return api is not None and api.code in (429, 500, 503, 504)


class GeminiAssistant:
    """The real assistant: Google ADK orchestrator on Gemini.

    If a model is overloaded, rate-limited or slow to start before any text was sent, the
    question moves to the next backup model (settings.gemini_fallback_models), so a busy model
    doesn't become an error for the citizen. Limits and overload are per model, so a second API
    key would not help. In multi mode the specialist runs on the same model as the orchestrator
    (see build_agent), and its errors reach us the same way, so it moves with the question.
    """

    def __init__(self) -> None:
        # ADK reads the key from the environment; our setting is the single source of truth.
        os.environ.setdefault("GOOGLE_API_KEY", settings.gemini_api_key.get_secret_value())
        os.environ.setdefault("GOOGLE_GENAI_USE_ENTERPRISE", "FALSE")  # Gemini API, not Vertex AI
        self.sessions = InMemorySessionService()
        backups = [m.strip() for m in settings.gemini_fallback_models.split(",")]
        self.models = list(dict.fromkeys(m for m in (settings.gemini_model, *backups) if m))
        self.runners = [
            Runner(app_name=APP_NAME, agent=build_agent(m), session_service=self.sessions)
            for m in self.models
        ]

    async def ask(self, question: AssistantQuestion, db) -> AsyncIterator[StreamEvent]:
        if not settings.gemini_api_key.get_secret_value():
            raise ApiError(503, "upstream_unavailable", "The assistant is not configured.")
        loop = asyncio.get_running_loop()
        deadline = loop.time() + settings.assistant_timeout_seconds
        last = len(self.runners) - 1
        for attempt, runner in enumerate(self.runners):
            idle = None if attempt == last else settings.assistant_attempt_seconds
            sent_text = False
            try:
                async for kind, value in with_deadline(
                    self._run(runner, question, db), deadline, idle
                ):
                    if kind == "progress":  # internal: keeps a working model from timing out
                        continue
                    sent_text = sent_text or kind == "token"
                    yield (kind, value)
                return
            except ApiError:
                raise
            except TimeoutError as e:
                if sent_text:
                    log.warning("answer cut off by a timeout (%s)", self.models[attempt])
                    raise cut_off(ApiError(503, "upstream_unavailable", "")) from e
                # A citizen should never wait minutes: Gemini's client retries quietly when busy.
                if attempt == last or loop.time() >= deadline:
                    log.warning("assistant timed out (%s)", self.models[attempt])
                    raise ApiError(
                        503,
                        "upstream_unavailable",
                        "The assistant is busy right now. Please try again.",
                    ) from e
                log.warning("%s slow to start, trying the next model", self.models[attempt])
            except Exception as e:
                if sent_text:
                    # Seen live (5 Dec): the whole answer had arrived when Gemini's stream failed.
                    # Another model can't take over mid-answer, so say plainly what happened.
                    log.warning("answer cut off (%s): %r", self.models[attempt], e, exc_info=e)
                    raise cut_off(to_api_error(e)) from e
                if attempt == last or not can_try_next_model(e):
                    log.warning("assistant failed (%s): %r", self.models[attempt], e, exc_info=e)
                    raise to_api_error(e) from e
                log.warning("%s busy or rate-limited, trying the next model", self.models[attempt])

    async def _run(self, runner: Runner, question: AssistantQuestion, db):
        sources: dict[str, dict] = {}
        # Filled by the tools themselves, also inside a specialist (see tools.current_citations).
        recorded: dict[str, dict] = {}
        recorded_contact: list = []
        flags: dict = {}
        plan: dict = {}
        offer: dict = {}
        restore = set_context(
            {
                tools.current_db: db,
                tools.current_lang: question.lang,
                tools.current_sources: sources,
                tools.current_citations: recorded,
                tools.current_contact: recorded_contact,
                tools.current_flags: flags,
                tools.current_plan: plan,
                tools.current_offer: offer,
            }
        )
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
                if event.get_function_calls() or event.get_function_responses():
                    yield ("progress", None)
                text = _text(event)
                if not text:
                    continue
                if event.partial:
                    streamed.append(text)
                    yield ("token", text)
                elif event.is_final_response():
                    final = text
        finally:
            restore()
            await self.sessions.delete_session(
                app_name=APP_NAME, user_id="citizen", session_id=session.id
            )

        for c in recorded.values():
            citations.setdefault(c["url"], Citation(**c))
        contact = recorded_contact or contact  # the latest office noted by any tool
        answer_text = LANG_TAG.sub("", apply_refs(final or "".join(streamed), sources, citations))
        cited = list(citations.values())
        yield ("citations", cited)
        not_sure = flags.get("not_sure", False)
        answer = make_answer(answer_text, question.lang, cited, contact, not_sure)
        if plan:  # the planner's journey, not the model's words (see tools.plan_journey)
            answer.journey = PlanRequest(**plan)
        if offer:  # the service's own questions, shown as buttons (see tools.offer_checklist)
            answer.personalise = ChecklistOffer(**offer)
        yield ("done", answer)


def make_answer(
    text: str, lang: str, cited: list[Citation], contact: list, not_sure: bool = False
) -> AssistantAnswer:
    """A confident answer must cite an official source; otherwise it is a fallback (GA-026).

    An agent that said it is not sure (report_not_sure) gives a fallback too, even though it read
    a service page: the citizen should see the office to contact, not a confident answer.
    """
    fallback = not cited or not_sure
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
