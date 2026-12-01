"""Personalised checklist engine (GA-015).

Given a service and the citizen's answers, return exactly the documents and steps that apply.
Rules live in the service data (`rules`, see docs/data-model.md), so changing requirements
never needs a code change.

How documents are decided:
- `required: true` documents always apply (unless a matching rule excludes them).
- `required: false` documents are conditional:
    - a matching rule requires it        -> shown as required
    - a rule could require it, but the citizen hasn't answered that question yet
                                         -> shown as optional ("may be needed")
    - every rule that mentions it is ruled out by the answers -> hidden
    - no rule mentions it                -> shown as optional
"""

from enum import Enum

from app.catalogue import localise
from app.schemas.catalogue import Checklist, Lang, RequiredDocument, Step

Answers = dict[str, bool | str]


class Match(Enum):
    YES = "yes"
    NO = "no"
    UNKNOWN = "unknown"  # depends on a question that hasn't been answered


class AnswerError(ValueError):
    def __init__(self, details: list[dict]):
        super().__init__("; ".join(d["message"] for d in details))
        self.details = details


def validate_answers(doc: dict, answers: Answers) -> None:
    """Answers must use real question ids and valid values (yes/no or one of the options)."""
    questions = {q["id"]: q for q in doc["content"]["en"].get("questions", [])}
    details = []
    for qid, value in answers.items():
        q = questions.get(qid)
        if q is None:
            details.append({"field": qid, "message": f"Unknown question '{qid}'."})
        elif q["type"] == "boolean" and not isinstance(value, bool):
            details.append({"field": qid, "message": "Answer must be true or false."})
        elif q["type"] == "choice":
            allowed = [o["value"] for o in q.get("options", [])]
            if value not in allowed:
                details.append({"field": qid, "message": f"Answer must be one of {allowed}."})
    if details:
        raise AnswerError(details)


def match(rule: dict, answers: Answers) -> Match:
    unknown = False
    for qid, expected in rule["when"].items():
        if qid not in answers:
            unknown = True
            continue
        options = expected if isinstance(expected, list) else [expected]
        if answers[qid] not in options:
            return Match.NO
    return Match.UNKNOWN if unknown else Match.YES


def build(doc: dict, answers: Answers, lang: Lang) -> Checklist:
    validate_answers(doc, answers)
    content, used = localise(doc, lang)
    rules = doc.get("rules", [])
    results = [(rule, match(rule, answers)) for rule in rules]
    applied = [rule for rule, m in results if m is Match.YES]
    possible = [rule for rule, m in results if m is Match.UNKNOWN]

    def ids(rule_list: list[dict], field: str) -> set[str]:
        return {x for rule in rule_list for x in rule.get(field, [])}

    required_now = ids(applied, "require_documents")
    maybe = ids(possible, "require_documents")
    mentioned = ids(rules, "require_documents")
    excluded_docs = ids(applied, "exclude_documents")
    excluded_steps = ids(applied, "exclude_steps")

    documents = []
    for d in content.get("documents", []):
        if d["id"] in excluded_docs:
            continue
        if d.get("required", True) or d["id"] in required_now:
            documents.append(RequiredDocument(**{**d, "required": True}))
        elif d["id"] in maybe or d["id"] not in mentioned:
            documents.append(RequiredDocument(**{**d, "required": False}))
        # else: every rule that could require it is ruled out -> not shown

    kept_steps = [s for s in content.get("steps", []) if s["id"] not in excluded_steps]
    # `order` is the position in this personalised list; `id` stays stable for ticking.
    steps = [Step(order=i, **s) for i, s in enumerate(kept_steps, start=1)]

    note_text = {**doc["content"]["en"].get("notes", {}), **content.get("notes", {})}
    note_ids = list(dict.fromkeys(n for rule in applied for n in rule.get("notes", [])))

    return Checklist(
        service_slug=doc["_id"],
        lang=used,
        documents=documents,
        steps=steps,
        notes=[note_text[n] for n in note_ids if n in note_text],
        source_url=doc["source_url"],
    )
