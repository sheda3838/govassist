"use client";

// My journeys dashboard (GA-045): every saved service with its progress. Services saved together
// by the journey planner (GA-048) are shown as one journey, in order, with locked steps marked.
import { AlarmClock, Compass, Lock, Route, Trash2 } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { useDialog } from "@/components/Dialog";
import { useLanguage } from "@/components/LanguageProvider";
import { PageTitle } from "@/components/PageTitle";
import { ServiceIcon } from "@/components/ServiceIcon";
import { CardsSkeleton, ErrorBox, Spinner } from "@/components/Status";
import { button } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { ApiError, buildChecklist, deleteApplication, listApplications, searchServices } from "@/lib/api";
import { groupJourneys } from "@/lib/journeys";
import type { Application, Lang } from "@/lib/types";

type Progress = { app: Application; name: string; done: number; total: number };

async function loadJourneys(lang: Lang) {
  const [apps, services] = await Promise.all([listApplications(), searchServices(lang)]);
  const names = new Map(services.items.map((s) => [s.slug, s.name]));
  const progress = new Map<string, Progress>(
    await Promise.all(
      apps.map(async (app): Promise<[string, Progress]> => {
        const list = await buildChecklist(app.service_slug, app.answers, lang);
        const total = list.documents.length + list.steps.length;
        // Count only ticks that are still on the current checklist. A step marked as received
        // is complete, even if not every box was ticked on the way.
        const done =
          app.status === "completed"
            ? total
            : list.documents.filter((d) => app.completed_documents.includes(d.id)).length +
              list.steps.filter((s) => app.completed_steps.includes(s.id)).length;
        return [app.id, { app, name: names.get(app.service_slug) ?? app.service_slug, done, total }];
      }),
    ),
  );
  const { journeys, single } = groupJourneys(apps);
  return {
    names,
    journeys: journeys.map((j) => ({ id: j.id, steps: j.steps.map((a) => progress.get(a.id)!) })),
    single: single.map((a) => progress.get(a.id)!),
  };
}

export default function JourneysPage() {
  const { lang, t } = useLanguage();
  const journeys = useApi(() => loadJourneys(lang), [lang]);
  const { confirm, toast } = useDialog();
  const [removing, setRemoving] = useState<string | null>(null);

  async function remove(p: Progress) {
    const ok = await confirm({
      title: t.confirmRemove,
      message: `${p.name}. ${t.confirmRemoveHelp}`,
      action: t.remove,
      danger: true,
    });
    if (!ok) return;
    setRemoving(p.app.id);
    try {
      await deleteApplication(p.app.id);
      toast(t.removed);
      journeys.reload();
    } catch (e) {
      toast(e instanceof ApiError ? e.message : t.errorGeneric, "error");
    } finally {
      setRemoving(null);
    }
  }

  return (
    <div className="flex flex-col gap-5">
      <PageTitle>{t.journeysTitle}</PageTitle>
      <div>
        <h1 className="text-2xl font-bold text-brand-900 sm:text-3xl">{t.journeysTitle}</h1>
        <p className="mt-1 text-ink-muted">{t.journeysHelp}</p>
      </div>

      {journeys.error ? (
        <ErrorBox error={journeys.error} onRetry={journeys.reload} />
      ) : !journeys.data ? (
        <CardsSkeleton />
      ) : journeys.data.journeys.length + journeys.data.single.length === 0 ? (
        <div className="flex flex-col items-center gap-3 rounded-2xl border border-dashed border-brand-200 bg-white p-10 text-center">
          <span className="grid h-12 w-12 place-items-center rounded-full bg-brand-50 text-brand-700">
            <Route aria-hidden className="h-6 w-6" />
          </span>
          <p className="text-ink-muted">{t.noJourneys}</p>
          <Link href="/services" className={button("primary")}>
            <Compass aria-hidden className="h-4 w-4" />
            {t.browseServices}
          </Link>
        </div>
      ) : (
        <>
          {journeys.data.journeys.map((j) => (
            <section key={j.id} className="rounded-2xl border border-brand-200 bg-gradient-to-br from-brand-50 to-white p-5 shadow-sm">
              <h2 className="mb-3 flex items-center gap-2 font-semibold text-brand-900">
                <Route aria-hidden className="h-5 w-5 text-brand-600" />
                {t.journeyLabel}: {j.steps.at(-1)?.name}
              </h2>
              <ol className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {j.steps.map((p, i) => (
                  <li key={p.app.id} className="min-w-0">
                    <Card
                      progress={p}
                      number={i + 1}
                      names={journeys.data!.names}
                      onRemove={remove}
                      removing={removing === p.app.id}
                    />
                  </li>
                ))}
              </ol>
            </section>
          ))}
          {journeys.data.single.length > 0 && (
            <ul className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              {journeys.data.single.map((p) => (
                <li key={p.app.id} className="min-w-0">
                  <Card
                    progress={p}
                    names={journeys.data!.names}
                    onRemove={remove}
                    removing={removing === p.app.id}
                  />
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </div>
  );
}

function Card({
  progress,
  number,
  names,
  onRemove,
  removing,
}: {
  progress: Progress;
  number?: number;
  names: Map<string, string>;
  onRemove: (p: Progress) => void;
  removing: boolean;
}) {
  const { t } = useLanguage();
  const { app, name, done, total } = progress;
  const scheduled = app.reminders.filter((r) => r.status === "scheduled").length;
  const waiting = (app.waiting_for ?? []).map((s) => names.get(s) ?? s).join(", ");
  return (
    // The whole card opens the journey (the link's ::after covers it); the delete button sits
    // above that layer, so it can be clicked on its own.
    <div
      // Locked steps look different by their dashed border and label, not by fading the text,
      // which would fail the contrast check (WCAG 1.4.3).
      className={`relative flex h-full min-w-0 flex-col gap-3 rounded-2xl border p-4 shadow-sm transition hover:-translate-y-0.5 hover:border-brand-500 hover:shadow-md ${
        app.locked ? "border-dashed border-brand-200 bg-surface" : "border-line bg-white"
      } ${removing ? "opacity-60" : ""}`}
    >
      <div className="flex items-start gap-3">
        <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-brand-50 text-brand-700">
          {app.locked ? <Lock aria-hidden className="h-5 w-5" /> : <ServiceIcon slug={app.service_slug} />}
        </span>
        <div className="min-w-0 flex-1">
          <Link
            href={`/journeys/${app.id}`}
            className="font-semibold break-words text-brand-900 after:absolute after:inset-0 after:rounded-2xl after:content-['']"
          >
            {number !== undefined && `${number}. `}
            {name}
          </Link>
          <p className="mt-0.5">
            <span
              className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium ${
                app.status === "completed" ? "bg-ok/10 text-ok" : "bg-brand-50 text-brand-800"
              }`}
            >
              {app.locked && <Lock aria-hidden className="h-3 w-3" />}
              {app.locked ? t.lockedTitle : t.status[app.status]}
            </span>
          </p>
        </div>
        <button
          type="button"
          onClick={() => onRemove(progress)}
          disabled={removing}
          aria-label={t.removeNamed(name)}
          title={t.remove}
          className="relative z-10 rounded-lg p-2 text-ink-muted transition-colors hover:bg-danger/10 hover:text-danger"
        >
          {removing ? <Spinner /> : <Trash2 aria-hidden className="h-4 w-4" />}
        </button>
      </div>
      {app.locked ? (
        <span className="text-sm text-ink-muted">{t.waitingFor(waiting)}</span>
      ) : (
        <>
          <div
            className="h-2 overflow-hidden rounded-full bg-brand-50"
            role="progressbar"
            aria-label={name}
            aria-valuetext={t.progress(done, total)}
            aria-valuemin={0}
            aria-valuemax={total}
            aria-valuenow={done}
          >
            <div
              className="h-full rounded-full bg-gradient-to-r from-brand-600 to-brand-500 transition-[width]"
              style={{ width: `${total ? (done / total) * 100 : 0}%` }}
            />
          </div>
          <span className="flex items-center gap-3 text-sm text-ink-muted">
            {t.progress(done, total)}
            {scheduled > 0 && (
              <span className="flex items-center gap-1">
                <AlarmClock aria-hidden className="h-4 w-4" />
                <span className="sr-only">{t.reminders}:</span>
                {scheduled}
              </span>
            )}
          </span>
        </>
      )}
    </div>
  );
}
