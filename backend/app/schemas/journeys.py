"""Journey planner models (GA-048): mirror docs/openapi.yaml."""

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.applications import EMAIL, Answers, Application
from app.schemas.catalogue import SLUG, Lang, QuestionDoc

SlugStr = str  # validated by the patterns below


class PlanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    goal: str = Field(pattern=SLUG, max_length=64)
    # Answers per service: {"passport": {"age_group": "adult"}, "nic": {...}}.
    answers: dict[str, Answers] = Field(default={}, max_length=10)
    # Services whose document the citizen already has, e.g. ["nic"] = "I have my NIC".
    have: list[str] = Field(default=[], max_length=10)


class JourneyCreate(PlanRequest):
    notify_email: str | None = Field(default=None, pattern=EMAIL, max_length=254)


class NeededFor(BaseModel):
    service_slug: str
    document_id: str
    document_name: str


class PlanStep(BaseModel):
    service_slug: str
    name: str
    waits_for: list[str]  # service slugs that must be completed first
    needed_for: list[NeededFor]  # what this service provides to later steps


class PlanQuestion(QuestionDoc):
    service_slug: str


class PlanService(BaseModel):
    service_slug: str
    name: str


class JourneyPlan(BaseModel):
    goal: str
    lang: Lang
    steps: list[PlanStep]  # in order: prerequisites first, the goal last
    # Unanswered questions that decide whether another service is needed.
    questions: list[PlanQuestion]
    # Services this journey may need, to ask "which do you already have?".
    prerequisites: list[PlanService]


class Journey(BaseModel):
    id: str
    goal: str
    applications: list[Application]  # in plan order
