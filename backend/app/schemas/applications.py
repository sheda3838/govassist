"""Sessions, applications (saved journeys) and reminders: models mirroring docs/openapi.yaml."""

from datetime import datetime
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.catalogue import SLUG, Lang

EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
Status = Literal["not_started", "in_progress", "submitted", "completed"]
ReminderKind = Literal["appointment", "pending_document", "pending_step", "custom"]
Answers = dict[str, bool | str]
IdList = list[str]  # document / step ids (slugs), validated against the service in the API


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Session(BaseModel):
    token: str
    expires_at: datetime


class ApplicationCreate(_In):
    service_slug: str = Field(pattern=SLUG, max_length=64)
    answers: Answers = {}
    notify_email: str | None = Field(default=None, pattern=EMAIL, max_length=254)


class ApplicationUpdate(_In):
    answers: Answers | None = None
    completed_documents: IdList | None = Field(default=None, max_length=100)
    completed_steps: IdList | None = Field(default=None, max_length=100)
    status: Status | None = None
    notify_email: str | None = Field(default=None, pattern=EMAIL, max_length=254)
    reminders_enabled: bool | None = None  # email reminders on/off (GA-047)

    @model_validator(mode="after")
    def _not_empty(self):
        if not self.model_fields_set:
            raise ValueError("Send at least one field to update.")
        return self


class ReminderCreate(_In):
    kind: ReminderKind
    title: str = Field(min_length=1, max_length=200)
    due_at: AwareDatetime  # must include a timezone, e.g. "2026-12-05T03:30:00Z"
    # For the email (GA-047): its language, and the time zone its time is shown in.
    lang: Lang = "en"
    timezone: str = Field(default="Asia/Colombo", max_length=64)

    @field_validator("timezone")
    @classmethod
    def _known_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError("Unknown time zone, e.g. use 'Asia/Colombo'.") from None
        return value


# scheduled -> sent; or skipped (not relevant any more when due), failed (3 sending errors),
# cancelled (by the citizen).
ReminderStatus = Literal["scheduled", "sent", "cancelled", "skipped", "failed"]
SkipReason = Literal["no_email", "reminders_off", "step_completed", "step_locked"]


class Reminder(BaseModel):
    id: str
    kind: ReminderKind
    title: str
    due_at: datetime
    status: ReminderStatus
    lang: Lang = "en"
    timezone: str = "Asia/Colombo"
    sent_at: datetime | None = None
    skip_reason: SkipReason | None = None


class Application(BaseModel):
    id: str
    service_slug: str
    answers: Answers
    completed_documents: IdList
    completed_steps: IdList
    status: Status
    notify_email: str | None = None
    reminders_enabled: bool = True  # email reminders on/off (GA-047)
    reminders: list[Reminder]
    created_at: datetime
    updated_at: datetime
    # Journeys (GA-048): applications created together by the journey planner.
    journey_id: str | None = None
    depends_on: list[str] = []  # ids of applications that must be completed first
    locked: bool = False  # calculated on every read: some depends_on isn't completed
    waiting_for: list[str] = []  # service slugs of those applications


class ApplicationList(BaseModel):
    items: list[Application]


class ClaimedReminder(BaseModel):
    """A reminder email ready to send (GA-047). n8n gets only what sending needs: the backend
    has already checked it and written the text."""

    reminder_id: str
    to: str
    subject: str
    text: str  # plain-text version, for mail apps that don't show HTML
    html: str


class ClaimedReminderList(BaseModel):
    items: list[ClaimedReminder]
