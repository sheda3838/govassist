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


def _ids(rule_list: list[dict], field: str) -> set[str]:
    return {x for rule in rule_list for x in rule.get(field, [])}


def document_states(doc: dict, answers: Answers) -> dict[str, str]:
    """Each document's state for these answers (answers must be valid):

    - "required": applies;
    - "maybe": a rule could require it, but depends on a question not answered yet;
    - "optional": shown as optional, no rule requires it;
    - "hidden": excluded, or every rule that could require it is ruled out.
    """
    rules = doc.get("rules", [])
    results = [(rule, match(rule, answers)) for rule in rules]
    applied = [rule for rule, m in results if m is Match.YES]
    possible = [rule for rule, m in results if m is Match.UNKNOWN]
    required_now = _ids(applied, "require_documents")
    maybe = _ids(possible, "require_documents")
    mentioned = _ids(rules, "require_documents")
    excluded = _ids(applied, "exclude_documents")

    states = {}
    for d in doc["content"]["en"].get("documents", []):
        if d["id"] in excluded:
            states[d["id"]] = "hidden"
        elif d.get("required", True) or d["id"] in required_now:
            states[d["id"]] = "required"
        elif d["id"] in maybe:
            states[d["id"]] = "maybe"
        elif d["id"] not in mentioned:
            states[d["id"]] = "optional"
        else:
            states[d["id"]] = "hidden"  # every rule that could require it is ruled out
    return states


def deciding_questions(doc: dict, answers: Answers, document_id: str) -> list[str]:
    """Unanswered question ids that decide whether a "maybe" document is required."""
    found = []
    for rule in doc.get("rules", []):
        if document_id in rule.get("require_documents", []) and match(rule, answers) is (
            Match.UNKNOWN
        ):
            found += [q for q in rule["when"] if q not in answers]
    return list(dict.fromkeys(found))


def open_questions(doc: dict, answers: Answers) -> list[str]:
    """Unanswered questions that can still change the checklist.

    A question matters if some rule uses it and every other condition of that rule is already
    answered and true. So "Do the parents have passports?" (a rule with age_group: under16) only
    appears once the age group is "under16", not before and not for an adult.
    """
    found = set()
    for rule in doc.get("rules", []):
        for qid in rule["when"]:
            if qid in answers:
                continue
            others = {k: v for k, v in rule["when"].items() if k != qid}
            if match({"when": others}, answers) is Match.YES:
                found.add(qid)
    return [q["id"] for q in doc["content"]["en"].get("questions", []) if q["id"] in found]


def build(doc: dict, answers: Answers, lang: Lang) -> Checklist:
    validate_answers(doc, answers)
    content, used = localise(doc, lang)
    rules = doc.get("rules", [])
    applied = [rule for rule in rules if match(rule, answers) is Match.YES]
    states = document_states(doc, answers)
    excluded_steps = _ids(applied, "exclude_steps")

    documents = [
        RequiredDocument(**{**d, "required": states[d["id"]] == "required"})
        for d in content.get("documents", [])
        if states.get(d["id"], "hidden") != "hidden"
    ]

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
        open_questions=open_questions(doc, answers),
    )
