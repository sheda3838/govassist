"""Sessions (GA-016), saved journeys (GA-017), the journey planner (GA-048), reminders (GA-046)
and n8n automation (GA-047).

Everything under /api/applications is scoped to the caller's session: another session's
application looks exactly like one that does not exist (404), so ids can't be probed.
"""

import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Response
from pymongo import ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase

from app import journeys
from app.api.errors import ApiError, not_found
from app.auth import create_session, current_session, require_automation_key
from app.checklist import AnswerError
from app.db import database
from app.schemas.applications import (
    Application,
    ApplicationCreate,
    ApplicationList,
    ApplicationUpdate,
    DueReminder,
    DueReminderList,
    Reminder,
    ReminderCreate,
    Session,
)
from app.schemas.catalogue import Lang
from app.schemas.journeys import Journey, JourneyCreate, JourneyPlan, PlanRequest

MAX_REMINDERS = 20

router = APIRouter()
Db = Annotated[AsyncDatabase, Depends(database)]
CurrentSession = Annotated[dict, Depends(current_session)]
AppId = Annotated[uuid.UUID, Path()]
ReminderId = Annotated[uuid.UUID, Path()]
LangQ = Annotated[Lang, Query(description="Content language")]


def _out(doc: dict, waiting: list[str] | None = None) -> Application:
    fields = {k: v for k, v in doc.items() if k not in ("_id", "session_id")}
    return Application(id=doc["_id"], locked=bool(waiting), waiting_for=waiting or [], **fields)


def _mine(app_id: uuid.UUID | str, session: dict) -> dict:
    return {"_id": str(app_id), "session_id": session["_id"]}


async def _waiting(db: AsyncDatabase, session: dict, docs: list[dict]) -> dict[str, list[str]]:
    """For each application, the services it still waits for (GA-048).

    Calculated on every read, never stored, so it can't go out of date: an application is
    locked while an application it depends on exists and isn't completed. A deleted one no
    longer blocks.
    """
    ids = {d for doc in docs for d in doc.get("depends_on", [])}
    if not ids:
        return {}
    deps = {
        d["_id"]: d
        async for d in db.applications.find(
            {"_id": {"$in": list(ids)}, "session_id": session["_id"]},
            {"status": 1, "service_slug": 1},
        )
    }
    return {
        doc["_id"]: [
            deps[d]["service_slug"]
            for d in doc.get("depends_on", [])
            if d in deps and deps[d]["status"] != "completed"
        ]
        for doc in docs
    }


async def _out_all(db: AsyncDatabase, session: dict, docs: list[dict]) -> list[Application]:
    waiting = await _waiting(db, session, docs)
    return [_out(doc, waiting.get(doc["_id"])) for doc in docs]


async def _service_ids(db: AsyncDatabase, slug: str) -> tuple[set[str], set[str]] | None:
    """Valid (document ids, step ids) for a service, or None if it doesn't exist."""
    svc = await db.services.find_one({"_id": slug}, {"content.en": 1})
    if svc is None:
        return None
    en = svc["content"]["en"]
    return {d["id"] for d in en.get("documents", [])}, {s["id"] for s in en.get("steps", [])}


# ---------- sessions ----------


@router.post("/sessions", tags=["sessions"], status_code=201, response_model=Session)
async def start_session(db: Db) -> Session:
    return await create_session(db)


# ---------- applications ----------


@router.get("/applications", tags=["applications"], response_model=ApplicationList)
async def list_applications(db: Db, session: CurrentSession) -> ApplicationList:
    cursor = db.applications.find({"session_id": session["_id"]}).sort("updated_at", -1)
    return ApplicationList(items=await _out_all(db, session, [doc async for doc in cursor]))


@router.post("/applications", tags=["applications"], status_code=201, response_model=Application)
async def create_application(
    db: Db, session: CurrentSession, body: ApplicationCreate
) -> Application:
    if await _service_ids(db, body.service_slug) is None:
        raise not_found(f"Service '{body.service_slug}'")
    now = datetime.now(UTC)
    doc = {
        "_id": str(uuid.uuid4()),
        "session_id": session["_id"],
        "service_slug": body.service_slug,
        "answers": body.answers,
        "completed_documents": [],
        "completed_steps": [],
        "status": "not_started",
        "notify_email": body.notify_email,
        "reminders": [],
        "created_at": now,
        "updated_at": now,
    }
    await db.applications.insert_one(doc)
    return _out(doc)


@router.get("/applications/{application_id}", tags=["applications"], response_model=Application)
async def get_application(db: Db, session: CurrentSession, application_id: AppId) -> Application:
    doc = await db.applications.find_one(_mine(application_id, session))
    if doc is None:
        raise not_found("Application")
    return (await _out_all(db, session, [doc]))[0]


@router.patch("/applications/{application_id}", tags=["applications"], response_model=Application)
async def update_application(
    db: Db, session: CurrentSession, application_id: AppId, body: ApplicationUpdate
) -> Application:
    current = await db.applications.find_one(_mine(application_id, session))
    if current is None:
        raise not_found("Application")
    changes = body.model_dump(exclude_unset=True)

    # A locked journey step (GA-048) can't be personalised or progressed until the steps it
    # waits for are completed. Only the reminder email can change.
    waiting = (await _waiting(db, session, [current])).get(current["_id"])
    if waiting and set(changes) - {"notify_email"}:
        raise ApiError(
            409,
            "locked",
            "Complete the earlier steps of this journey first.",
            [{"field": "waiting_for", "message": slug} for slug in waiting],
        )

    # Ticks must be real ids of this service (never positions; see GA-009 review).
    ids = await _service_ids(db, current["service_slug"]) or (set(), set())
    details = [
        {"field": field, "message": f"Unknown id '{value}'."}
        for field, valid in (("completed_documents", ids[0]), ("completed_steps", ids[1]))
        for value in changes.get(field) or []
        if value not in valid
    ]
    if details:
        raise ApiError(422, "validation_error", "Request is invalid.", details)
    for field in ("completed_documents", "completed_steps"):
        if field in changes:
            changes[field] = list(dict.fromkeys(changes[field]))  # drop duplicates, keep order

    # First tick moves a journey from not_started to in_progress, unless status was sent.
    ticked = changes.get("completed_documents") or changes.get("completed_steps")
    if "status" not in changes and ticked and current["status"] == "not_started":
        changes["status"] = "in_progress"

    changes["updated_at"] = datetime.now(UTC)
    doc = await db.applications.find_one_and_update(
        _mine(application_id, session), {"$set": changes}, return_document=ReturnDocument.AFTER
    )
    if doc is None:  # deleted in the meantime
        raise not_found("Application")
    return (await _out_all(db, session, [doc]))[0]


@router.delete("/applications/{application_id}", tags=["applications"], status_code=204)
async def delete_application(db: Db, session: CurrentSession, application_id: AppId) -> Response:
    result = await db.applications.delete_one(_mine(application_id, session))
    if result.deleted_count == 0:
        raise not_found("Application")
    return Response(status_code=204)


# ---------- journeys (GA-048) ----------


async def _plan(db: AsyncDatabase, body: PlanRequest, lang: Lang) -> JourneyPlan:
    services = {doc["_id"]: doc async for doc in db.services.find({})}
    try:
        return journeys.plan(services, body, lang)
    except journeys.UnknownService:
        raise not_found(f"Service '{body.goal}'") from None
    except AnswerError as e:
        raise ApiError(422, "validation_error", "Request is invalid.", e.details) from None


@router.post("/journeys/plan", tags=["journeys"], response_model=JourneyPlan)
async def plan_journey(db: Db, body: PlanRequest, lang: LangQ = "en") -> JourneyPlan:
    """Which services, in which order, for a goal. Saves nothing."""
    return await _plan(db, body, lang)


@router.post("/journeys", tags=["journeys"], status_code=201, response_model=Journey)
async def create_journey(db: Db, session: CurrentSession, body: JourneyCreate) -> Journey:
    """Save the plan: one application per step, each locked until the steps it waits for are
    completed."""
    plan = await _plan(db, body, "en")
    journey_id = str(uuid.uuid4())
    ids = {step.service_slug: str(uuid.uuid4()) for step in plan.steps}
    now = datetime.now(UTC)
    docs = [
        {
            "_id": ids[step.service_slug],
            "session_id": session["_id"],
            "service_slug": step.service_slug,
            "answers": body.answers.get(step.service_slug, {}),
            "completed_documents": [],
            "completed_steps": [],
            "status": "not_started",
            "notify_email": body.notify_email,
            "reminders": [],
            "journey_id": journey_id,
            "depends_on": [ids[slug] for slug in step.waits_for],
            "created_at": now,
            "updated_at": now,
        }
        for step in plan.steps
    ]
    await db.applications.insert_many(docs)
    return Journey(id=journey_id, goal=plan.goal, applications=await _out_all(db, session, docs))


# ---------- reminders ----------


@router.post(
    "/applications/{application_id}/reminders",
    tags=["reminders"],
    status_code=201,
    response_model=Reminder,
)
async def create_reminder(
    db: Db, session: CurrentSession, application_id: AppId, body: ReminderCreate
) -> Reminder:
    reminder = {"id": str(uuid.uuid4()), **body.model_dump(), "status": "scheduled"}
    result = await db.applications.update_one(
        # Only if there is room: reminders.<MAX-1> must not exist yet.
        {**_mine(application_id, session), f"reminders.{MAX_REMINDERS - 1}": {"$exists": False}},
        {"$push": {"reminders": reminder}, "$set": {"updated_at": datetime.now(UTC)}},
    )
    if result.matched_count == 0:
        if await db.applications.count_documents(_mine(application_id, session)) == 0:
            raise not_found("Application")
        raise ApiError(
            422, "validation_error", f"An application can have at most {MAX_REMINDERS} reminders."
        )
    return Reminder(**reminder)


@router.delete(
    "/applications/{application_id}/reminders/{reminder_id}", tags=["reminders"], status_code=204
)
async def delete_reminder(
    db: Db, session: CurrentSession, application_id: AppId, reminder_id: ReminderId
) -> Response:
    result = await db.applications.update_one(
        {**_mine(application_id, session), "reminders.id": str(reminder_id)},
        {
            "$pull": {"reminders": {"id": str(reminder_id)}},
            "$set": {"updated_at": datetime.now(UTC)},
        },
    )
    if result.matched_count == 0:
        raise not_found("Reminder")
    return Response(status_code=204)


# ---------- automation (n8n only) ----------

automation = APIRouter(tags=["automation"], dependencies=[Depends(require_automation_key)])


@automation.get("/automation/reminders/due", response_model=DueReminderList)
async def due_reminders(db: Db) -> DueReminderList:
    now = datetime.now(UTC)
    due = {"status": "scheduled", "due_at": {"$lte": now}}
    pipeline = [
        # Only people who gave an email (with consent) get reminders.
        {"$match": {"notify_email": {"$type": "string"}, "reminders": {"$elemMatch": due}}},
        {"$unwind": "$reminders"},
        {"$match": {f"reminders.{k}": v for k, v in due.items()}},
        {"$sort": {"reminders.due_at": 1}},
        {"$limit": 100},
        {
            "$lookup": {
                "from": "services",
                "localField": "service_slug",
                "foreignField": "_id",
                "as": "service",
            }
        },  # fmt: skip
    ]
    items = []
    async for row in await db.applications.aggregate(pipeline):
        svc = row["service"][0] if row["service"] else {}
        en = svc.get("content", {}).get("en", {})
        done = set(row["completed_steps"])
        items.append(
            DueReminder(
                reminder_id=row["reminders"]["id"],
                application_id=row["_id"],
                email=row["notify_email"],
                service_name=en.get("name", row["service_slug"]),
                title=row["reminders"]["title"],
                due_at=row["reminders"]["due_at"],
                pending_steps=[s["title"] for s in en.get("steps", []) if s["id"] not in done],
                link=svc.get("apply_online_url") or svc.get("source_url"),
            )
        )
    return DueReminderList(items=items)


@automation.post("/automation/reminders/{reminder_id}/sent", status_code=204)
async def mark_reminder_sent(db: Db, reminder_id: ReminderId) -> Response:
    result = await db.applications.update_one(
        {"reminders": {"$elemMatch": {"id": str(reminder_id), "status": "scheduled"}}},
        {"$set": {"reminders.$.status": "sent"}},
    )
    if result.matched_count == 0:
        raise not_found("Scheduled reminder")
    return Response(status_code=204)
