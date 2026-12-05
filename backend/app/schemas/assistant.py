"""Assistant request/response models, mirroring docs/openapi.yaml."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.catalogue import SLUG, Lang, OfficeDoc
from app.schemas.journeys import PlanRequest


class ChatTurn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class AssistantQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=1, max_length=1000)
    lang: Lang = "en"
    service_slug: str | None = Field(default=None, pattern=SLUG, max_length=64)
    history: list[ChatTurn] = Field(default=[], max_length=10)


class Citation(BaseModel):
    title: str
    url: str
    service_slug: str | None = None
    snippet: str | None = None


Office = OfficeDoc


class ChecklistOffer(BaseModel):
    """A service's personalising questions to show as buttons under an answer, with the answers
    the citizen already gave in the chat. The website asks the questions that are still open
    (Checklist.open_questions) and builds the checklist itself, without another model call."""

    service_slug: str
    answers: dict[str, bool | str] = {}


class AssistantAnswer(BaseModel):
    answer: str
    lang: Lang
    fallback: bool
    citations: list[Citation]
    suggested_questions: list[str] | None = Field(default=None, max_length=3)
    contact: Office | None = None
    # A journey of several services the answer explains (GA-048), from the planner (not the
    # model's words): the chat offers to save it with POST /api/journeys.
    journey: PlanRequest | None = None
    # The service's questions to answer with buttons (set by the offer_checklist tool).
    personalise: ChecklistOffer | None = None
