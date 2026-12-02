"""Tools the ADK agents call (GA-042). Shared by the orchestrator and every specialist.

Each tool reads our MongoDB data, so answers come from verified official information, never from
the model's memory. Tools return a `citation` (and, where known, a `contact`) that the API turns
into the answer's sources, so the model can't invent a link.

The database comes from a context variable set per request (tests point it at a temp database).
"""

from contextvars import ContextVar

from pymongo.asynchronous.database import AsyncDatabase

from app import catalogue, checklist
from app.db import get_db
from app.rag import store as rag_store
from app.rag.embeddings import Embedder, get_embedder

current_db: ContextVar[AsyncDatabase | None] = ContextVar("current_db", default=None)
current_lang: ContextVar[str] = ContextVar("current_lang", default="en")
current_embedder: ContextVar[Embedder | None] = ContextVar("current_embedder", default=None)
# Passages shown to the model in this request, by ref ("S1" -> citation). The assistant keeps only
# the ones the model actually cites in its answer, so a near-miss passage never becomes a source.
current_sources: ContextVar[dict[str, dict] | None] = ContextVar("current_sources", default=None)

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
    return {
        "service": service.model_dump(mode="json", exclude_none=True),
        "citation": _citation(doc, service.name),
        "contact": _contact(content, service.agency),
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
    return {
        "checklist": result.model_dump(mode="json", exclude_none=True),
        "citation": _citation(doc, name),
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


ALL_TOOLS = [
    search_services,
    get_service_details,
    build_personal_checklist,
    search_official_documents,
]
