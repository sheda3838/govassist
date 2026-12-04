"use client";

// One saved journey: tick off documents and steps, set the status, and add reminders
// (GA-017, GA-045, GA-046). Reminders are emailed by the n8n workflow (GA-047).
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Suspense, use, useState } from "react";

import { ChecklistView } from "@/components/ChecklistView";
import { useLanguage } from "@/components/LanguageProvider";
import { PageTitle } from "@/components/PageTitle";
import { QuestionField } from "@/components/QuestionField";
import { ErrorBox, Loading } from "@/components/Status";
import { useApi } from "@/components/useApi";
import {
  ApiError,
  addReminder,
  buildChecklist,
  cancelReminder,
  deleteApplication,
  getApplication,
  getService,
  listApplications,
  searchServices,
  updateApplication,
} from "@/lib/api";
import type { Application, ApplicationStatus, ApplicationUpdate, Lang } from "@/lib/types";

const STATUSES: ApplicationStatus[] = ["not_started", "in_progress", "submitted", "completed"];

async function loadJourney(id: string, lang: Lang) {
  const app = await getApplication(id);
  const [service, checklist, services] = await Promise.all([
    getService(app.service_slug, lang),
    buildChecklist(app.service_slug, app.answers, lang),
    searchServices(lang),
  ]);
  const names = new Map(services.items.map((s) => [s.slug, s.name]));
  return { app, service, checklist, names };
}

// The id in the URL is only known when the page is opened, so it loads inside a Suspense boundary.
export default function JourneyPage({ params }: PageProps<"/journeys/[id]">) {
  return (
    <Suspense fallback={<Loading />}>
      <JourneyView params={params} />
    </Suspense>
  );
}

function JourneyView({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const { lang, t } = useLanguage();
  const router = useRouter();
  const journey = useApi(() => loadJourney(id, lang), [id, lang]);
  const [error, setError] = useState("");

  if (journey.error) return <ErrorBox error={journey.error} onRetry={journey.reload} />;
  if (!journey.data) return <Loading />;
  const { app, service, checklist, names } = journey.data;
  const locked = app.locked ?? false;
  const waiting = (app.waiting_for ?? []).map((s) => names.get(s) ?? s).join(", ");
  // Journey steps (GA-048) are saved before they're personalised: ask what's still open.
  const open = locked ? [] : service.questions.filter((q) => !(q.id in app.answers));

  const setApp = (next: Application) => journey.setData({ ...journey.data!, app: next });

  /** New answers change the checklist, so reload it after saving. */
  async function answer(id: string, value: boolean | string) {
    await save({ answers: { ...app.answers, [id]: value } });
    journey.reload();
  }

  /** Email reminders on/off, for every step of this journey (GA-047). */
  async function toggleReminders(on: boolean) {
    await save({ reminders_enabled: on });
    if (!app.journey_id) return;
    try {
      const others = (await listApplications()).filter(
        (a) => a.journey_id === app.journey_id && a.id !== app.id,
      );
      await Promise.all(others.map((a) => updateApplication(a.id, { reminders_enabled: on })));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : t.errorGeneric);
    }
  }

  function received() {
    if (confirm(t.confirmReceived)) save({ status: "completed" });
  }

  /** Shows the change at once, then saves it; puts it back if saving fails. */
  async function save(update: ApplicationUpdate) {
    const before = app;
    setApp({ ...app, ...update } as Application);
    setError("");
    try {
      setApp(await updateApplication(app.id, update));
    } catch (e) {
      setApp(before);
      setError(e instanceof ApiError ? e.message : t.errorGeneric);
    }
  }

  const toggle = (kind: "documents" | "steps", itemId: string) => {
    const key = kind === "documents" ? "completed_documents" : "completed_steps";
    const current = app[key];
    const next = current.includes(itemId) ? current.filter((x) => x !== itemId) : [...current, itemId];
    const update: ApplicationUpdate = { [key]: next };
    if (app.status === "not_started") update.status = "in_progress";
    save(update);
  };

  async function remove() {
    if (!confirm(t.confirmRemove)) return;
    try {
      await deleteApplication(app.id);
      router.push("/journeys");
    } catch (e) {
      setError(e instanceof ApiError ? e.message : t.errorGeneric);
    }
  }

  return (
    <div className="flex flex-col gap-6">
      <PageTitle>{service.name}</PageTitle>
      <div>
        <Link href="/journeys" className="text-sm text-ink-muted underline">
          {t.back}
        </Link>
        <div className="mt-2 flex flex-wrap items-center justify-between gap-3">
          <h1 className="text-2xl font-semibold text-brand-800">
            <Link href={`/services/${service.slug}`} className="hover:underline">
              {service.name}
            </Link>
          </h1>
          <label className="flex items-center gap-2 text-sm">
            {t.statusLabel}
            <select
              value={app.status}
              disabled={locked}
              onChange={(e) => save({ status: e.target.value as ApplicationStatus })}
              className="rounded-lg border border-line bg-white px-2 py-1.5 disabled:opacity-50"
            >
              {STATUSES.map((s) => (
                <option key={s} value={s}>
                  {t.status[s]}
                </option>
              ))}
            </select>
          </label>
        </div>
      </div>

      {error && (
        <p role="alert" className="text-sm text-danger">
          {error}
        </p>
      )}

      {locked && (
        <div className="rounded-xl border border-line bg-surface p-4">
          <h2 className="font-semibold text-brand-800">{t.lockedTitle}</h2>
          <p className="text-sm">{t.lockedHelp(waiting)}</p>
        </div>
      )}

      {open.length > 0 && (
        <section className="rounded-xl border-2 border-brand-200 bg-brand-50 p-4">
          <h2 className="font-semibold text-brand-800">{t.personalise}</h2>
          <p className="mb-3 text-sm text-ink-muted">{t.personaliseHelp}</p>
          <div className="flex flex-col gap-3">
            {open.map((q) => (
              <QuestionField key={q.id} question={q} value={undefined} onChange={answer} />
            ))}
          </div>
        </section>
      )}

      {/* Locked: show what will be needed, but nothing can be ticked yet. */}
      <h2 className="-mb-3 font-semibold text-brand-800">{t.yourChecklist}</h2>
      <ChecklistView
        checklist={checklist}
        ticks={
          locked
            ? undefined
            : { documents: app.completed_documents, steps: app.completed_steps, onToggle: toggle }
        }
      />

      {app.journey_id && !locked && app.status !== "completed" && (
        <button
          type="button"
          onClick={received}
          className="self-start rounded-lg bg-brand-700 px-4 py-2 text-sm font-medium text-white hover:bg-brand-800"
        >
          ✓ {t.received}
        </button>
      )}

      <Reminders
        app={app}
        onChange={setApp}
        onSaveEmail={(email) => save({ notify_email: email })}
        onToggleReminders={toggleReminders}
      />

      <button type="button" onClick={remove} className="self-start text-sm text-danger underline">
        {t.remove}
      </button>
    </div>
  );
}

function Reminders({
  app,
  onChange,
  onSaveEmail,
  onToggleReminders,
}: {
  app: Application;
  onChange: (app: Application) => void;
  onSaveEmail: (email: string | null) => void;
  onToggleReminders: (on: boolean) => void;
}) {
  const { t, lang } = useLanguage();
  const [title, setTitle] = useState("");
  const [when, setWhen] = useState("");
  const [email, setEmail] = useState(app.notify_email ?? "");
  const [error, setError] = useState("");
  const shown = app.reminders.filter((r) => r.status !== "cancelled");
  const dateFormat = new Intl.DateTimeFormat(lang === "en" ? "en-LK" : `${lang}-LK`, {
    dateStyle: "medium",
    timeStyle: "short",
  });

  async function add(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    try {
      const reminder = await addReminder(app.id, {
        kind: "custom",
        title: title.trim(),
        due_at: new Date(when).toISOString(),
        // The email is written in this language and shows the time in this time zone.
        lang,
        timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
      });
      onChange({ ...app, reminders: [...app.reminders, reminder] });
      setTitle("");
      setWhen("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t.errorGeneric);
    }
  }

  async function cancel(reminderId: string) {
    try {
      await cancelReminder(app.id, reminderId);
      onChange({ ...app, reminders: app.reminders.filter((r) => r.id !== reminderId) });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t.errorGeneric);
    }
  }

  return (
    <section className="rounded-xl border border-line bg-white p-4 shadow-sm">
      <h2 className="mb-3 font-semibold text-brand-800">{t.reminders}</h2>

      {shown.length === 0 ? (
        <p className="text-sm text-ink-muted">{t.noReminders}</p>
      ) : (
        <ul className="mb-3 flex flex-col gap-2">
          {shown.map((r) => (
            <li key={r.id} className="flex items-center justify-between gap-3 rounded-lg bg-surface p-2 text-sm">
              <span>
                ⏰ <span className="font-medium">{r.title}</span> · {dateFormat.format(new Date(r.due_at))}
              </span>
              {r.status === "sent" ? (
                <span className="text-xs text-ok">{t.reminderSent}</span>
              ) : r.status === "skipped" ? (
                <span className="text-xs text-ink-muted">{t.reminderSkipped}</span>
              ) : r.status === "failed" ? (
                <span className="text-xs text-danger">{t.reminderFailed}</span>
              ) : (
                <button type="button" onClick={() => cancel(r.id)} className="text-xs underline">
                  {t.cancel}
                </button>
              )}
            </li>
          ))}
        </ul>
      )}

      <form onSubmit={add} className="mt-3 flex flex-col gap-2 sm:flex-row sm:items-end">
        <label className="flex flex-1 flex-col gap-1 text-sm">
          {t.reminderTitle}
          <input
            required
            maxLength={200}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder={t.reminderTitlePlaceholder}
            className="rounded-lg border border-line px-3 py-2"
          />
        </label>
        <label className="flex flex-col gap-1 text-sm">
          {t.reminderWhen}
          <input
            required
            type="datetime-local"
            value={when}
            onChange={(e) => setWhen(e.target.value)}
            className="rounded-lg border border-line px-3 py-2"
          />
        </label>
        <button type="submit" className="rounded-lg bg-brand-700 px-4 py-2 text-sm font-medium text-white">
          {t.addReminder}
        </button>
      </form>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          onSaveEmail(email.trim() || null);
        }}
        className="mt-5 flex flex-col gap-1 border-t border-line pt-4 text-sm"
      >
        <label htmlFor="notify-email">{t.emailLabel}</label>
        <div className="flex gap-2">
          <input
            id="notify-email"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            autoComplete="email"
            className="min-w-0 flex-1 rounded-lg border border-line px-3 py-2"
          />
          <button type="submit" className="shrink-0 rounded-lg border border-brand-700 px-3 py-2 font-medium text-brand-700">
            {t.saveEmail}
          </button>
        </div>
        <p className="text-xs text-ink-muted">{t.emailHelp}</p>
      </form>

      {app.notify_email && (
        <label className="mt-3 flex items-start gap-2 text-sm">
          <input
            type="checkbox"
            checked={app.reminders_enabled ?? true}
            onChange={(e) => onToggleReminders(e.target.checked)}
            className="mt-1"
          />
          <span>
            {t.remindersEnabled}
            <span className="block text-xs text-ink-muted">{t.remindersEnabledHelp}</span>
          </span>
        </label>
      )}

      {error && (
        <p role="alert" className="mt-2 text-sm text-danger">
          {error}
        </p>
      )}
    </section>
  );
}
