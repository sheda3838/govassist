"""Service specialist agents (GA-043), without calling Gemini.

- Unit tests: tools locked to one service, details loaded into the instruction, guards.
- All five specialists run against the real service data and the real official passages
  (data/structured, data/raw; offline word-hashing embedder), loaded into a temporary database.
- End-to-end tests run the real ADK Runner and AgentTool with a scripted fake model, so they check
  the actual path a specialist's citations take, which ADK does not forward as events.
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
from app.agents.specialists import SPECIALISTS, agent_name, instruction_for
from app.api.errors import ApiError
from app.config import settings
from app.db_setup import setup
from app.index_documents import RAW_DIR, index_all
from app.load_services import DEFAULT_DIR, load, read
from app.rag.embeddings import HashingEmbedder
from app.schemas.assistant import AssistantQuestion
from tests.conftest import _temp_db

PAGE = "https://www.immigration.gov.lk/"  # the passport fixture's page
SLUGS = list(SPECIALISTS)
NEW = ["nic", "birth-certificate", "driving-licence", "police-clearance"]
REAL = {s["_id"]: s for s in read(DEFAULT_DIR)[1]}  # the real service records


def key(slug: str) -> str:
    return slug.replace("-", "_")


@pytest.fixture
def use_db(seeded_db):
    token = tools.current_db.set(seeded_db)
    yield
    tools.current_db.reset(token)


@pytest.fixture(scope="module")
async def real_db(mongo):
    """Temporary database with the real services and their official passages indexed."""
    async for db in _temp_db(mongo):
        await setup(db)
        await load(db, DEFAULT_DIR)
        result = await index_all(db, HashingEmbedder(), SLUGS, RAW_DIR)
        assert all(r.startswith("indexed") for r in result.values()), result
        yield db


@pytest.fixture
def use_real(real_db):
    tokens = (tools.current_db.set(real_db), tools.current_embedder.set(HashingEmbedder()))
    yield real_db
    tools.current_db.reset(tokens[0])
    tools.current_embedder.reset(tokens[1])


@pytest.fixture
def recorded():
    """Capture what tools record for the request: citations, contact, flags, passages."""
    found = {"citations": {}, "contact": [], "flags": {}, "sources": {}}
    tokens = (
        tools.current_citations.set(found["citations"]),
        tools.current_contact.set(found["contact"]),
        tools.current_flags.set(found["flags"]),
        tools.current_sources.set(found["sources"]),
    )
    yield found
    for var, token in zip(
        (
            tools.current_citations,
            tools.current_contact,
            tools.current_flags,
            tools.current_sources,
        ),
        tokens,
        strict=True,
    ):
        var.reset(token)


def tool_names(agent) -> list[str]:
    return [getattr(t, "name", None) or t.__name__ for t in agent.tools]


def params(func) -> list[str]:
    """The parameters Gemini is told a function tool takes."""
    schema = FunctionTool(func)._get_declaration().parameters_json_schema or {}
    return list(schema.get("properties", {}))


def specialist_of(agent, slug: str = "passport"):
    return next(
        t.agent for t in agent.tools if isinstance(t, AgentTool) and t.name == agent_name(slug)
    )


# ---------- tools locked to one service ----------


@pytest.mark.parametrize("slug", SLUGS)
def test_scoped_tools_are_locked_to_their_service(slug):
    checklist, search, offer, not_sure = tools.scoped_tools(slug, "x")
    assert [checklist.__name__, search.__name__, offer.__name__, not_sure.__name__] == [
        f"build_{key(slug)}_checklist",
        f"search_{key(slug)}_documents",
        f"offer_{key(slug)}_questions",
        "report_not_sure",
    ]
    # The model can't pass another slug: the only parameters are answers / query / none.
    assert (params(checklist), params(search), params(offer), params(not_sure)) == (
        ["answers"],
        ["query"],
        ["known_answers"],
        [],
    )


# A real situation per service, and what the official rules must give for it.
SITUATIONS = {
    "passport": ({"is_renewal": True, "age_group": "adult"}, {"old-passport"}, {"parent-nic"}),
    "nic": ({"application_type": "lost", "one_day": False}, {"police-complaint"}, set()),
    "birth-certificate": (
        {"knows_registration_number": False, "need_translation": True},
        {"translation-form"},
        set(),
    ),
    "driving-licence": (
        {"licence_type": "heavy", "office_type": "offline"},
        {"current-licence", "photos"},
        {"birth-cert"},
    ),
    "police-clearance": (
        {"applicant": "relative", "is_married": True},
        {"relative-id", "spouse-details"},
        set(),
    ),
}


@pytest.mark.parametrize("slug", SLUGS)
async def test_scoped_checklist_uses_the_rule_engine(slug, use_real, recorded):
    answers, required, excluded = SITUATIONS[slug]
    checklist = tools.scoped_tools(slug, "x")[0]
    mine = await checklist(answers)
    assert mine == await tools.build_personal_checklist(slug, answers)  # same engine, same data
    docs = {d["id"]: d["required"] for d in mine["checklist"]["documents"]}
    assert all(docs.get(d) is True for d in required), docs
    assert not excluded & set(docs), docs
    assert list(recorded["citations"]) == [REAL[slug]["source_url"]]


@pytest.mark.parametrize("slug", SLUGS)
async def test_scoped_search_finds_only_its_own_services_passages(
    slug, use_real, recorded, monkeypatch
):
    """Real official passages of all five services are indexed; a specialist sees only its own."""
    monkeypatch.setattr(tools, "MIN_SCORE", 0.0)  # word-hashing scores are low: keep the top 5
    search = tools.scoped_tools(slug, "x")[1]
    result = await search("documents fee office lost apply")
    assert result["passages"], "no passages indexed for this service"
    assert {s["service_slug"] for s in recorded["sources"].values()} == {slug}


async def test_report_not_sure_flags_the_answer_and_notes_the_office(use_db, recorded):
    assert await tools.report_not_sure("passport") == {"ok": True}
    assert recorded["flags"] == {"not_sure": True}
    assert recorded["contact"][0]["name"] == "Head Office, Battaramulla"


@pytest.mark.parametrize("slug", SLUGS)
async def test_general_tools_send_every_service_to_its_specialist(slug, use_real):
    guarded = {
        t.__name__: t
        for t in build_agent("gemini-x", mode="multi").tools
        if callable(t) and not isinstance(t, AgentTool)
    }
    for name in ("get_service_details", "build_personal_checklist", "search_official_documents"):
        assert getattr(guarded[name], "__wrapped__", None) is not None, name
    refused = await guarded["get_service_details"](service_slug=slug)
    assert agent_name(slug) in refused["error"] and "service" not in refused
    # Gemini sees exactly the original tool: name, description and parameters.
    original = FunctionTool(tools.get_service_details)._get_declaration()
    assert FunctionTool(guarded["get_service_details"])._get_declaration() == original


# ---------- building the agents ----------


def test_single_mode_tools_and_instruction():
    agent = build_agent("gemini-x", mode="single")
    assert agent.tools == tools.ALL_TOOLS and agent.instruction == INSTRUCTION
    assert tool_names(agent) == [
        "search_services",
        "get_service_details",
        "build_personal_checklist",
        "search_official_documents",
        "offer_checklist",
        "plan_journey",
        "report_not_sure",
    ]


def test_multi_mode_has_a_specialist_per_service():
    agent = build_agent("gemini-x", mode="multi")
    assert tool_names(agent) == [
        "search_services",
        "passport_specialist",
        "nic_specialist",
        "birth_certificate_specialist",
        "driving_licence_specialist",
        "police_clearance_specialist",
        "get_service_details",
        "build_personal_checklist",
        "search_official_documents",
        "plan_journey",
        "report_not_sure",
    ]
    for slug in SLUGS:
        specialist = specialist_of(agent, slug)
        assert specialist.model == "gemini-x"
        assert tool_names(specialist) == [
            f"build_{key(slug)}_checklist",
            f"search_{key(slug)}_documents",
            f"offer_{key(slug)}_questions",
            "report_not_sure",
        ]
    for slug in SLUGS:  # the orchestrator is told about every specialist
        assert f"{agent_name(slug)} ({slug})" in agent.instruction


@pytest.mark.parametrize("slug", SLUGS)
@pytest.mark.parametrize("lang", ["en", "si", "ta"])
async def test_specialist_always_gets_its_details_in_the_citizens_language(
    slug, lang, use_real, recorded
):
    """Details are loaded by code: citation, contact and documents are there without the model
    choosing to fetch them, in the citizen's language."""
    token = tools.current_lang.set(lang)
    try:
        text = await instruction_for(slug)(None)
    finally:
        tools.current_lang.reset(token)
    content = REAL[slug]["content"][lang]
    assert content["name"] in text and content["documents"][0]["name"] in text
    assert SPECIALISTS[slug].focus in text
    # Same safety rules as the orchestrator, word for word.
    assert INSTRUCTION.split("Rules you must always follow:")[1] in text
    assert list(recorded["citations"]) == [REAL[slug]["source_url"]]
    assert recorded["contact"][0]["name"] == content["offices"][0]["name"]


def test_police_clearance_specialist_never_gives_a_fee():
    """No fee or processing time is confirmed for police clearance: the data has none, and the
    specialist is told not to give one."""
    assert REAL["police-clearance"]["fees"] == []
    assert "never give an amount or a number of days" in SPECIALISTS["police-clearance"].focus


def test_each_backup_model_has_its_own_specialists(monkeypatch):
    monkeypatch.setattr(settings, "agent_mode", "multi")
    monkeypatch.setattr(settings, "gemini_model", "main")
    monkeypatch.setattr(settings, "gemini_fallback_models", "backup1,backup2")
    assistant = GeminiAssistant()
    for runner in assistant.runners:
        models = {specialist_of(runner.agent, slug).model for slug in SLUGS}
        assert models == {runner.agent.model}
    assert [r.agent.model for r in assistant.runners] == ["main", "backup1", "backup2"]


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


def default_route():
    return [[("passport_specialist", "[Language: en] I lost my passport.")]]


class ScriptedLlm(BaseLlm):
    """Plays every agent.

    Orchestrator: for each turn in `route`, call those specialists (several = in parallel), then
    pass their replies on, joined (or say `orchestrator_reply`).
    Specialist: run `steps[slug]` (default: one search), then reply `replies[slug]`, where
    "{ref}" is the ref of the first passage its search returned.
    `fail_specialist` makes the specialists' model raise that Gemini error code.
    """

    route: list = []
    orchestrator_reply: str | None = None
    steps: dict = {}
    replies: dict = {}
    fail_specialist: int | None = None
    requests: list = []

    async def generate_content_async(self, llm_request, stream: bool = False):
        self.requests.append(llm_request)
        contents = llm_request.contents
        responses = [p.function_response for c in contents for p in (c.parts or [])]
        responses = [r for r in responses if r]
        if "search_services" in llm_request.tools_dict:  # the orchestrator
            turn = sum(1 for c in contents if c.role == "model")
            route = self.route or default_route()
            if turn < len(route):
                # A specialist takes a request; another tool (plan_journey) takes its args.
                parts = [
                    call(name, **req) if isinstance(req, dict) else call(name, request=req)
                    for name, req in route[turn]
                ]
            else:
                passed_on = "\n".join(
                    r.response["result"] for r in responses if "result" in r.response
                )
                parts = [text_part(self.orchestrator_reply or passed_on)]
        else:
            slug = next(s for s in SLUGS if f"search_{key(s)}_documents" in llm_request.tools_dict)
            if self.fail_specialist:
                code = self.fail_specialist
                body = {"error": {"code": code, "message": "x", "status": "X"}}
                raise errors.ClientError(code, body)
            steps = self.steps.get(slug, [(f"search_{key(slug)}_documents", {"query": "q"})])
            if len(responses) < len(steps):
                name, args = steps[len(responses)]
                parts = [call(name, **args)]
            else:
                passages = [p for r in responses for p in r.response.get("passages", [])]
                ref = passages[0]["ref"] if passages else "S0"
                reply = self.replies.get(slug, "Report the loss to the police first. [{ref}]")
                parts = [text_part(reply.format(ref=ref))]
        yield LlmResponse(content=types.Content(role="model", parts=parts))


def passage_url(slug: str) -> str:
    return "https://www.immigration.gov.lk/lost" if slug == "passport" else f"https://x.lk/{slug}"


@pytest.fixture
def fake_search(monkeypatch):
    """Search that registers one passage per call, numbered like the real tool."""
    searched = []

    async def search(query, service_slug):
        searched.append(service_slug)
        sources = tools.current_sources.get()
        ref = f"S{len(sources) + 1}"
        sources[ref] = {
            "title": f"{service_slug} passage",
            "url": passage_url(service_slug),
            "service_slug": service_slug,
            "snippet": "...",
        }
        return {"passages": [{"ref": ref, "title": "t", "text": "..."}]}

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


async def run_multi(llm, db, lang="en"):
    """One question through GeminiAssistant._run (one model, no backups)."""
    assistant = multi_assistant(llm)
    question = AssistantQuestion(question="I lost my passport", lang=lang)
    return [e async for e in assistant._run(assistant.runners[0], question, db)]


def scripted(**kw) -> ScriptedLlm:
    return ScriptedLlm(model=kw.pop("model", "scripted"), requests=[], **kw)


def specialist_requests(llm, slug):
    return [r for r in llm.requests if f"search_{key(slug)}_documents" in r.tools_dict]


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


@pytest.mark.parametrize("slug", NEW)
async def test_each_question_reaches_its_own_specialist(slug, real_db, fake_search):
    """Routing: the orchestrator's call reaches that specialist, which uses its own service's
    tools and details; its citations (page and passage) reach the answer."""
    llm = scripted(
        route=[[(agent_name(slug), f"[Language: en] A question about {slug}.")]],
        replies={slug: f"Answer about {slug}. [{{ref}}]"},
    )
    answer = (await run_multi(llm, real_db))[-1][1]
    assert fake_search == [slug]
    assert answer.fallback is False and answer.answer == f"Answer about {slug}."
    assert [c.url for c in answer.citations] == [REAL[slug]["source_url"], passage_url(slug)]
    # Only this specialist ran, with this service's details in its instruction.
    ran = {s for s in SLUGS if specialist_requests(llm, s)}
    assert ran == {slug}
    name = REAL[slug]["content"]["en"]["name"]
    assert name in specialist_requests(llm, slug)[0].config.system_instruction


async def test_question_about_two_services_calls_both_specialists(real_db, fake_search):
    """'A passport, but I have no NIC': both specialists run (in parallel), each on its own
    service; both pages and both passages are cited, and the refs don't clash."""
    llm = scripted(
        route=[
            [
                ("nic_specialist", "[Language: en] First NIC."),
                ("passport_specialist", "[Language: en] Passport, adult."),
            ]
        ],
        replies={"nic": "Get your NIC first. [{ref}]", "passport": "Then the passport. [{ref}]"},
    )
    answer = (await run_multi(llm, real_db))[-1][1]
    assert sorted(fake_search) == ["nic", "passport"]
    assert answer.fallback is False
    assert "[S" not in answer.answer
    assert "Get your NIC first." in answer.answer and "Then the passport." in answer.answer
    urls = {c.url for c in answer.citations}
    assert urls == {
        REAL["nic"]["source_url"],
        REAL["passport"]["source_url"],
        passage_url("nic"),
        passage_url("passport"),
    }


async def test_ref_dropped_by_orchestrator_keeps_page_citation_only(seeded_db, fake_search):
    """If the orchestrator rewrites the reply without [S1], the passage is not a source."""
    answer = (await run_multi(scripted(orchestrator_reply="Report it."), seeded_db))[-1][1]
    assert [c.url for c in answer.citations] == [PAGE]


@pytest.mark.parametrize("slug", SLUGS)
async def test_specialist_not_sure_is_a_fallback_with_its_office(slug, real_db, fake_search):
    llm = scripted(
        route=[[(agent_name(slug), "[Language: en] Something not in the guides.")]],
        steps={slug: [(f"search_{key(slug)}_documents", {"query": "q"}), ("report_not_sure", {})]},
        replies={slug: "I am not sure. Please contact the office."},
    )
    answer = (await run_multi(llm, real_db))[-1][1]
    assert answer.fallback is True
    assert answer.contact.name == REAL[slug]["content"]["en"]["offices"][0]["name"]


async def test_copied_language_line_is_removed(seeded_db, fake_search):
    """Seen live once in multi mode: the reply started with our own "[Language: en]" line."""
    answer = await run_multi(scripted(orchestrator_reply="[Language: en] Hello."), seeded_db)
    assert answer[-1][1].answer == "Hello."


@pytest.mark.parametrize("lang", ["si", "ta"])
async def test_specialist_works_in_the_citizens_language(lang, real_db, fake_search):
    slug = "driving-licence"
    llm = scripted(route=[[(agent_name(slug), f"[Language: {lang}] ...")]])
    answer = (await run_multi(llm, real_db, lang=lang))[-1][1]
    assert answer.lang == lang
    instruction = specialist_requests(llm, slug)[0].config.system_instruction
    assert REAL[slug]["content"][lang]["name"] in instruction
    assert answer.citations[0].title == REAL[slug]["content"][lang]["name"]


# ---------- end to end: rate limits inside a specialist ----------


async def ask_all(assistant, db):
    q = AssistantQuestion(question="I lost my NIC")
    return [e async for e in assistant.ask(q, db)]


@pytest.fixture
def with_key(monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", SecretStr("test-key"))


NIC_ROUTE = [[("nic_specialist", "[Language: en] I lost my NIC.")]]


async def test_rate_limited_specialist_moves_to_the_backup_model(real_db, fake_search, with_key):
    """A 429 inside a specialist reaches us; the whole question (orchestrator and specialist)
    moves to the backup model."""
    main = scripted(model="main", route=NIC_ROUTE, fail_specialist=429)
    backup = scripted(model="backup", route=NIC_ROUTE)
    answer = (await ask_all(multi_assistant(main, backup), real_db))[-1][1]
    assert answer.fallback is False and answer.answer == "Report the loss to the police first."
    # Every model call of the answer was made by the backup model, at both levels.
    assert {r.model for r in backup.requests} == {"backup"}
    assert specialist_requests(backup, "nic") and specialist_requests(main, "nic")


async def test_rate_limit_on_every_model_is_a_429(real_db, fake_search, with_key):
    llms = [scripted(model=m, route=NIC_ROUTE, fail_specialist=429) for m in ("main", "backup")]
    with pytest.raises(ApiError) as e:
        await ask_all(multi_assistant(*llms), real_db)
    assert e.value.status == 429 and len(llms[1].requests) > 0  # backup was tried


async def test_bad_request_is_not_retried_on_another_model(real_db, fake_search, with_key):
    main = scripted(model="main", route=NIC_ROUTE, fail_specialist=400)
    backup = scripted(model="backup", route=NIC_ROUTE)
    with pytest.raises(ApiError) as e:
        await ask_all(multi_assistant(main, backup), real_db)
    assert e.value.status == 503 and backup.requests == []


# ---------- journey planner in the chat (GA-048) ----------

ADULT = {"passport": {"is_renewal": False, "age_group": "adult"}}


async def test_plan_journey_tool_gives_the_order_from_the_data(use_real):
    plan, cited = {}, {}
    token, cited_token = tools.current_plan.set(plan), tools.current_citations.set(cited)
    try:
        result = await tools.plan_journey("passport", ADULT, ["birth-certificate"])
        planned = sorted(c["service_slug"] for c in cited.values())
        single = await tools.plan_journey("birth-certificate", {}, [])
        bad = await tools.plan_journey("passport", {"passport": {"age_group": "old"}}, [])
        unknown = await tools.plan_journey("visa", {}, [])
    finally:
        tools.current_plan.reset(token)
        tools.current_citations.reset(cited_token)
    # GA-032: the plan comes from these services' official pages, so they are its sources.
    assert planned == ["nic", "passport"]
    assert [s["service_slug"] for s in result["steps"]] == ["nic", "passport"]
    assert "error" in bad and "error" in unknown
    # The journey to offer is the last real (multi-step) plan; one step is not a journey.
    assert single["steps"][0]["service_slug"] == "birth-certificate"
    assert plan == {"goal": "passport", "answers": ADULT, "have": ["birth-certificate"]}


async def test_chat_answer_offers_the_planned_journey(real_db, fake_search):
    """'Passport, no NIC': the orchestrator plans (deterministic order), asks both specialists,
    and the answer carries the planner's journey for the "Start this journey" button."""
    llm = scripted(
        route=[
            [
                (
                    "plan_journey",
                    {
                        "goal_service": "passport",
                        "answers": ADULT,
                        "already_have": ["birth-certificate"],
                    },
                )
            ],
            [
                ("nic_specialist", "[Language: en] First NIC."),
                ("passport_specialist", "[Language: en] Passport after the NIC."),
            ],
        ],
        replies={"nic": "Get your NIC first. [{ref}]", "passport": "Then the passport. [{ref}]"},
    )
    answer = (await run_multi(llm, real_db))[-1][1]
    assert answer.fallback is False
    assert answer.journey.model_dump() == {
        "goal": "passport",
        "answers": ADULT,
        "have": ["birth-certificate"],
    }
    # The planner's result reached the orchestrator, in order.
    plan_result = next(
        p.function_response.response
        for r in llm.requests
        for c in r.contents
        for p in (c.parts or [])
        if p.function_response and p.function_response.name == "plan_journey"
    )
    assert [s["service_slug"] for s in plan_result["steps"]] == ["nic", "passport"]


async def test_answer_without_a_plan_offers_no_journey(seeded_db, fake_search):
    answer = (await run_multi(scripted(), seeded_db))[-1][1]
    assert answer.journey is None


async def test_streamed_answer_can_finish_in_another_task(seeded_db, fake_search):
    """Seen live (5 Dec): over SSE, FastAPI reads the first event in the request's task and
    Starlette streams the rest from its own task. Resetting the ContextVar tokens there raised
    ValueError after the last word, so every streamed chat answer ended with an error."""
    import asyncio

    assistant = multi_assistant(scripted())
    question = AssistantQuestion(question="I lost my passport", lang="en")
    events = assistant._run(assistant.runners[0], question, seeded_db)
    first = await anext(events)  # like `first = await anext(events)` in api/assistant.py

    async def rest():  # a new task gets a copy of the context, as Starlette's stream does
        return [e async for e in events]

    later = await asyncio.create_task(rest())
    kinds = [first[0], *(kind for kind, _ in later)]
    assert kinds[-1] == "done" and later[-1][1].citations


# ---------- questions as buttons in the chat ----------


async def test_offer_shows_only_the_questions_that_still_matter(use_real):
    offer, cited = {}, {}
    tokens = tools.current_offer.set(offer), tools.current_citations.set(cited)
    try:
        # "I'm renewing" was said in the chat; a wrong guess for the age is dropped.
        result = await tools.offer_checklist("passport", {"is_renewal": True, "age_group": "old"})
    finally:
        tools.current_offer.reset(tokens[0])
        tools.current_citations.reset(tokens[1])
    assert offer == {"service_slug": "passport", "answers": {"is_renewal": True}}
    # Only the age: the parents' question matters only for under-16s.
    assert result["shown_to_citizen"] == ["How old is the person who needs the passport?"]
    assert [c["service_slug"] for c in cited.values()] == ["passport"]


async def test_no_offer_when_everything_is_answered(use_real):
    offer = {}
    token = tools.current_offer.set(offer)
    try:
        result = await tools.offer_checklist("nic", {"application_type": "first", "one_day": False})
    finally:
        tools.current_offer.reset(token)
    assert result["shown_to_citizen"] == [] and offer == {}


async def test_answer_carries_the_offered_questions(seeded_db, fake_search):
    """The specialist offers the questions; the answer carries them for the chat's buttons."""
    llm = scripted(
        route=[[("passport_specialist", "[Language: en] How do I renew my passport?")]],
        steps={"passport": [("offer_passport_questions", {"known_answers": {}})]},
        replies={"passport": "Adults pay Rs 10,000. Answer the questions below."},
    )
    answer = (await run_multi(llm, seeded_db))[-1][1]
    assert answer.personalise.model_dump() == {"service_slug": "passport", "answers": {}}
