"""Passport specialist proof of concept (GA-043), without calling Gemini.

The end-to-end tests run the real ADK Runner and AgentTool with a scripted fake model, so they
check the actual path a specialist's citations take, which ADK does not forward as events.
"""

import pytest
from google.adk.models import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools.agent_tool import AgentTool
from google.adk.tools.function_tool import FunctionTool
from google.genai import errors, types
from pydantic import SecretStr

from app.agents import tools
from app.agents.assistant import GeminiAssistant, collect_tool_output
from app.agents.orchestrator import INSTRUCTION, build_agent
from app.config import settings
from app.schemas.assistant import AssistantQuestion

PAGE = "https://www.immigration.gov.lk/"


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


def specialist_of(agent):
    return next(t for t in agent.tools if isinstance(t, AgentTool)).agent


# ---------- tools locked to one service ----------


async def test_scoped_tools_are_locked_to_passport(use_db):
    checklist, search, not_sure = tools.scoped_tools("passport", "passport")
    assert [checklist.__name__, search.__name__, not_sure.__name__] == [
        "build_passport_checklist",
        "search_passport_documents",
        "report_not_sure",
    ]
    # Same rule engine as the general tool.
    answers = {"is_renewal": True, "age_group": "adult"}
    assert await checklist(answers) == await tools.build_personal_checklist("passport", answers)
    # The model can't pass another slug: the only parameters are answers / query / none.
    assert (params(checklist), params(search), params(not_sure)) == (["answers"], ["query"], [])


async def test_scoped_search_only_searches_its_own_service(monkeypatch):
    seen = []

    async def fake_search(query, service_slug):
        seen.append(service_slug)
        return {"passages": []}

    monkeypatch.setattr(tools, "search_official_documents", fake_search)
    search = tools.scoped_tools("passport", "passport")[1]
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
    assert list(found) == [PAGE]  # one entry per page
    assert contact[0]["name"] == "Head Office, Battaramulla"


async def test_report_not_sure_flags_the_answer_and_notes_the_office(use_db):
    flags, contact = {}, []
    t1, t2 = tools.current_flags.set(flags), tools.current_contact.set(contact)
    try:
        assert await tools.report_not_sure("passport") == {"ok": True}
    finally:
        tools.current_flags.reset(t1)
        tools.current_contact.reset(t2)
    assert flags == {"not_sure": True}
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


def test_single_mode_tools_and_instruction():
    agent = build_agent("gemini-x", mode="single")
    assert agent.tools == tools.ALL_TOOLS and agent.instruction == INSTRUCTION
    assert tool_names(agent) == [
        "search_services",
        "get_service_details",
        "build_personal_checklist",
        "search_official_documents",
        "report_not_sure",
    ]


def test_multi_mode_adds_the_passport_specialist():
    agent = build_agent("gemini-x", mode="multi")
    assert tool_names(agent) == [
        "search_services",
        "passport_specialist",
        "get_service_details",
        "build_personal_checklist",
        "search_official_documents",
        "report_not_sure",
    ]
    specialist = specialist_of(agent)
    assert specialist.model == "gemini-x"
    assert tool_names(specialist) == [
        "build_passport_checklist",
        "search_passport_documents",
        "report_not_sure",
    ]


async def test_specialist_always_gets_the_details_in_its_language(use_db):
    """Issues 2 and 3: details are loaded by code, so citation, contact and the usual documents
    (NIC, birth certificate) are there without the model choosing to fetch them."""
    instruction = specialist_of(build_agent("gemini-x", mode="multi")).instruction
    found, contact = {}, []
    t1, t2 = tools.current_citations.set(found), tools.current_contact.set(contact)
    lang = tools.current_lang.set("si")
    try:
        text = await instruction(None)
    finally:
        tools.current_citations.reset(t1)
        tools.current_contact.reset(t2)
        tools.current_lang.reset(lang)
    # Same safety rules as the orchestrator, word for word.
    assert INSTRUCTION.split("Rules you must always follow:")[1] in text
    assert "A special case adds to the usual requirements" in text
    assert '"id": "nic"' in text and '"id": "birth-cert"' in text
    assert "SI-NAME passport" in text  # the fixture's Sinhala translation
    assert list(found) == [PAGE] and contact[0]["name"] == "Head Office, Battaramulla"


def test_each_backup_model_has_its_own_specialist(monkeypatch):
    monkeypatch.setattr(settings, "agent_mode", "multi")
    monkeypatch.setattr(settings, "gemini_model", "main")
    monkeypatch.setattr(settings, "gemini_fallback_models", "backup1,backup2")
    assistant = GeminiAssistant()
    pairs = [(r.agent.model, specialist_of(r.agent).model) for r in assistant.runners]
    assert pairs == [("main", "main"), ("backup1", "backup1"), ("backup2", "backup2")]


def test_multi_mode_wiring_needs_no_key(monkeypatch):
    """Building the multi-mode assistant makes no network calls."""
    monkeypatch.setattr(settings, "agent_mode", "multi")
    monkeypatch.setattr(settings, "gemini_api_key", SecretStr(""))
    assert len(GeminiAssistant().runners) >= 1


# ---------- end to end: real ADK Runner + AgentTool, scripted model ----------


def text_part(text):
    return types.Part.from_text(text=text)


def call(name, **args):
    return types.Part.from_function_call(name=name, args=args)


class ScriptedLlm(BaseLlm):
    """Plays both agents.

    Orchestrator: call the specialist, then pass its reply on (or say `orchestrator_reply`).
    Specialist: run `specialist_steps` (one tool call each), then answer `specialist_reply`.
    `fail_specialist` makes the specialist's model raise that Gemini error code.
    """

    orchestrator_reply: str | None = None
    specialist_steps: list = [("search_passport_documents", {"query": "lost passport"})]
    specialist_reply: str = "Report the loss to the police first. [S1]"
    fail_specialist: int | None = None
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
                part = call("passport_specialist", request="[Language: en] I lost my passport.")
            else:
                part = text_part(self.orchestrator_reply or responses[-1].response["result"])
        elif self.fail_specialist:
            code = self.fail_specialist
            raise errors.ClientError(code, {"error": {"code": code, "message": "x", "status": "X"}})
        elif len(responses) < len(self.specialist_steps):
            name, args = self.specialist_steps[len(responses)]
            part = call(name, **args)
        else:
            part = text_part(self.specialist_reply)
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


def multi_assistant(*llms) -> GeminiAssistant:
    """A GeminiAssistant in multi mode with one real ADK Runner per scripted model."""
    assistant = object.__new__(GeminiAssistant)  # skip __init__: no Gemini key needed
    assistant.sessions = InMemorySessionService()
    assistant.models = [llm.model for llm in llms]
    assistant.runners = [
        Runner(
            app_name="govassist",
            agent=build_agent(llm, mode="multi"),
            session_service=assistant.sessions,
        )
        for llm in llms
    ]
    return assistant


async def run_multi(llm, seeded_db, lang="en"):
    """One question through GeminiAssistant._run (one model, no backups)."""
    assistant = multi_assistant(llm)
    question = AssistantQuestion(question="I lost my passport", lang=lang)
    return [e async for e in assistant._run(assistant.runners[0], question, seeded_db)]


def scripted(**kw) -> ScriptedLlm:
    return ScriptedLlm(model=kw.pop("model", "scripted"), requests=[], **kw)


async def test_specialist_citations_reach_the_answer(seeded_db, fake_search, monkeypatch):
    # Prove the problem first: ADK does not forward the specialist's tool events, so the
    # event-based collector alone would find no citation at all.
    seen_by_collector: dict = {}
    real_collect = collect_tool_output

    def spy(event, citations, contact):
        real_collect(event, seen_by_collector, [])
        real_collect(event, citations, contact)

    monkeypatch.setattr("app.agents.assistant.collect_tool_output", spy)

    answer = (await run_multi(scripted(), seeded_db))[-1][1]

    assert seen_by_collector == {}  # the event stream carried no citation
    assert fake_search == ["passport"]  # the specialist searched passport passages only
    assert answer.fallback is False
    assert answer.answer == "Report the loss to the police first."  # ref removed from the text
    # The service page (its details, loaded for the specialist) and the cited passage.
    assert [c.url for c in answer.citations] == [PAGE, "https://www.immigration.gov.lk/lost"]


async def test_ref_dropped_by_orchestrator_keeps_page_citation_only(seeded_db, fake_search):
    """If the orchestrator rewrites the reply without [S1], the passage is not a source."""
    answer = (await run_multi(scripted(orchestrator_reply="Report it."), seeded_db))[-1][1]
    assert [c.url for c in answer.citations] == [PAGE]


async def test_specialist_not_sure_is_a_fallback_with_the_office(seeded_db, fake_search):
    """Issue 2 (seen live): only searched, nothing relevant, "not sure" without the office."""
    llm = scripted(
        specialist_steps=[
            ("search_passport_documents", {"query": "name differs"}),
            ("report_not_sure", {}),
        ],
        specialist_reply="I am not sure. Please contact the Department of Immigration.",
    )
    answer = (await run_multi(llm, seeded_db))[-1][1]
    assert answer.fallback is True
    assert answer.contact is not None and answer.contact.name == "Head Office, Battaramulla"


async def test_copied_language_line_is_removed(seeded_db, fake_search):
    """Seen live once in multi mode: the reply started with our own "[Language: en]" line."""
    answer = await run_multi(scripted(orchestrator_reply="[Language: en] Hello."), seeded_db)
    assert answer[-1][1].answer == "Hello."


async def test_specialist_works_in_the_citizens_language(seeded_db, fake_search):
    llm = scripted()
    answer = (await run_multi(llm, seeded_db, lang="si"))[-1][1]
    assert answer.lang == "si"
    specialist_requests = [r for r in llm.requests if "passport_specialist" not in r.tools_dict]
    assert "SI-NAME passport" in specialist_requests[0].config.system_instruction


# ---------- end to end: rate limits inside the specialist ----------


async def ask_all(assistant, seeded_db):
    q = AssistantQuestion(question="I lost my passport")
    return [e async for e in assistant.ask(q, seeded_db)]


@pytest.fixture
def with_key(monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", SecretStr("test-key"))


async def test_rate_limited_specialist_moves_to_the_backup_model(seeded_db, fake_search, with_key):
    """Issue 1: a 429 inside the specialist reaches us; the whole question (orchestrator and
    specialist) moves to the backup model."""
    main = scripted(model="main", fail_specialist=429)
    backup = scripted(model="backup")
    events = await ask_all(multi_assistant(main, backup), seeded_db)
    answer = events[-1][1]
    assert answer.fallback is False and answer.answer == "Report the loss to the police first."
    # Every model call of the answer was made by the backup model, at both levels.
    assert {r.model for r in backup.requests} == {"backup"} and len(backup.requests) >= 3
    assert any("passport_specialist" not in r.tools_dict for r in backup.requests)


async def test_rate_limit_on_every_model_is_a_429(seeded_db, fake_search, with_key):
    from app.api.errors import ApiError

    llms = [scripted(model=m, fail_specialist=429) for m in ("main", "backup")]
    with pytest.raises(ApiError) as e:
        await ask_all(multi_assistant(*llms), seeded_db)
    assert e.value.status == 429 and len(llms[1].requests) > 0  # backup was tried


async def test_bad_request_is_not_retried_on_another_model(seeded_db, fake_search, with_key):
    from app.api.errors import ApiError

    main, backup = scripted(model="main", fail_specialist=400), scripted(model="backup")
    with pytest.raises(ApiError) as e:
        await ask_all(multi_assistant(main, backup), seeded_db)
    assert e.value.status == 503 and backup.requests == []
