"""Passport specialist proof of concept (GA-043), without calling Gemini.

The end-to-end tests run the real ADK Runner and AgentTool with a scripted fake model, so they
check the actual path a specialist's citations take, which ADK does not forward as events.
"""

import pytest
from google.adk.models import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.adk.sessions import InMemorySessionService
from google.adk.tools.agent_tool import AgentTool
from google.adk.tools.function_tool import FunctionTool
from google.genai import types
from pydantic import SecretStr

from app.agents import tools
from app.agents.assistant import GeminiAssistant, collect_tool_output
from app.agents.orchestrator import INSTRUCTION, build_agent
from app.config import settings
from app.schemas.assistant import AssistantQuestion


@pytest.fixture
def use_db(seeded_db):
    token = tools.current_db.set(seeded_db)
    yield
    tools.current_db.reset(token)


def tool_names(agent) -> list[str]:
    return [getattr(t, "name", None) or t.__name__ for t in agent.tools]


def params(func) -> list[str]:
    """The parameters Gemini is told a function tool takes."""
    schema = FunctionTool(func)._get_declaration().parameters_json_schema or {}
    return list(schema.get("properties", {}))


# ---------- tools locked to one service ----------


async def test_scoped_tools_are_locked_to_passport(use_db):
    details, checklist, search = tools.scoped_tools("passport", "passport")
    assert [details.__name__, checklist.__name__, search.__name__] == [
        "get_passport_details",
        "build_passport_checklist",
        "search_passport_documents",
    ]
    # Same data and rule engine as the general tools.
    assert await details() == await tools.get_service_details("passport")
    mine = await checklist({"is_renewal": True, "age_group": "adult"})
    general = await tools.build_personal_checklist(
        "passport", {"is_renewal": True, "age_group": "adult"}
    )
    assert mine == general
    # The model can't pass another slug: the only parameters are answers / query.
    assert params(details) == []
    assert params(checklist) == ["answers"]
    assert params(search) == ["query"]


async def test_scoped_search_only_searches_its_own_service(monkeypatch):
    seen = []

    async def fake_search(query, service_slug):
        seen.append(service_slug)
        return {"passages": []}

    monkeypatch.setattr(tools, "search_official_documents", fake_search)
    search = tools.scoped_tools("passport", "passport")[2]
    await search("how much for a birth certificate copy?")
    assert seen == ["passport"]


async def test_tools_record_citation_and_contact_in_the_request(use_db):
    found, contact = {}, []
    t1, t2 = tools.current_citations.set(found), tools.current_contact.set(contact)
    try:
        await tools.get_service_details("passport")
        await tools.build_personal_checklist("passport", {"is_renewal": True})
    finally:
        tools.current_citations.reset(t1)
        tools.current_contact.reset(t2)
    assert list(found) == ["https://www.immigration.gov.lk/"]  # one entry per page
    assert contact[0]["name"] == "Head Office, Battaramulla"


async def test_general_tools_send_passport_to_the_specialist(use_db):
    guarded = tools.delegating(tools.get_service_details, {"passport": "passport_specialist"})
    refused = await guarded(service_slug="passport")
    assert "passport_specialist" in refused["error"] and "service" not in refused
    assert (await guarded(service_slug="nic"))["service"]["slug"] == "nic"
    # Gemini sees exactly the original tool: name, description and parameters.
    original = FunctionTool(tools.get_service_details)._get_declaration()
    assert FunctionTool(guarded)._get_declaration() == original
    assert params(guarded) == ["service_slug"]


# ---------- building the agents ----------


def test_single_mode_is_unchanged():
    agent = build_agent("gemini-x", mode="single")
    assert agent.tools == tools.ALL_TOOLS and agent.instruction == INSTRUCTION


def test_multi_mode_adds_the_passport_specialist():
    agent = build_agent("gemini-x", mode="multi")
    assert tool_names(agent) == [
        "search_services",
        "passport_specialist",
        "get_service_details",
        "build_personal_checklist",
        "search_official_documents",
    ]
    specialist = next(t for t in agent.tools if isinstance(t, AgentTool)).agent
    assert specialist.model == "gemini-x"
    assert tool_names(specialist) == [
        "get_passport_details",
        "build_passport_checklist",
        "search_passport_documents",
    ]
    # The same safety rules as the orchestrator, word for word.
    assert "Rules you must always follow:" in specialist.instruction
    assert INSTRUCTION.split("Rules you must always follow:")[1] in specialist.instruction


def test_each_backup_model_has_its_own_specialist(monkeypatch):
    monkeypatch.setattr(settings, "agent_mode", "multi")
    monkeypatch.setattr(settings, "gemini_model", "main")
    monkeypatch.setattr(settings, "gemini_fallback_models", "backup1,backup2")
    assistant = GeminiAssistant()
    pairs = []
    for runner in assistant.runners:
        specialist = next(t for t in runner.agent.tools if isinstance(t, AgentTool)).agent
        pairs.append((runner.agent.model, specialist.model))
    assert pairs == [("main", "main"), ("backup1", "backup1"), ("backup2", "backup2")]


# ---------- end to end: real ADK Runner + AgentTool, scripted model ----------


class ScriptedLlm(BaseLlm):
    """Plays both agents. Orchestrator: call the specialist, then pass its reply on.
    Specialist: read the details, search, then answer citing the passage [S1]."""

    orchestrator_reply: str | None = None  # None: pass the specialist's reply on unchanged
    requests: list = []

    async def generate_content_async(self, llm_request, stream: bool = False):
        self.requests.append(llm_request)
        responses = [
            p.function_response
            for c in llm_request.contents
            for p in (c.parts or [])
            if p.function_response
        ]
        if "passport_specialist" in llm_request.tools_dict:  # the orchestrator
            if not responses:
                part = types.Part.from_function_call(
                    name="passport_specialist",
                    args={"request": "[Language: en] I lost my passport. What do I do?"},
                )
            else:
                passed_on = responses[-1].response["result"]
                part = types.Part.from_text(text=self.orchestrator_reply or passed_on)
        elif len(responses) == 0:
            part = types.Part.from_function_call(name="get_passport_details", args={})
        elif len(responses) == 1:
            part = types.Part.from_function_call(
                name="search_passport_documents", args={"query": "lost passport"}
            )
        else:
            part = types.Part.from_text(text="Report the loss to the police first. [S1]")
        yield LlmResponse(content=types.Content(role="model", parts=[part]))


PASSAGE = {
    "title": "Lost passport",
    "url": "https://www.immigration.gov.lk/lost",
    "service_slug": "passport",
    "snippet": "Report the loss...",
}


@pytest.fixture
def fake_search(monkeypatch):
    searched = []

    async def search(query, service_slug):
        searched.append(service_slug)
        tools.current_sources.get()["S1"] = PASSAGE
        return {"passages": [{"ref": "S1", "title": "Lost passport", "text": "Report..."}]}

    monkeypatch.setattr(tools, "search_official_documents", search)
    return searched


async def run_multi(llm, seeded_db, lang="en"):
    """One question through GeminiAssistant._run with a real ADK Runner in multi mode."""
    from google.adk.runners import Runner

    assistant = object.__new__(GeminiAssistant)  # skip __init__: no Gemini key needed
    assistant.sessions = InMemorySessionService()
    runner = Runner(
        app_name="govassist",
        agent=build_agent(llm, mode="multi"),
        session_service=assistant.sessions,
    )
    question = AssistantQuestion(question="I lost my passport", lang=lang)
    return [e async for e in assistant._run(runner, question, seeded_db)]


async def test_specialist_citations_reach_the_answer(seeded_db, fake_search, monkeypatch):
    # Prove the problem first: ADK does not forward the specialist's tool events, so the
    # event-based collector alone would find no citation at all.
    seen_by_collector: dict = {}
    real_collect = collect_tool_output

    def spy(event, citations, contact):
        real_collect(event, seen_by_collector, [])
        real_collect(event, citations, contact)

    monkeypatch.setattr("app.agents.assistant.collect_tool_output", spy)

    events = await run_multi(ScriptedLlm(model="scripted", requests=[]), seeded_db)
    answer = events[-1][1]

    assert seen_by_collector == {}  # the event stream carried no citation
    assert fake_search == ["passport"]  # the specialist searched passport passages only
    assert answer.fallback is False
    assert answer.answer == "Report the loss to the police first."  # ref removed from the text
    urls = [c.url for c in answer.citations]
    # The service page (from get_passport_details inside the specialist) and the cited passage.
    assert urls == ["https://www.immigration.gov.lk/", "https://www.immigration.gov.lk/lost"]
    assert ("progress", None) in events  # tool activity is visible to the timeout logic


async def test_ref_dropped_by_orchestrator_keeps_page_citation_only(seeded_db, fake_search):
    """If the orchestrator rewrites the reply without [S1], the passage is not a source."""
    llm = ScriptedLlm(model="scripted", requests=[], orchestrator_reply="Report it to the police.")
    answer = (await run_multi(llm, seeded_db))[-1][1]
    assert [c.url for c in answer.citations] == ["https://www.immigration.gov.lk/"]


async def test_copied_language_line_is_removed(seeded_db, fake_search):
    """Seen live once in multi mode: the reply started with our own "[Language: en]" line."""
    llm = ScriptedLlm(model="scripted", requests=[], orchestrator_reply="[Language: en] Hello.")
    assert (await run_multi(llm, seeded_db))[-1][1].answer == "Hello."


async def test_specialist_tools_answer_in_the_citizens_language(seeded_db, fake_search):
    llm = ScriptedLlm(model="scripted", requests=[])
    answer = (await run_multi(llm, seeded_db, lang="si"))[-1][1]
    assert answer.lang == "si"
    # The specialist's get_passport_details result was in Sinhala (the fixture's translation):
    # the language reaches tools inside the specialist.
    specialist_calls = [r for r in llm.requests if "passport_specialist" not in r.tools_dict]
    details = next(
        p.function_response.response
        for r in specialist_calls
        for c in r.contents
        for p in (c.parts or [])
        if p.function_response and p.function_response.name == "get_passport_details"
    )
    assert details["service"]["name"] == "SI-NAME passport"


async def test_live_key_is_not_needed_for_multi_mode_wiring(monkeypatch):
    """Building the multi-mode assistant makes no network calls."""
    monkeypatch.setattr(settings, "agent_mode", "multi")
    monkeypatch.setattr(settings, "gemini_api_key", SecretStr(""))
    assert len(GeminiAssistant().runners) >= 1
