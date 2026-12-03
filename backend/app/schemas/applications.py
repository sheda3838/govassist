"""Sessions, applications (saved journeys) and reminders: models mirroring docs/openapi.yaml."""

from datetime import datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from app.schemas.catalogue import SLUG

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

    @model_validator(mode="after")
    def _not_empty(self):
        if not self.model_fields_set:
            raise ValueError("Send at least one field to update.")
        return self


class ReminderCreate(_In):
    kind: ReminderKind
    title: str = Field(min_length=1, max_length=200)
    due_at: AwareDatetime  # must include a timezone, e.g. "2026-12-05T03:30:00Z"


class Reminder(BaseModel):
    id: str
    kind: ReminderKind
    title: str
    due_at: datetime
    status: Literal["scheduled", "sent", "cancelled"]


class Application(BaseModel):
    id: str
    service_slug: str
    answers: Answers
    completed_documents: IdList
    completed_steps: IdList
    status: Status
    notify_email: str | None = None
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


class DueReminder(BaseModel):
    reminder_id: str
    application_id: str
    email: str
    service_name: str
    title: str
    due_at: datetime
    pending_steps: list[str]
    link: str | None = None


class DueReminderList(BaseModel):
    items: list[DueReminder]
