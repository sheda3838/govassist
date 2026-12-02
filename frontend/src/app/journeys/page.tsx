"use client";

// My journeys dashboard (GA-045): every saved service with its progress.
import Link from "next/link";

import { useLanguage } from "@/components/LanguageProvider";
import { ErrorBox, Loading } from "@/components/Status";
import { useApi } from "@/components/useApi";
import { buildChecklist, listApplications, searchServices } from "@/lib/api";
import type { Lang } from "@/lib/types";

async function loadJourneys(lang: Lang) {
  const [apps, services] = await Promise.all([listApplications(), searchServices(lang)]);
  const names = new Map(services.items.map((s) => [s.slug, s.name]));
  return Promise.all(
    apps.map(async (app) => {
      const list = await buildChecklist(app.service_slug, app.answers, lang);
      const total = list.documents.length + list.steps.length;
      // Count only ticks that are still on the current checklist.
      const done =
        list.documents.filter((d) => app.completed_documents.includes(d.id)).length +
        list.steps.filter((s) => app.completed_steps.includes(s.id)).length;
      return { app, name: names.get(app.service_slug) ?? app.service_slug, done, total };
    }),
  );
}

export default function JourneysPage() {
  const { lang, t } = useLanguage();
  const journeys = useApi(() => loadJourneys(lang), [lang]);

  return (
    <div className="flex flex-col gap-5">
      <div>
        <h1 className="text-2xl font-semibold text-brand-800">{t.journeysTitle}</h1>
        <p className="text-sm text-ink-muted">{t.journeysHelp}</p>
      </div>

      {journeys.error ? (
        <ErrorBox error={journeys.error} onRetry={journeys.reload} />
      ) : !journeys.data ? (
        <Loading />
      ) : journeys.data.length === 0 ? (
        <div className="rounded-xl border border-dashed border-line bg-white p-8 text-center">
          <p className="text-ink-muted">{t.noJourneys}</p>
          <Link href="/services" className="mt-3 inline-block font-medium text-brand-700 underline">
            {t.browseServices}
          </Link>
        </div>
      ) : (
        <ul className="grid gap-3 sm:grid-cols-2">
          {journeys.data.map(({ app, name, done, total }) => {
            const scheduled = app.reminders.filter((r) => r.status === "scheduled").length;
            return (
              <li key={app.id}>
                <Link
                  href={`/journeys/${app.id}`}
                  className="flex h-full flex-col gap-2 rounded-xl border border-line bg-white p-4 shadow-sm hover:border-brand-500"
                >
                  <div className="flex items-start justify-between gap-2">
                    <span className="font-semibold text-brand-800">{name}</span>
                    <span className="rounded bg-surface px-2 py-0.5 text-xs text-ink-muted">
                      {t.status[app.status]}
                    </span>
                  </div>
                  <div
                    className="h-2 overflow-hidden rounded-full bg-surface"
                    role="progressbar"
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
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
