"""Journey planner (GA-048): plan, save, lock and unlock. Deterministic, no AI.

- The planner runs on the real service data (data/structured), where the facts are official.
- The API runs on the test fixtures (passport needs an NIC), checked against docs/openapi.yaml.
"""

import copy
import json
import shutil

import pytest

from app import journeys
from app.checklist import AnswerError
from app.load_services import DEFAULT_DIR, DataError, _prerequisite_loops, read
from app.schemas.catalogue import ServiceDoc
from app.schemas.journeys import PlanRequest
from tests.conftest import FIXTURES
from tests.contract import assert_matches_contract as check
from tests.test_applications import new_session

REAL = {s["_id"]: s for s in read(DEFAULT_DIR)[1]}


def plan(lang="en", **request):
    return journeys.plan(REAL, PlanRequest(**request), lang)


def order(p) -> list[str]:
    return [s.service_slug for s in p.steps]


ADULT_FIRST = {"passport": {"is_renewal": False, "age_group": "adult"}}


# ---------- the planner, on the real data ----------


def test_adult_without_documents_gets_birth_certificate_then_nic_then_passport():
    p = plan(goal="passport", answers=ADULT_FIRST)
    assert order(p) == ["birth-certificate", "nic", "passport"]
    steps = {s.service_slug: s for s in p.steps}
    assert steps["passport"].waits_for == ["nic", "birth-certificate"]
    assert steps["nic"].waits_for == ["birth-certificate"]
    assert [(n.service_slug, n.document_id) for n in steps["nic"].needed_for] == [
        ("passport", "nic")
    ]
    assert {p_.service_slug for p_ in p.prerequisites} == {"nic", "birth-certificate"}


def test_what_the_citizen_has_is_skipped():
    assert order(plan(goal="passport", answers=ADULT_FIRST, have=["birth-certificate"])) == [
        "nic",
        "passport",
    ]
    assert order(plan(goal="passport", answers=ADULT_FIRST, have=["nic", "birth-certificate"])) == [
        "passport"
    ]


def test_a_dependency_counts_only_when_the_checklist_requires_the_document():
    # Under 16: the official list has no NIC for the child (parents' documents instead).
    assert order(plan(goal="passport", answers={"passport": {"age_group": "under16"}})) == [
        "birth-certificate",
        "passport",
    ]
    # Heavy vehicles: the licence extends an existing one, no birth certificate.
    heavy = plan(goal="driving-licence", answers={"driving-licence": {"licence_type": "heavy"}})
    assert order(heavy) == ["birth-certificate", "nic", "driving-licence"]
    assert heavy.steps[-1].waits_for == ["nic"]


def test_police_clearance_needs_a_passport_first():
    p = plan(goal="police-clearance", have=["birth-certificate", "nic"])
    assert order(p) == ["passport", "police-clearance"]
    assert p.steps[0].needed_for[0].document_id == "passport"


def test_a_service_without_prerequisites_is_one_step():
    p = plan(goal="birth-certificate")
    assert order(p) == ["birth-certificate"] and p.prerequisites == [] and p.questions == []


def test_plan_is_in_the_citizens_language():
    p = plan(lang="ta", goal="passport", answers=ADULT_FIRST)
    assert p.steps[1].name == REAL["nic"]["content"]["ta"]["name"]
    nic_doc = next(d for d in REAL["passport"]["content"]["ta"]["documents"] if d["id"] == "nic")
    assert p.steps[1].needed_for[0].document_name == nic_doc["name"]


def test_an_open_question_is_asked_instead_of_guessing():
    """If a rule could require the document, depending on an unanswered question, the plan
    adds no step and returns that question."""
    services = copy.deepcopy(REAL)
    passport = services["passport"]
    for d in passport["content"]["en"]["documents"]:
        if d["id"] == "nic":
            d["required"] = False
    passport["rules"] = [{"when": {"age_group": "adult"}, "require_documents": ["nic"]}]
    open_ = journeys.plan(services, PlanRequest(goal="passport", have=["birth-certificate"]), "en")
    assert order(open_) == ["passport"]
    assert [(q.service_slug, q.id) for q in open_.questions] == [("passport", "age_group")]
    answered = journeys.plan(
        services,
        PlanRequest(
            goal="passport",
            answers={"passport": {"age_group": "adult"}},
            have=["birth-certificate"],
        ),
        "en",
    )
    assert order(answered) == ["nic", "passport"] and answered.questions == []


def test_invalid_requests_are_rejected_with_details():
    with pytest.raises(journeys.UnknownService):
        plan(goal="visa")
    with pytest.raises(AnswerError) as e:
        plan(goal="passport", answers={"passport": {"age_group": "old"}, "visa": {}}, have=["x"])
    fields = {d["field"] for d in e.value.details}
    assert fields == {"have", "answers", "answers.passport.age_group"}


# ---------- the data ----------


def test_every_prerequisite_is_a_real_document_of_its_service():
    for slug, s in REAL.items():
        docs = {d["id"] for d in s["content"]["en"]["documents"]}
        for p in s.get("prerequisites", []):
            assert p["document"] in docs and p["service"] in REAL, (slug, p)


def test_unknown_prerequisite_document_is_rejected():
    raw = json.loads((FIXTURES / "services" / "passport.json").read_text(encoding="utf-8"))
    raw["prerequisites"] = [{"document": "visa-letter", "service": "nic"}]
    with pytest.raises(ValueError, match="unknown document 'visa-letter'"):
        ServiceDoc.model_validate(raw)


def test_unknown_prerequisite_service_is_rejected(tmp_path):
    shutil.copytree(FIXTURES, tmp_path, dirs_exist_ok=True)
    path = tmp_path / "services" / "passport.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw["prerequisites"] = [{"document": "nic", "service": "visa"}]
    path.write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(DataError, match="prerequisite service 'visa'"):
        read(tmp_path)


def test_prerequisite_loops_are_rejected():
    raws = [
        {"_id": "a", "prerequisites": [{"document": "x", "service": "b"}]},
        {"_id": "b", "prerequisites": [{"document": "y", "service": "a"}]},
    ]
    assert _prerequisite_loops(raws) == ["prerequisites loop: a -> b -> a"]
    assert _prerequisite_loops([raws[0], {"_id": "b"}]) == []


# ---------- API (fixtures: the passport needs an NIC) ----------

PLAN = "/api/journeys/plan"
CREATE = "/api/journeys"
ADULT = {"passport": {"is_renewal": False, "age_group": "adult"}}


async def test_plan_endpoint(api):
    r = await api.post(PLAN, json={"goal": "passport", "answers": ADULT})
    body = check(r, PLAN, "post")
    assert r.status_code == 200
    assert [s["service_slug"] for s in body["steps"]] == ["nic", "passport"]
    assert body["steps"][1]["waits_for"] == ["nic"]


@pytest.mark.parametrize(
    ("body", "status"),
    [
        ({"goal": "visa"}, 404),
        ({"goal": "passport", "answers": {"passport": {"age_group": "old"}}}, 422),
        ({"goal": "passport", "have": ["visa"]}, 422),
        ({"goal": "passport", "extra": 1}, 422),
    ],
)
async def test_plan_endpoint_rejects_bad_requests(api, body, status):
    r = await api.post(PLAN, json=body)
    assert r.status_code == status
    check(r, PLAN, "post")


async def create_journey(api, auth, **extra) -> dict:
    r = await api.post(CREATE, headers=auth, json={"goal": "passport", "answers": ADULT, **extra})
    assert r.status_code == 201, r.text
    return check(r, CREATE, "post")


async def test_journey_needs_a_session(api):
    r = await api.post(CREATE, json={"goal": "passport"})
    assert r.status_code == 401


async def test_saved_journey_locks_the_passport_until_the_nic_is_completed(api):
    auth = await new_session(api)
    journey = await create_journey(api, auth, notify_email="me@example.com")
    nic, passport = journey["applications"]
    assert (nic["service_slug"], passport["service_slug"]) == ("nic", "passport")
    assert nic["journey_id"] == passport["journey_id"] == journey["id"]
    assert passport["depends_on"] == [nic["id"]] and nic["depends_on"] == []
    assert passport["answers"] == ADULT["passport"] and nic["answers"] == {}
    assert (nic["locked"], passport["locked"]) == (False, True)
    assert passport["waiting_for"] == ["nic"] and passport["notify_email"] == "me@example.com"

    url = f"/api/applications/{passport['id']}"
    # Locked: no ticks, no status change, no new answers. The reminder email can change.
    for change in (
        {"completed_documents": ["nic"]},
        {"status": "in_progress"},
        {"answers": {"is_renewal": True}},
    ):
        r = await api.patch(url, headers=auth, json=change)
        assert r.status_code == 409, change
        assert check(r, "/api/applications/{application_id}", "patch")["error"]["code"] == "locked"
    r = await api.patch(
        url, headers=auth, json={"notify_email": "new@example.com", "reminders_enabled": False}
    )
    assert r.status_code == 200 and r.json()["locked"] is True

    # Working on the NIC doesn't unlock it; receiving it (completed) does.
    nic_url = f"/api/applications/{nic['id']}"
    r = await api.patch(nic_url, headers=auth, json={"status": "submitted"})
    assert r.status_code == 200
    assert (await api.get(url, headers=auth)).json()["locked"] is True
    r = await api.patch(nic_url, headers=auth, json={"status": "completed"})
    assert r.status_code == 200

    r = await api.get(url, headers=auth)
    body = check(r, "/api/applications/{application_id}")
    assert body["locked"] is False and body["waiting_for"] == []
    r = await api.patch(url, headers=auth, json={"completed_documents": ["nic"]})
    assert r.status_code == 200 and r.json()["status"] == "in_progress"

    # Reopening the NIC locks the passport again.
    await api.patch(nic_url, headers=auth, json={"status": "in_progress"})
    assert (await api.get(url, headers=auth)).json()["locked"] is True


async def test_list_shows_locks(api):
    auth = await new_session(api)
    journey = await create_journey(api, auth)
    r = await api.get("/api/applications", headers=auth)
    items = {a["id"]: a for a in check(r, "/api/applications")["items"]}
    nic, passport = (items[a["id"]] for a in journey["applications"])
    assert (nic["locked"], passport["locked"]) == (False, True)


async def test_what_the_citizen_has_is_not_created(api):
    auth = await new_session(api)
    journey = await create_journey(api, auth, have=["nic"])
    [passport] = journey["applications"]
    assert passport["service_slug"] == "passport" and passport["locked"] is False


async def test_deleting_the_earlier_step_unlocks_the_next(api):
    """The citizen gave up tracking the NIC here: the passport no longer waits for it."""
    auth = await new_session(api)
    nic, passport = (await create_journey(api, auth))["applications"]
    assert (await api.delete(f"/api/applications/{nic['id']}", headers=auth)).status_code == 204
    r = await api.get(f"/api/applications/{passport['id']}", headers=auth)
    assert r.json()["locked"] is False


async def test_another_session_cant_see_or_unlock_a_journey(api):
    auth, other = await new_session(api), await new_session(api)
    nic, passport = (await create_journey(api, auth))["applications"]
    r = await api.patch(
        f"/api/applications/{nic['id']}", headers=other, json={"status": "completed"}
    )
    assert r.status_code == 404
    assert (await api.get(f"/api/applications/{passport['id']}", headers=auth)).json()["locked"]


async def test_standalone_applications_are_unchanged(api):
    auth = await new_session(api)
    r = await api.post("/api/applications", headers=auth, json={"service_slug": "passport"})
    body = check(r, "/api/applications", "post")
    assert body["journey_id"] is None and body["depends_on"] == [] and body["locked"] is False
