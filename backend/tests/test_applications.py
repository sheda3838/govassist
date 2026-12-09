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


# ---------- reminders + automation (GA-046, GA-047) ----------

CLAIM = "/api/automation/reminders/claim"


def past(minutes: int = 1) -> str:
    return (datetime.now(UTC) - timedelta(minutes=minutes)).isoformat()


async def add_reminder(api, auth, app_id, **extra) -> dict:
    body = {"kind": "custom", "title": "Office visit", "due_at": past(), **extra}
    r = await api.post(f"/api/applications/{app_id}/reminders", headers=auth, json=body)
    assert r.status_code == 201, r.text
    return check(r, "/api/applications/{application_id}/reminders", "post")


async def claim(api, automation) -> dict[str, dict]:
    """Claimed emails by reminder id (other tests' reminders may be claimed too)."""
    r = await api.post(CLAIM, headers=automation)
    assert r.status_code == 200
    return {i["reminder_id"]: i for i in check(r, CLAIM, "post")["items"]}


async def reminder_of(api, auth, app_id, reminder_id) -> dict:
    r = await api.get(f"/api/applications/{app_id}", headers=auth)
    return next(x for x in r.json()["reminders"] if x["id"] == reminder_id)


async def test_reminder_lifecycle_with_automation(api, automation):
    auth = await new_session(api)
    app = await new_application(api, auth, notify_email="citizen@example.com")
    due = await add_reminder(api, auth, app["id"], title="Passport office appointment")
    later = await add_reminder(
        api,
        auth,
        app["id"],
        title="Later",
        due_at=(datetime.now(UTC) + timedelta(days=3)).isoformat(),
    )
    assert due["lang"] == "en" and due["timezone"] == "Asia/Colombo"

    # n8n claims: only the due one, with the email already written. Nothing else is sent to n8n.
    items = await claim(api, automation)
    assert due["id"] in items and later["id"] not in items
    email = items[due["id"]]
    assert set(email) == {"reminder_id", "to", "subject", "text", "html"}
    assert email["to"] == "citizen@example.com"
    assert email["subject"] == "GovAssist reminder: Passport office appointment"
    assert "Get a photo from an approved studio" in email["text"]  # next pending step
    assert "(Asia/Colombo)" in email["text"]
    # The HTML version says the same, links back to the journey, and escapes what citizens typed.
    journey = f"/journeys/{app['id']}"
    assert journey in email["text"] and journey in email["html"]
    assert "Get a photo from an approved studio" in email["html"]
    assert "Passport office appointment" in email["html"]

    # Claimed: an overlapping run doesn't get it again.
    assert due["id"] not in await claim(api, automation)

    # n8n reports it sent: it is never emailed twice.
    sent = f"/api/automation/reminders/{due['id']}/sent"
    r = await api.post(sent, headers=automation)
    assert r.status_code == 204
    check(r, "/api/automation/reminders/{reminder_id}/sent", "post")
    assert (await api.post(sent, headers=automation)).status_code == 404
    assert due["id"] not in await claim(api, automation)
    stored = await reminder_of(api, auth, app["id"], due["id"])
    assert stored["status"] == "sent" and stored["sent_at"]

    # The citizen can cancel a reminder.
    r = await api.delete(f"/api/applications/{app['id']}/reminders/{later['id']}", headers=auth)
    assert r.status_code == 204


async def test_reminder_email_in_the_citizens_language_and_time_zone(api, automation):
    auth = await new_session(api)
    app = await new_application(api, auth, notify_email="citizen@example.com")
    when = datetime(2026, 12, 4, 3, 30, tzinfo=UTC)  # 09:00 in Colombo
    reminder = await add_reminder(
        api, auth, app["id"], due_at=when.isoformat(), lang="si", timezone="Asia/Colombo"
    )
    email = (await claim(api, automation))[reminder["id"]]
    assert email["subject"].startswith("GovAssist සිහිකැඳවීම")
    assert "2026-12-04 09:00 (Asia/Colombo)" in email["text"]
    assert "SI-NAME passport" in email["text"]  # the fixture's Sinhala service name
    assert '<html lang="si">' in email["html"] and "SI-NAME passport" in email["html"]


async def test_reminder_email_html_escapes_the_title(api, automation):
    auth = await new_session(api)
    app = await new_application(api, auth, notify_email="citizen@example.com")
    reminder = await add_reminder(api, auth, app["id"], title="<b>Visit</b> & pay")
    email = (await claim(api, automation))[reminder["id"]]
    assert "&lt;b&gt;Visit&lt;/b&gt; &amp; pay" in email["html"]
    assert "<b>Visit</b>" not in email["html"]


async def test_unknown_time_zone_is_rejected(api):
    auth = await new_session(api)
    app = await new_application(api, auth)
    r = await api.post(
        f"/api/applications/{app['id']}/reminders",
        headers=auth,
        json={"kind": "custom", "title": "x", "due_at": past(), "timezone": "Mars/Base"},
    )
    assert r.status_code == 422


@pytest.mark.parametrize(
    ("setup", "reason"),
    [
        ({}, "no_email"),
        ({"notify_email": "c@example.com", "reminders_enabled": False}, "reminders_off"),
        ({"notify_email": "c@example.com", "status": "completed"}, "step_completed"),
    ],
)
async def test_irrelevant_reminder_is_skipped_not_sent(api, automation, setup, reason):
    auth = await new_session(api)
    app = await new_application(api, auth)
    if setup:
        r = await api.patch(f"/api/applications/{app['id']}", headers=auth, json=setup)
        assert r.status_code == 200, r.text
    reminder = await add_reminder(api, auth, app["id"])
    assert reminder["id"] not in await claim(api, automation)
    stored = await reminder_of(api, auth, app["id"], reminder["id"])
    assert (stored["status"], stored["skip_reason"]) == ("skipped", reason)
    assert reminder["id"] not in await claim(api, automation)  # decided once, never fires late


async def test_locked_journey_step_gets_no_reminder_unlocked_one_does(api, automation):
    """Locks come from the backend's own calculation: n8n never decides prerequisites."""
    auth = await new_session(api)
    r = await api.post(
        "/api/journeys",
        headers=auth,
        json={
            "goal": "passport",
            "answers": {"passport": {"is_renewal": False, "age_group": "adult"}},
            "notify_email": "c@example.com",
        },
    )
    nic, passport = r.json()["applications"]
    assert passport["locked"] is True
    on_nic = await add_reminder(api, auth, nic["id"])
    on_passport = await add_reminder(api, auth, passport["id"])
    items = await claim(api, automation)
    assert on_nic["id"] in items and on_passport["id"] not in items
    stored = await reminder_of(api, auth, passport["id"], on_passport["id"])
    assert stored["skip_reason"] == "step_locked"


async def test_reminders_can_be_switched_off_and_on(api):
    auth = await new_session(api)
    app = await new_application(api, auth, notify_email="c@example.com")
    assert app["reminders_enabled"] is True
    url = f"/api/applications/{app['id']}"
    r = await api.patch(url, headers=auth, json={"reminders_enabled": False})
    assert check(r, "/api/applications/{application_id}", "patch")["reminders_enabled"] is False
    r = await api.patch(url, headers=auth, json={"reminders_enabled": True})
    assert r.json()["reminders_enabled"] is True


async def test_failed_email_is_retried_then_given_up(api, automation, seeded_db):
    auth = await new_session(api)
    app = await new_application(api, auth, notify_email="c@example.com")
    reminder = await add_reminder(api, auth, app["id"])
    failed = f"/api/automation/reminders/{reminder['id']}/failed"
    for attempt in (1, 2, 3):
        assert reminder["id"] in await claim(api, automation), attempt
        r = await api.post(failed, headers=automation)
        assert r.status_code == 204
        check(r, "/api/automation/reminders/{reminder_id}/failed", "post")
    stored = await reminder_of(api, auth, app["id"], reminder["id"])
    assert stored["status"] == "failed"
    assert reminder["id"] not in await claim(api, automation)
    assert (await api.post(failed, headers=automation)).status_code == 404


async def test_claim_that_runs_out_can_be_claimed_again(api, automation, seeded_db):
    """n8n stopped mid-run without reporting back: the reminder isn't lost."""
    auth = await new_session(api)
    app = await new_application(api, auth, notify_email="c@example.com")
    reminder = await add_reminder(api, auth, app["id"])
    assert reminder["id"] in await claim(api, automation)
    await seeded_db.applications.update_one(
        {"_id": app["id"], "reminders.id": reminder["id"]},
        {"$set": {"reminders.$.claimed_until": datetime.now(UTC) - timedelta(seconds=1)}},
    )
    assert reminder["id"] in await claim(api, automation)


async def test_unclaimed_reminder_cant_be_reported(api, automation):
    auth = await new_session(api)
    app = await new_application(api, auth, notify_email="c@example.com")
    future = (datetime.now(UTC) + timedelta(days=1)).isoformat()
    reminder = await add_reminder(api, auth, app["id"], due_at=future)
    for outcome in ("sent", "failed"):
        r = await api.post(
            f"/api/automation/reminders/{reminder['id']}/{outcome}", headers=automation
        )
        assert r.status_code == 404


async def test_reminder_needs_timezone(api):
    auth = await new_session(api)
    app = await new_application(api, auth)
    no_timezone = {"kind": "custom", "title": "x", "due_at": "2026-12-05T09:00:00"}
    r = await api.post(f"/api/applications/{app['id']}/reminders", headers=auth, json=no_timezone)
    assert r.status_code == 422


@pytest.mark.parametrize("key", [None, "wrong-key"])
async def test_automation_needs_the_key(api, automation, key):
    headers = {"X-Automation-Key": key} if key else {}
    r = await api.post(CLAIM, headers=headers)
    assert r.status_code == 401
    check(r, CLAIM, "post")


async def test_automation_is_disabled_without_a_configured_key(api, monkeypatch):
    monkeypatch.setattr(settings, "automation_key", SecretStr(""))
    r = await api.post(CLAIM, headers={"X-Automation-Key": ""})
    assert r.status_code == 401


async def test_unknown_reminder_is_404(api):
    auth = await new_session(api)
    app = await new_application(api, auth)
    r = await api.delete(f"/api/applications/{app['id']}/reminders/{uuid.uuid4()}", headers=auth)
    assert r.status_code == 404
