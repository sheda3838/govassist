"""Tools the ADK agents call (GA-042). Shared by the orchestrator and every specialist.

Each tool reads our MongoDB data, so answers come from verified official information, never from
the model's memory. Tools return a `citation` (and, where known, a `contact`) that the API turns
into the answer's sources, so the model can't invent a link.

The database comes from a context variable set per request (tests point it at a temp database).
"""

import functools
from contextvars import ContextVar

from pydantic import ValidationError
from pymongo.asynchronous.database import AsyncDatabase

from app import catalogue, checklist, journeys
from app.checklist import AnswerError
from app.db import get_db
from app.rag import store as rag_store
from app.rag.embeddings import Embedder, get_embedder
from app.schemas.journeys import PlanRequest

current_db: ContextVar[AsyncDatabase | None] = ContextVar("current_db", default=None)
current_lang: ContextVar[str] = ContextVar("current_lang", default="en")
current_embedder: ContextVar[Embedder | None] = ContextVar("current_embedder", default=None)
# Passages shown to the model in this request, by ref ("S1" -> citation). The assistant keeps only
# the ones the model actually cites in its answer, so a near-miss passage never becomes a source.
current_sources: ContextVar[dict[str, dict] | None] = ContextVar("current_sources", default=None)
# Service page citations (url -> citation) and the office contact from tool calls in this request.
# Recorded here as well as returned, because ADK does not pass a specialist's tool events (inside
# an AgentTool) on to the orchestrator's event stream: only its final text comes back.
current_citations: ContextVar[dict[str, dict] | None] = ContextVar(
    "current_citations", default=None
)
current_contact: ContextVar[list | None] = ContextVar("current_contact", default=None)
# Set by report_not_sure: the answer is a fallback even if a service page was read.
current_flags: ContextVar[dict | None] = ContextVar("current_flags", default=None)
# Set by plan_journey: the journey the answer suggests, so the chat can offer to save it.
current_plan: ContextVar[dict | None] = ContextVar("current_plan", default=None)
# Set by offer_checklist: the service whose questions the chat shows as buttons, and known answers.
current_offer: ContextVar[dict | None] = ContextVar("current_offer", default=None)

SEARCH_K = 5
# Passages scoring below this are treated as "not found" (scale 0-1). Tuned on 2 Dec with real
# Gemini embeddings: relevant questions scored 0.838-0.884, unrelated ones at most 0.813.
MIN_SCORE = 0.825


def _db() -> AsyncDatabase:
    db = current_db.get()
    return db if db is not None else get_db()  # pymongo databases can't be used with `or`


def _embedder() -> Embedder:
    return current_embedder.get() or get_embedder()


def _citation(doc: dict, name: str) -> dict:
    return {"title": name, "url": doc["source_url"], "service_slug": doc["_id"]}


def _contact(content: dict, agency: str) -> dict | None:
    offices = content.get("offices") or []
    return {**offices[0], "agency": agency} if offices else None


def _record(citation: dict, contact: dict | None = None) -> None:
    """Note a citation (and contact) for this request; see current_citations."""
    citations = current_citations.get()
    if citations is not None:
        citations.setdefault(citation["url"], citation)
    found = current_contact.get()
    if contact and found is not None:
        found[:] = [contact]


async def search_services(query: str) -> dict:
    """Find which government services match what the citizen wants to do.

    Args:
        query: The citizen's words, e.g. "renew my passport" or "lost my ID card".

    Returns:
        Matching services with their slug, name, summary and agency. Use the slug with the
        other tools. An empty list means GovAssist does not cover that service.
    """
    items, _ = await catalogue.list_services(_db(), query, None, current_lang.get(), 5, 0)
    return {"services": [s.model_dump(mode="json") for s in items]}


async def get_service_details(service_slug: str) -> dict:
    """Get the official details of one service: fees, documents, steps, offices, forms,
    processing time, and the questions that personalise its checklist.

    Args:
        service_slug: The service slug from search_services, e.g. "passport".

    Returns:
        The service details, or an error if the slug is unknown.
    """
    doc = await _db().services.find_one({"_id": service_slug})
    if doc is None:
        return {"error": f"Unknown service '{service_slug}'. Use search_services first."}
    service = catalogue.to_service(doc, current_lang.get())
    content, _ = catalogue.localise(doc, current_lang.get())
    citation, contact = _citation(doc, service.name), _contact(content, service.agency)
    _record(citation, contact)
    return {
        "service": service.model_dump(mode="json", exclude_none=True),
        "citation": citation,
        "contact": contact,
    }


async def build_personal_checklist(service_slug: str, answers: dict) -> dict:
    """Build the citizen's personalised list of documents and steps for a service.

    Ask the service's questions first (from get_service_details) and pass the answers here.
    Unanswered questions are fine: documents that depend on them come back as optional.

    Args:
        service_slug: The service slug, e.g. "passport".
        answers: Question id -> answer. Yes/no questions take true/false; choice questions take
            one of the option values, e.g. {"is_renewal": true, "age_group": "adult"}.

    Returns:
        Documents (required or optional), steps in order, and notes; or an error describing
        which answers are invalid.
    """
    doc = await _db().services.find_one({"_id": service_slug})
    if doc is None:
        return {"error": f"Unknown service '{service_slug}'. Use search_services first."}
    try:
        result = checklist.build(doc, answers, current_lang.get())
    except checklist.AnswerError as e:
        return {"error": "Invalid answers.", "details": e.details}
    name = catalogue.localise(doc, current_lang.get())[0]["name"]
    citation = _citation(doc, name)
    _record(citation)
    return {
        "checklist": result.model_dump(mode="json", exclude_none=True),
        "citation": citation,
    }


async def search_official_documents(query: str, service_slug: str) -> dict:
    """Search the full text of one service's official guides for a specific question that the
    service details don't answer (e.g. lost documents, special cases).

    Args:
        query: What to look for, in the citizen's words.
        service_slug: The service slug from search_services, e.g. "passport". Required: find the
            service first.

    Returns:
        Passages, each with a ref such as "S1". Similar wording does not mean a passage answers
        the question: use only passages that really do, and put their ref in square brackets after
        the sentence that uses them, e.g. [S1]. If none answer it, say you are not sure.
    """
    vector = await _embedder().embed_query(query)
    hits = await rag_store.search(_db(), vector, k=SEARCH_K, service_slug=service_slug)
    relevant = [h for h in hits if h["score"] >= MIN_SCORE]
    if not relevant:
        return {"passages": [], "note": "No official passage matches this question."}
    sources = current_sources.get()
    passages = []
    for h in relevant:
        ref = f"S{len(sources) + 1}" if sources is not None else f"S{len(passages) + 1}"
        if sources is not None:
            sources[ref] = {
                "title": h["title"],
                "url": h["source_url"],
                "service_slug": h["service_slug"],
                "snippet": h["text"][:200],
            }
        passages.append({"ref": ref, "title": h["title"], "text": h["text"]})
    return {"passages": passages}


async def record_service_contact(service_slug: str) -> None:
    """Note the service's office as this request's contact (shown if the answer is a fallback)."""
    doc = await _db().services.find_one({"_id": service_slug})
    if doc is not None:
        content, _ = catalogue.localise(doc, current_lang.get())
        found = current_contact.get()
        contact = _contact(content, content["agency"])
        if contact and found is not None:
            found[:] = [contact]


async def report_not_sure(service_slug: str = "") -> dict:
    """Call this when the official information doesn't answer the citizen's question about one of
    our services, before you reply that you are not sure. The citizen is then shown the office
    to contact. Not for questions outside our services: decline those without calling this.

    Args:
        service_slug: The service the question is about, e.g. "passport", if known.

    Returns:
        A confirmation. Then tell the citizen you are not sure and to contact the office.
    """
    flags = current_flags.get()
    if flags is not None:
        flags["not_sure"] = True
    if service_slug:
        await record_service_contact(service_slug)
    return {"ok": True}


async def offer_checklist(service_slug: str, known_answers: dict) -> dict:
    """Show the service's personalising questions to the citizen as buttons under your reply, so
    they answer with a click and get their personal checklist. Call it whenever some of the
    service's questions are still unanswered, instead of writing those questions yourself.

    Args:
        service_slug: The service, e.g. "passport".
        known_answers: Answers the citizen already gave in the conversation, question id ->
            value, e.g. {"is_renewal": true} if they said they are renewing. {} if none.

    Returns:
        The questions shown to the citizen. Don't repeat them in your reply: say in one short
        sentence that they can answer the questions below for their personal checklist.
    """
    doc = await _db().services.find_one({"_id": service_slug})
    if doc is None:
        return {"error": f"Unknown service '{service_slug}'. Use search_services first."}
    answers = {}
    for qid, value in (known_answers or {}).items():  # keep the valid ones, drop guesses
        try:
            checklist.validate_answers(doc, {qid: value})
            answers[qid] = value
        except AnswerError:
            pass
    still_open = checklist.open_questions(doc, answers)
    if not still_open:
        return {"shown_to_citizen": [], "note": "All answered: build the checklist instead."}
    offer = current_offer.get()
    if offer is not None:
        offer.clear()
        offer.update(service_slug=service_slug, answers=answers)
    content, _ = catalogue.localise(doc, current_lang.get())
    _record(_citation(doc, content["name"]))
    return {"shown_to_citizen": [q["text"] for q in content["questions"] if q["id"] in still_open]}


async def plan_journey(goal_service: str, answers: dict, already_have: list[str]) -> dict:
    """Plan which services the citizen needs, in which order, to reach a goal service. Use it
    when they may not have a document that another service provides (an NIC, a birth
    certificate, a passport), or ask what to do first. The order comes from the official data,
    not from you.

    Args:
        goal_service: The slug of the service they want, e.g. "passport".
        answers: Answers you know, per service slug, e.g.
            {"passport": {"is_renewal": false, "age_group": "adult"}}. Use {} if none.
        already_have: Slugs of services whose document they already have, e.g. ["nic"] if
            they have an NIC, ["birth-certificate"] if they have their birth certificate.

    Returns:
        steps: services in order (prerequisites first, the goal last), each with what it waits
        for and which document it provides; questions: unanswered questions that decide whether
        another service is needed; prerequisites: services the journey may need (ask the citizen
        which they already have if you don't know). Or an error.
    """
    services = {doc["_id"]: doc async for doc in _db().services.find({})}
    try:
        request = PlanRequest(goal=goal_service, answers=answers, have=already_have)
        result = journeys.plan(services, request, current_lang.get())
    except journeys.UnknownService:
        return {"error": f"Unknown service '{goal_service}'. Use search_services first."}
    except (AnswerError, ValidationError) as e:
        details = e.details if isinstance(e, AnswerError) else str(e)
        return {"error": "Invalid request.", "details": details}
    # The order comes from each service's official prerequisites: those pages are the sources.
    for step in result.steps:
        _record(_citation(services[step.service_slug], step.name))
    found = current_plan.get()
    if found is not None and len(result.steps) > 1:  # a single step is not a journey
        found.clear()
        found.update(request.model_dump())
    return result.model_dump(mode="json")


ALL_TOOLS = [
    search_services,
    get_service_details,
    build_personal_checklist,
    search_official_documents,
    offer_checklist,
    plan_journey,
    report_not_sure,
]


# ---------- specialists (GA-043) ----------


def scoped_tools(slug: str, label: str) -> list:
    """Service tools locked to one service, for that service's specialist.

    The slug is fixed in code, so a specialist can't read another service's data or passages.
    They call the same functions as ALL_TOOLS, so data, rules and citations work the same way.
    The service details don't need a tool: the specialist gets them in its instruction.
    """
    key = slug.replace("-", "_")

    async def checklist_(answers: dict) -> dict:
        return await build_personal_checklist(slug, answers)

    async def search(query: str) -> dict:
        return await search_official_documents(query, slug)

    async def not_sure() -> dict:
        return await report_not_sure(slug)

    async def offer(known_answers: dict) -> dict:
        return await offer_checklist(slug, known_answers)

    offer.__name__ = f"offer_{key}_questions"
    offer.__doc__ = f"""Show the {label} questions to the citizen as buttons under the reply, so
    they answer with a click and get their personal checklist. Call it whenever some of the
    questions are still unanswered, instead of writing those questions yourself.

    Args:
        known_answers: Answers the citizen already gave, question id -> value, e.g.
            {{"is_renewal": true}} if they said they are renewing. {{}} if none.

    Returns:
        The questions shown. Don't repeat them: say in one short sentence that the citizen can
        answer the questions below for their personal checklist.
    """

    not_sure.__name__ = "report_not_sure"
    not_sure.__doc__ = """Call this when the official information doesn't answer the citizen's
    question, before you reply that you are not sure. The citizen is then shown the office to
    contact.

    Returns:
        A confirmation. Then say you are not sure and to contact the office.
    """
    checklist_.__name__ = f"build_{key}_checklist"
    checklist_.__doc__ = f"""Build the citizen's personalised {label} list of documents and steps.

    Ask the service's questions first (they are in the official details) and pass the answers.
    Unanswered questions are fine: documents that depend on them come back as optional.

    Args:
        answers: Question id -> answer. Yes/no questions take true/false; choice questions take
            one of the option values.

    Returns:
        Documents (required or optional), steps in order, and notes; or an error describing
        which answers are invalid.
    """
    search.__name__ = f"search_{key}_documents"
    search.__doc__ = f"""Search the full text of the official {label} guides for a specific question
    that the details don't answer (e.g. lost documents, special cases).

    Args:
        query: What to look for, in the citizen's words.

    Returns:
        Passages, each with a ref such as "S1". Similar wording does not mean a passage answers
        the question: use only passages that really do, and put their ref in square brackets
        after the sentence that uses them, e.g. [S1]. If none answer it, say you are not sure.
    """
    return [checklist_, search, offer, not_sure]


def delegating(tool, specialists: dict[str, str]):
    """`tool` (one of the service tools), but services with a specialist are sent to it.

    `specialists` maps a service slug to its specialist's name. This keeps the orchestrator from
    answering a passport question itself with the general tools.
    """

    @functools.wraps(tool)
    async def wrapper(*args, **kwargs):
        slug = kwargs.get("service_slug", args[0] if args else None)
        if slug in specialists:
            return {
                "error": f"The '{slug}' service is handled by {specialists[slug]}. "
                f"Call {specialists[slug]} with the citizen's request instead."
            }
        return await tool(*args, **kwargs)

    return wrapper
