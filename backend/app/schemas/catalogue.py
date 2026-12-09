"""Catalogue models (GA-014).

`*Doc` models validate what is stored in MongoDB (and what the GA-011 loader accepts).
The other models are API responses and mirror docs/openapi.yaml exactly.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator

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
    notes: dict[str, str] = {}  # note id -> text, shown on matching checklists


class RuleDoc(_Strict):
    """A checklist rule (GA-015): when every condition matches the citizen's answers, apply it.

    Example: {"when": {"is_renewal": true}, "require_documents": ["old-passport"]}
    A condition value may be a list, meaning "any of these".
    """

    when: dict[str, bool | str | list[str]] = Field(min_length=1)
    require_documents: list[str] = []
    exclude_documents: list[str] = []
    exclude_steps: list[str] = []
    notes: list[str] = []


class PrerequisiteDoc(_Strict):
    """One of this service's documents comes from another service (journey planner, GA-048).

    Example (passport): {"document": "nic", "service": "nic"}: the passport needs your NIC,
    which you get from the NIC service. It only counts when the citizen's checklist requires
    that document and they don't have it yet.
    """

    document: str = Slug
    service: str = Slug


class ServiceDoc(_Strict):
    id: str = Field(alias="_id", pattern=SLUG, max_length=64)
    category: str = Slug
    source_url: HttpUrl
    last_verified: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    apply_online_url: HttpUrl | None = None
    related: list[str] = []
    fees: list[FeeDoc] = []
    rules: list[RuleDoc] = []  # checklist rules (GA-015)
    prerequisites: list[PrerequisiteDoc] = []  # documents another service provides (GA-048)
    content: dict[Lang, ContentDoc]

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    @model_validator(mode="after")
    def _rules_reference_real_ids(self):
        """Catch typos in rules at load time instead of silently ignoring them."""
        if "en" not in self.content:
            raise ValueError("content.en is required")
        en = self.content["en"]
        docs = {d.id for d in en.documents}
        steps = {s.id for s in en.steps}
        questions = {q.id: q for q in en.questions}
        problems = []
        for i, rule in enumerate(self.rules):
            for qid, expected in rule.when.items():
                q = questions.get(qid)
                values = expected if isinstance(expected, list) else [expected]
                if q is None:
                    problems.append(f"rules[{i}]: unknown question '{qid}'")
                elif q.type == "boolean" and not all(isinstance(v, bool) for v in values):
                    problems.append(f"rules[{i}]: '{qid}' is a yes/no question, use true/false")
                elif q.type == "choice":
                    allowed = {o.value for o in q.options or []}
                    problems += [
                        f"rules[{i}]: '{v}' is not an option of '{qid}'"
                        for v in values
                        if v not in allowed
                    ]
            for field, known in (
                ("require_documents", docs),
                ("exclude_documents", docs),
                ("exclude_steps", steps),
                ("notes", set(en.notes)),
            ):
                problems += [
                    f"rules[{i}].{field}: unknown id '{x}'"
                    for x in getattr(rule, field)
                    if x not in known
                ]
        for i, p in enumerate(self.prerequisites):
            if p.document not in docs:
                problems.append(f"prerequisites[{i}]: unknown document '{p.document}'")
            if p.service == self.id:
                problems.append(f"prerequisites[{i}]: a service can't depend on itself")
        problems += _translation_problems(self.content)
        if problems:
            raise ValueError("; ".join(problems))
        return self


def _translation_problems(content: dict[str, ContentDoc]) -> list[str]:
    """A translation must use the same ids as English, or checklists break in that language.

    Lists replace the English list as a whole, so they need exactly the same ids. Labels (fees,
    notes) fall back to English one id at a time, so a translation may cover only some of them.
    Sections left out (or empty) fall back to English.
    """
    en, problems = content["en"], []
    for lang, c in content.items():
        if lang == "en":
            continue
        for section in ("documents", "steps", "questions", "forms"):
            items = getattr(c, section)
            if items and {i.id for i in items} != {i.id for i in getattr(en, section)}:
                problems.append(f"content.{lang}.{section}: ids differ from English")
        for section in ("notes", "fees"):
            unknown = set(getattr(c, section)) - set(getattr(en, section))
            if unknown:
                problems.append(f"content.{lang}.{section}: unknown ids {sorted(unknown)}")
        en_options = {q.id: {o.value for o in q.options or []} for q in en.questions}
        for q in c.questions:
            if q.id in en_options and {o.value for o in q.options or []} != en_options[q.id]:
                problems.append(f"content.{lang}.questions.{q.id}: option values differ")
    return problems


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


class ChecklistRequest(_Strict):
    answers: dict[str, bool | str]


class Checklist(BaseModel):
    service_slug: str
    lang: Lang
    documents: list[RequiredDocument]
    steps: list[Step]
    notes: list[str] = []
    source_url: str
    # Unanswered questions that still change this checklist, in the service's order. A follow-up
    # question (e.g. "parents have passports?") only appears once the answer it depends on
    # makes it matter. Empty = the checklist is fully personal.
    open_questions: list[str] = []
