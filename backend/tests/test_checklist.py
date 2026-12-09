"""Personalised checklist tests (GA-015).

Sample rules are in tests/fixtures/services/passport.json.
"""

import json

import pytest
from pydantic import ValidationError

from app.schemas.catalogue import ServiceDoc
from tests.conftest import FIXTURES
from tests.contract import assert_matches_contract

PATH = "/api/services/{slug}/checklist"


async def checklist(api, answers: dict, slug: str = "passport", **params) -> dict:
    r = await api.post(f"/api/services/{slug}/checklist", json={"answers": answers}, params=params)
    assert r.status_code == 200, r.text
    return assert_matches_contract(r, PATH, "post")


def docs(body: dict) -> dict[str, bool]:
    return {d["id"]: d["required"] for d in body["documents"]}


def step_ids(body: dict) -> list[str]:
    return [s["id"] for s in body["steps"]]


async def test_adult_renewing(api):
    body = await checklist(api, {"is_renewal": True, "age_group": "adult"})
    assert docs(body) == {
        "nic": True,
        "birth-cert": True,
        "old-passport": True,  # required because renewing
        "marriage-cert": False,  # no rule mentions it: stays optional
    }  # parent-nic hidden: the under-16 rule is ruled out
    assert step_ids(body) == ["photo", "fill-form", "visit-office"]  # no parent consent
    assert [s["order"] for s in body["steps"]] == [1, 2, 3]
    assert body["notes"] == ["Renewals can use the one-day service."]


async def test_child_first_passport(api):
    body = await checklist(api, {"is_renewal": False, "age_group": "under16"})
    assert docs(body) == {
        "birth-cert": True,
        "parent-nic": True,  # required for under 16
        "marriage-cert": False,
    }  # nic excluded for children; old-passport hidden (not renewing)
    assert step_ids(body) == ["photo", "parent-consent", "fill-form", "visit-office"]
    assert body["notes"] == []


async def test_unanswered_questions_keep_documents_as_optional(api):
    body = await checklist(api, {})
    assert docs(body) == {
        "nic": True,
        "birth-cert": True,
        "old-passport": False,  # may be needed: depends on is_renewal
        "parent-nic": False,  # may be needed: depends on age_group
        "marriage-cert": False,
    }
    assert len(body["steps"]) == 4


async def test_step_ids_stay_stable_when_order_changes(api):
    """GA-009 review bug: ticks must follow the step, not its position."""
    detail = (await api.get("/api/services/passport")).json()
    personal = await checklist(api, {"age_group": "adult"})
    order = lambda body: {s["id"]: s["order"] for s in body["steps"]}  # noqa: E731
    assert order(detail)["visit-office"] == 4
    assert order(personal)["visit-office"] == 3  # renumbered...
    assert set(order(personal)) <= set(order(detail))  # ...but the same ids


async def test_sinhala_checklist_falls_back_per_section(api):
    body = await checklist(api, {"is_renewal": True}, lang="si")
    assert body["lang"] == "si"
    assert body["notes"] == ["SI-one-day"]  # translated note
    assert "nic" in docs(body)  # Sinhala documents not translated yet: English shown


async def test_service_without_questions(api):
    body = await checklist(api, {}, slug="nic")
    assert body["documents"] == [] and body["steps"] == []


@pytest.mark.parametrize(
    ("answers", "field"),
    [
        ({"is_renewal": "yes"}, "is_renewal"),  # must be true/false
        ({"age_group": "teen"}, "age_group"),  # not an option
        ({"favourite_colour": "blue"}, "favourite_colour"),  # unknown question
    ],
)
async def test_invalid_answers(api, answers, field):
    r = await api.post("/api/services/passport/checklist", json={"answers": answers})
    assert r.status_code == 422
    body = assert_matches_contract(r, PATH, "post")
    assert body["error"]["details"][0]["field"] == field


async def test_unknown_service(api):
    r = await api.post("/api/services/visa/checklist", json={"answers": {}})
    assert r.status_code == 404
    assert_matches_contract(r, PATH, "post")


# ---------- rules are checked when data is loaded ----------


def passport() -> dict:
    return json.loads((FIXTURES / "services" / "passport.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    ("rule", "problem"),
    [
        ({"when": {"is_renewl": True}, "require_documents": ["nic"]}, "unknown question"),
        ({"when": {"is_renewal": "yes"}}, "true/false"),
        ({"when": {"age_group": "teen"}}, "not an option"),
        ({"when": {"is_renewal": True}, "require_documents": ["old-pasport"]}, "unknown id"),
        ({"when": {"is_renewal": True}, "exclude_steps": ["nope"]}, "unknown id"),
        ({"when": {"is_renewal": True}, "notes": ["nope"]}, "unknown id"),
        ({"when": {}}, "at least 1"),
    ],
)
def test_rule_typos_are_rejected_at_load_time(rule, problem):
    data = passport()
    data["rules"].append(rule)
    with pytest.raises(ValidationError, match=problem):
        ServiceDoc.model_validate(data)


def test_fixture_rules_are_valid():
    ServiceDoc.model_validate(passport())


def test_translation_with_a_wrong_id_is_rejected():
    """Checklists match items by id: a translated list with other ids would break that language."""
    data = passport()
    si = {k: v for k, v in data["content"]["en"].items()}
    si["documents"] = [{**d, "name": "x"} for d in si["documents"]]
    data["content"]["si"] = si
    ServiceDoc.model_validate(data)  # same ids: fine

    si["documents"][0] = {**si["documents"][0], "id": "renamed"}
    with pytest.raises(ValidationError, match="content.si.documents: ids differ"):
        ServiceDoc.model_validate(data)


def test_translated_options_must_keep_their_values():
    data = passport()
    en_q = data["content"]["en"]["questions"]
    choice = next(q for q in en_q if q["type"] == "choice")
    bad = {**choice, "options": [{"value": "x", "label": "x"}] + choice["options"][1:]}
    data["content"]["ta"] = {
        **data["content"]["en"],
        "questions": [bad if q is choice else q for q in en_q],
    }
    with pytest.raises(ValidationError, match="option values differ"):
        ServiceDoc.model_validate(data)


def test_open_questions_ask_follow_ups_only_when_they_matter():
    """Chat buttons (and the service page) ask only what can still change the checklist."""
    from app.checklist import open_questions

    doc = {
        "rules": [
            {"when": {"is_renewal": True}},
            {"when": {"age_group": "under16"}},
            {"when": {"age_group": "under16", "parents_have_passports": False}},
        ],
        "content": {
            "en": {
                "questions": [
                    {"id": "is_renewal"},
                    {"id": "age_group"},
                    {"id": "parents_have_passports"},
                ]
            }
        },
    }
    assert open_questions(doc, {}) == ["is_renewal", "age_group"]
    assert open_questions(doc, {"age_group": "adult"}) == ["is_renewal"]
    assert open_questions(doc, {"age_group": "under16"}) == ["is_renewal", "parents_have_passports"]
    answered = {"is_renewal": False, "age_group": "under16", "parents_have_passports": True}
    assert open_questions(doc, answered) == []
