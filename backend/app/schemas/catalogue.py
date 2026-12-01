"""Catalogue models (GA-014).

`*Doc` models validate what is stored in MongoDB (and what the GA-011 loader accepts).
The other models are API responses and mirror docs/openapi.yaml exactly.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl

Lang = Literal["en", "si", "ta"]
SLUG = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"
Slug = Field(pattern=SLUG, max_length=64)


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---------- stored documents ----------


class FeeDoc(_Strict):
    id: str = Slug
    amount: int = Field(ge=0)
    currency: Literal["LKR"] = "LKR"


class DocumentDoc(_Strict):
    id: str = Slug
    name: str
    description: str = ""
    required: bool = True


class StepDoc(_Strict):
    id: str = Slug
    title: str
    detail: str = ""


class OfficeDoc(_Strict):
    name: str
    address: str
    hours: str | None = None
    phone: str | None = None
    map_url: HttpUrl | None = None


class OptionDoc(_Strict):
    value: str
    label: str


class QuestionDoc(_Strict):
    id: str = Field(pattern=r"^[a-z0-9_]+$")
    text: str
    type: Literal["boolean", "choice"]
    options: list[OptionDoc] | None = None


class FormDoc(_Strict):
    id: str = Slug
    name: str
    url: HttpUrl | None = None


class ContentDoc(_Strict):
    """Everything a citizen reads, in one language."""

    name: str
    summary: str
    agency: str
    processing_time: str | None = None
    keywords: list[str] = []  # extra search words, e.g. "id card" for NIC
    fees: dict[str, str] = {}  # fee id -> label
    documents: list[DocumentDoc] = []
    steps: list[StepDoc] = []
    offices: list[OfficeDoc] = []
    questions: list[QuestionDoc] = []
    forms: list[FormDoc] = []


class ServiceDoc(_Strict):
    id: str = Field(alias="_id", pattern=SLUG, max_length=64)
    category: str = Slug
    source_url: HttpUrl
    last_verified: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    apply_online_url: HttpUrl | None = None
    related: list[str] = []
    fees: list[FeeDoc] = []
    rules: list[dict] = []  # checklist rules, used by GA-015
    content: dict[Lang, ContentDoc]

    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class CategoryDoc(_Strict):
    id: str = Field(alias="_id", pattern=SLUG)
    names: dict[Lang, str]

    model_config = ConfigDict(extra="forbid", populate_by_name=True)


# ---------- API responses (docs/openapi.yaml) ----------


class Category(BaseModel):
    slug: str
    name: str
    service_count: int


class CategoryList(BaseModel):
    items: list[Category]


class ServiceSummary(BaseModel):
    slug: str
    name: str
    summary: str
    agency: str
    category: str
    lang: Lang


class ServiceList(BaseModel):
    items: list[ServiceSummary]
    total: int
    limit: int
    offset: int


class Fee(BaseModel):
    label: str
    amount: int
    currency: str


class RequiredDocument(BaseModel):
    id: str
    name: str
    description: str | None = None
    required: bool


class Step(BaseModel):
    id: str
    order: int
    title: str
    detail: str | None = None


class Service(ServiceSummary):
    fees: list[Fee]
    documents: list[RequiredDocument]
    steps: list[Step]
    offices: list[OfficeDoc]
    questions: list[QuestionDoc]
    forms: list[FormDoc]
    source_url: str
    last_verified: str
    processing_time: str | None = None
    apply_online_url: str | None = None
    related: list[str] = []
