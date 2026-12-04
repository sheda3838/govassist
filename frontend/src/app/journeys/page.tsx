"use client";

// My journeys dashboard (GA-045): every saved service with its progress. Services saved together
// by the journey planner (GA-048) are shown as one journey, in order, with locked steps marked.
import Link from "next/link";

import { useLanguage } from "@/components/LanguageProvider";
import { PageTitle } from "@/components/PageTitle";
import { ErrorBox, Loading } from "@/components/Status";
import { useApi } from "@/components/useApi";
import { buildChecklist, listApplications, searchServices } from "@/lib/api";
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
        // Count only ticks that are still on the current checklist.
        const done =
          list.documents.filter((d) => app.completed_documents.includes(d.id)).length +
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

  return (
    <div className="flex flex-col gap-5">
      <PageTitle>{t.journeysTitle}</PageTitle>
      <div>
        <h1 className="text-2xl font-semibold text-brand-800">{t.journeysTitle}</h1>
        <p className="text-sm text-ink-muted">{t.journeysHelp}</p>
      </div>

      {journeys.error ? (
        <ErrorBox error={journeys.error} onRetry={journeys.reload} />
      ) : !journeys.data ? (
        <Loading />
      ) : journeys.data.journeys.length + journeys.data.single.length === 0 ? (
        <div className="rounded-xl border border-dashed border-line bg-white p-8 text-center">
          <p className="text-ink-muted">{t.noJourneys}</p>
          <Link href="/services" className="mt-3 inline-block font-medium text-brand-700 underline">
            {t.browseServices}
          </Link>
        </div>
      ) : (
        <>
          {journeys.data.journeys.map((j) => (
            <section key={j.id} className="rounded-xl border-2 border-brand-200 bg-brand-50 p-4">
              <h2 className="mb-3 font-semibold text-brand-800">
                {t.journeyLabel}: {j.steps.at(-1)?.name}
              </h2>
              <ol className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {j.steps.map((p, i) => (
                  <li key={p.app.id} className="min-w-0">
                    <Card progress={p} number={i + 1} names={journeys.data!.names} />
                  </li>
                ))}
              </ol>
            </section>
          ))}
          {journeys.data.single.length > 0 && (
            <ul className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              {journeys.data.single.map((p) => (
                <li key={p.app.id} className="min-w-0">
                  <Card progress={p} names={journeys.data!.names} />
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
  progress: { app, name, done, total },
  number,
  names,
}: {
  progress: Progress;
  number?: number;
  names: Map<string, string>;
}) {
  const { t } = useLanguage();
  const scheduled = app.reminders.filter((r) => r.status === "scheduled").length;
  const waiting = (app.waiting_for ?? []).map((s) => names.get(s) ?? s).join(", ");
  return (
    <Link
      href={`/journeys/${app.id}`}
      // Locked steps look different by their dashed border and label, not by fading the text,
      // which would fail the contrast check (WCAG 1.4.3).
      className={`flex h-full min-w-0 flex-col gap-2 rounded-xl border p-4 shadow-sm hover:border-brand-500 ${
        app.locked ? "border-dashed border-line bg-surface" : "border-line bg-white"
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <span className="min-w-0 font-semibold break-words text-brand-800">
          {number !== undefined && `${number}. `}
          {name}
        </span>
        <span className="rounded bg-white px-2 py-0.5 text-xs text-ink-muted">
          {app.locked ? t.lockedTitle : t.status[app.status]}
        </span>
      </div>
      {app.locked ? (
        <span className="text-sm text-ink-muted">{t.waitingFor(waiting)}</span>
      ) : (
        <>
          <div
            className="h-2 overflow-hidden rounded-full bg-surface"
            role="progressbar"
            aria-label={name}
            aria-valuetext={t.progress(done, total)}
            aria-valuemin={0}
            aria-valuemax={total}
            aria-valuenow={done}
          >
            <div
              className="h-full rounded-full bg-brand-500"
              style={{ width: `${total ? (done / total) * 100 : 0}%` }}
            />
          </div>
          <span className="text-sm text-ink-muted">
            {t.progress(done, total)}
            {scheduled > 0 && ` · ⏰ ${scheduled}`}
          </span>
        </>
      )}
    </Link>
  );
}
