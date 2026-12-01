"""Sessions (GA-016), saved journeys (GA-017), reminders (GA-046), automation (GA-047).

Each test starts its own session, so tests sharing the module database never see each other's data.
Every response is checked against docs/openapi.yaml.
"""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import SecretStr

from app.config import settings
from tests.contract import assert_matches_contract as check

AUTOMATION_KEY = "test-automation-key"


async def new_session(api) -> dict:
    r = await api.post("/api/sessions")
    body = check(r, "/api/sessions", "post")
    assert r.status_code == 201 and body["token"].startswith("gas_")
    return {"Authorization": f"Bearer {body['token']}"}


async def new_application(api, auth, **extra) -> dict:
    r = await api.post(
        "/api/applications", headers=auth, json={"service_slug": "passport", **extra}
    )
    assert r.status_code == 201, r.text
    return check(r, "/api/applications", "post")


@pytest.fixture
def automation(monkeypatch):
    monkeypatch.setattr(settings, "automation_key", SecretStr(AUTOMATION_KEY))
    return {"X-Automation-Key": AUTOMATION_KEY}


# ---------- sessions ----------


async def test_token_is_never_stored_in_plain_text(api, seeded_db):
    r = await api.post("/api/sessions")
    token = r.json()["token"]
    assert await seeded_db.sessions.count_documents({"token_hash": token}) == 0
    assert await seeded_db.sessions.find_one({"token_hash": {"$regex": "^gas_"}}) is None


@pytest.mark.parametrize(
    "headers",
    [{}, {"Authorization": "Bearer gas_not-a-real-token"}, {"Authorization": "Basic abc"}],
)
async def test_applications_need_a_valid_session(api, headers):
    r = await api.get("/api/applications", headers=headers)
    assert r.status_code == 401
    assert check(r, "/api/applications")["error"]["code"] == "unauthorized"


async def test_expired_session_is_rejected(api, seeded_db):
    auth = await new_session(api)
    await seeded_db.sessions.update_many(
        {}, {"$set": {"expires_at": datetime.now(UTC) - timedelta(seconds=1)}}
    )
    r = await api.get("/api/applications", headers=auth)
    assert r.status_code == 401


# ---------- applications ----------


async def test_save_and_resume_a_journey(api):
    auth = await new_session(api)
    created = await new_application(api, auth, answers={"is_renewal": True})
    assert created["status"] == "not_started" and created["reminders"] == []

    # Tick a document and a step by id; the first tick starts the journey.
    r = await api.patch(
        f"/api/applications/{created['id']}",
        headers=auth,
        json={"completed_documents": ["nic"], "completed_steps": ["photo", "photo"]},
    )
    updated = check(r, "/api/applications/{application_id}", "patch")
    assert updated["completed_steps"] == ["photo"]  # duplicates dropped
    assert updated["status"] == "in_progress"

    # Come back later: it's all still there.
    r = await api.get(f"/api/applications/{created['id']}", headers=auth)
    assert check(r, "/api/applications/{application_id}")["completed_documents"] == ["nic"]
    r = await api.get("/api/applications", headers=auth)
    assert [a["id"] for a in check(r, "/api/applications")["items"]] == [created["id"]]


@pytest.mark.parametrize(
    "body",
    [
        {"completed_steps": ["not-a-step"]},  # unknown id
        {"completed_steps": [1]},  # positions are not ids
        {"status": "approved"},  # unknown status
        {},  # nothing to update
        {"service_slug": "nic"},  # can't change service
    ],
)
async def test_invalid_updates_are_rejected(api, body):
    auth = await new_session(api)
    app_id = (await new_application(api, auth))["id"]
    r = await api.patch(f"/api/applications/{app_id}", headers=auth, json=body)
    assert r.status_code == 422, r.text
    check(r, "/api/applications/{application_id}", "patch")


async def test_unknown_service_is_404(api):
    auth = await new_session(api)
    r = await api.post("/api/applications", headers=auth, json={"service_slug": "visa"})
    assert r.status_code == 404
    check(r, "/api/applications", "post")


async def test_other_sessions_cannot_see_my_application(api):
    mine, theirs = await new_session(api), await new_session(api)
    app_id = (await new_application(api, mine))["id"]
    for method in ("get", "delete"):
        r = await api.request(method, f"/api/applications/{app_id}", headers=theirs)
        assert r.status_code == 404  # indistinguishable from "doesn't exist"
    r = await api.patch(f"/api/applications/{app_id}", headers=theirs, json={"status": "completed"})
    assert r.status_code == 404
    assert (await api.get("/api/applications", headers=theirs)).json()["items"] == []


async def test_delete_application(api):
    auth = await new_session(api)
    app_id = (await new_application(api, auth))["id"]
    r = await api.delete(f"/api/applications/{app_id}", headers=auth)
    assert r.status_code == 204
    check(r, "/api/applications/{application_id}", "delete")
    assert (await api.get(f"/api/applications/{app_id}", headers=auth)).status_code == 404


async def test_email_can_be_removed(api):
    auth = await new_session(api)
    app = await new_application(api, auth, notify_email="citizen@example.com")
    r = await api.patch(f"/api/applications/{app['id']}", headers=auth, json={"notify_email": None})
    assert check(r, "/api/applications/{application_id}", "patch")["notify_email"] is None
    r = await api.post(
        "/api/applications", headers=auth, json={"service_slug": "passport", "notify_email": "x"}
    )
    assert r.status_code == 422


# ---------- reminders + automation ----------


async def test_reminder_lifecycle_with_automation(api, automation):
    auth = await new_session(api)
    app = await new_application(api, auth, notify_email="citizen@example.com")
    path = f"/api/applications/{app['id']}/reminders"
    past = (datetime.now(UTC) - timedelta(minutes=1)).isoformat()
    future = (datetime.now(UTC) + timedelta(days=3)).isoformat()

    r = await api.post(path, headers=auth, json={"kind": "appointment", "title": "Office visit",
                                                 "due_at": past})  # fmt: skip
    due = check(r, "/api/applications/{application_id}/reminders", "post")
    r = await api.post(path, headers=auth, json={"kind": "custom", "title": "Later",
                                                 "due_at": future})  # fmt: skip
    assert r.status_code == 201

    # n8n asks what's due: only the past one, with what the email needs.
    r = await api.get("/api/automation/reminders/due", headers=automation)
    items = [i for i in check(r, "/api/automation/reminders/due")["items"]
             if i["application_id"] == app["id"]]  # fmt: skip
    assert [i["reminder_id"] for i in items] == [due["id"]]
    assert items[0]["email"] == "citizen@example.com"
    assert items[0]["pending_steps"][0] == "Get a photo from an approved studio"

    # n8n marks it sent; it is never emailed twice.
    sent = f"/api/automation/reminders/{due['id']}/sent"
    r = await api.post(sent, headers=automation)
    assert r.status_code == 204
    check(r, "/api/automation/reminders/{reminder_id}/sent", "post")
    assert (await api.post(sent, headers=automation)).status_code == 404
    r = await api.get("/api/automation/reminders/due", headers=automation)
    assert all(i["reminder_id"] != due["id"] for i in r.json()["items"])

    # The citizen can cancel a reminder.
    r = await api.delete(f"{path}/{due['id']}", headers=auth)
    assert r.status_code == 204
    r = await api.get(f"/api/applications/{app['id']}", headers=auth)
    assert [x["title"] for x in r.json()["reminders"]] == ["Later"]


async def test_no_email_means_no_reminder_emails(api, automation):
    auth = await new_session(api)
    app = await new_application(api, auth)  # no notify_email
    past = (datetime.now(UTC) - timedelta(minutes=1)).isoformat()
    await api.post(f"/api/applications/{app['id']}/reminders", headers=auth,
                   json={"kind": "custom", "title": "x", "due_at": past})  # fmt: skip
    r = await api.get("/api/automation/reminders/due", headers=automation)
    assert all(i["application_id"] != app["id"] for i in r.json()["items"])


async def test_reminder_needs_timezone(api):
    auth = await new_session(api)
    app = await new_application(api, auth)
    no_timezone = {"kind": "custom", "title": "x", "due_at": "2026-12-05T09:00:00"}
    r = await api.post(f"/api/applications/{app['id']}/reminders", headers=auth, json=no_timezone)
    assert r.status_code == 422


@pytest.mark.parametrize("key", [None, "wrong-key"])
async def test_automation_needs_the_key(api, automation, key):
    headers = {"X-Automation-Key": key} if key else {}
    r = await api.get("/api/automation/reminders/due", headers=headers)
    assert r.status_code == 401
    check(r, "/api/automation/reminders/due")


async def test_automation_is_disabled_without_a_configured_key(api, monkeypatch):
    monkeypatch.setattr(settings, "automation_key", SecretStr(""))
    r = await api.get("/api/automation/reminders/due", headers={"X-Automation-Key": ""})
    assert r.status_code == 401


async def test_unknown_reminder_is_404(api):
    auth = await new_session(api)
    app = await new_application(api, auth)
    r = await api.delete(f"/api/applications/{app['id']}/reminders/{uuid.uuid4()}", headers=auth)
    assert r.status_code == 404
