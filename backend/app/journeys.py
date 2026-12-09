"""Journey planner (GA-048): which services, in which order. Deterministic: no AI.

A service lists the documents it needs from another service (`prerequisites` in the data, e.g.
the passport needs the NIC). The planner uses the checklist engine to see which of those
documents this citizen really needs (e.g. an NIC only for adults), skips what they already have,
and returns the services in order: prerequisites first, the goal last.

A document that might be needed, depending on a question not answered yet, adds no step: the
plan returns that question instead, so the citizen can answer it.
"""

from collections import defaultdict

from app.catalogue import localise
from app.checklist import AnswerError, deciding_questions, document_states, validate_answers
from app.schemas.catalogue import Lang
from app.schemas.journeys import (
    JourneyPlan,
    NeededFor,
    PlanQuestion,
    PlanRequest,
    PlanService,
    PlanStep,
)


class UnknownService(KeyError):
    pass


def validate(services: dict[str, dict], req: PlanRequest) -> None:
    """Raise UnknownService or AnswerError (with details) for a request the plan can't use."""
    if req.goal not in services:
        raise UnknownService(req.goal)
    details = [
        {"field": f"{field}", "message": f"Unknown service '{slug}'."}
        for field, slugs in (("have", req.have), ("answers", list(req.answers)))
        for slug in slugs
        if slug not in services
    ]
    for slug, answers in req.answers.items():
        if slug in services:
            try:
                validate_answers(services[slug], answers)
            except AnswerError as e:
                details += [{**d, "field": f"answers.{slug}.{d['field']}"} for d in e.details]
    if details:
        raise AnswerError(details)


def plan(services: dict[str, dict], req: PlanRequest, lang: Lang) -> JourneyPlan:
    """The journey for `req.goal`. `services` maps slug -> service document (all services)."""
    validate(services, req)
    have = set(req.have)
    order: list[str] = []
    waits: dict[str, list[str]] = {}
    needed_for: dict[str, list[tuple[str, str]]] = defaultdict(list)
    questions: list[tuple[str, str]] = []
    possible: list[str] = []

    def visit(slug: str) -> None:
        if slug in waits:
            return
        waits[slug] = []  # the data has no loops (checked when it is loaded)
        doc = services[slug]
        answers = req.answers.get(slug, {})
        states = document_states(doc, answers)
        for p in doc.get("prerequisites", []):
            state = states.get(p["document"], "hidden")
            if state in ("required", "maybe") and p["service"] not in possible:
                possible.append(p["service"])
            if p["service"] in have:
                continue
            if state == "required":
                visit(p["service"])
                waits[slug].append(p["service"])
                needed_for[p["service"]].append((slug, p["document"]))
            elif state == "maybe":
                questions.extend((slug, q) for q in deciding_questions(doc, answers, p["document"]))
        order.append(slug)

    visit(req.goal)

    content = {slug: localise(services[slug], lang)[0] for slug in services}

    def document_name(slug: str, doc_id: str) -> str:
        return next(d["name"] for d in content[slug]["documents"] if d["id"] == doc_id)

    def question(slug: str, qid: str) -> PlanQuestion:
        q = next(q for q in content[slug]["questions"] if q["id"] == qid)
        return PlanQuestion(service_slug=slug, **q)

    return JourneyPlan(
        goal=req.goal,
        lang=lang,
        steps=[
            PlanStep(
                service_slug=slug,
                name=content[slug]["name"],
                waits_for=waits[slug],
                needed_for=[
                    NeededFor(
                        service_slug=user,
                        document_id=doc_id,
                        document_name=document_name(user, doc_id),
                    )
                    for user, doc_id in needed_for[slug]
                ],
            )
            for slug in order
        ],
        questions=[question(s, q) for s, q in dict.fromkeys(questions)],
        prerequisites=[PlanService(service_slug=s, name=content[s]["name"]) for s in possible],
    )
