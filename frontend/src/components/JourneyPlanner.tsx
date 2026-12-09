"use client";

/**
 * Journey planner on a service page (GA-048). The order comes from the backend planner
 * (deterministic, from the official data): this component only asks what the citizen already
 * has, shows the steps, and saves them as a journey.
 */
import { CircleCheck, Lock, Route } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { useLanguage } from "@/components/LanguageProvider";
import { QuestionField } from "@/components/QuestionField";
import { Spinner } from "@/components/Status";
import { button } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { ApiError, createJourney, planJourney } from "@/lib/api";
import type { Answers, Journey, Service } from "@/lib/types";

export function JourneyPlanner({ service, answers }: { service: Service; answers: Answers }) {
  const { lang, t } = useLanguage();
  const [have, setHave] = useState<string[]>([]);
  const [extra, setExtra] = useState<Record<string, Answers>>({});
  const [saved, setSaved] = useState<Journey | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const allAnswers = { ...extra, [service.slug]: { ...extra[service.slug], ...answers } };
  const request = { goal: service.slug, answers: allAnswers, have };
  const key = JSON.stringify(request);
  const plan = useApi(() => planJourney(request, lang), [key, lang]);

  // Services without prerequisites (e.g. birth certificate copies) need no journey.
  if (!plan.data || plan.data.prerequisites.length === 0) return null;
  const { steps, questions, prerequisites } = plan.data;
  const names = new Map([...prerequisites, ...steps].map((s) => [s.service_slug, s.name]));

  const toggleHave = (slug: string) => {
    setHave((h) => (h.includes(slug) ? h.filter((x) => x !== slug) : [...h, slug]));
    setSaved(null);
  };
  const answer = (slug: string) => (id: string, value: boolean | string) => {
    setExtra((e) => ({ ...e, [slug]: { ...e[slug], [id]: value } }));
    setSaved(null);
  };

  async function start() {
    setBusy(true);
    setError("");
    try {
      setSaved(await createJourney(request));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : t.errorGeneric);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="rounded-2xl border border-line bg-white p-5 shadow-sm">
      <h2 className="flex items-center gap-2 font-semibold text-brand-900">
        <Route aria-hidden className="h-5 w-5 text-brand-600" />
        {t.planTitle}
      </h2>
      <p className="mb-3 text-sm text-ink-muted">{t.planHelp}</p>

      <fieldset className="mb-3">
        <legend className="mb-1 text-sm font-medium">{t.alreadyHave}</legend>
        <div className="flex flex-wrap gap-3">
          {prerequisites.map((p) => (
            <label
              key={p.service_slug}
              className="flex items-center gap-2 rounded-xl border border-line px-3 py-1.5 text-sm hover:border-brand-500"
            >
              <input
                className="h-4 w-4 accent-brand-700"
                type="checkbox"
                checked={have.includes(p.service_slug)}
                onChange={() => toggleHave(p.service_slug)}
              />
              {p.name}
            </label>
          ))}
        </div>
      </fieldset>

      {questions.length > 0 && (
        <div className="mb-3 flex flex-col gap-3">
          <p className="text-sm font-medium">{t.planQuestions}</p>
          {questions.map((q) => (
            <QuestionField
              key={`${q.service_slug}.${q.id}`}
              name={`plan.${q.service_slug}.${q.id}`}
              question={q}
              value={allAnswers[q.service_slug]?.[q.id]}
              onChange={answer(q.service_slug)}
            />
          ))}
        </div>
      )}

      <h3 className="mb-2 text-sm font-medium">{t.planSteps}</h3>
      <ol className="mb-4 flex flex-col gap-2">
        {steps.map((s, i) => (
          <li key={s.service_slug} className="flex gap-3 rounded-xl bg-surface p-3 text-sm">
            <span
              aria-hidden
              className="grid h-6 w-6 shrink-0 place-items-center rounded-full bg-brand-700 text-xs font-semibold text-white"
            >
              {i + 1}
            </span>
            <span className="sr-only">{i + 1}.</span>
            <div>
              <p className="font-medium">{s.name}</p>
              {s.waits_for.length > 0 && (
                <p className="flex items-center gap-1.5 text-ink-muted">
                  <Lock aria-hidden className="h-3.5 w-3.5" />
                  {t.waitsFor(s.waits_for.map((w) => names.get(w) ?? w).join(", "))}
                </p>
              )}
              {s.needed_for.map((n) => (
                <p key={`${n.service_slug}.${n.document_id}`} className="text-ink-muted">
                  {t.provides(n.document_name, names.get(n.service_slug) ?? n.service_slug)}
                </p>
              ))}
            </div>
          </li>
        ))}
      </ol>

      {error && (
        <p role="alert" className="mb-2 text-sm text-danger">
          {error}
        </p>
      )}
      {saved ? (
        <div className="flex flex-wrap items-center gap-3 text-sm">
          <p className="flex items-center gap-1.5 font-medium text-ok">
            <CircleCheck aria-hidden className="h-4 w-4" />
            {t.journeyStarted}
          </p>
          <Link href="/journeys" className={button("secondary", "sm")}>
            {t.openJourney}
          </Link>
        </div>
      ) : (
        steps.length > 1 && (
          <button
            type="button"
            onClick={start}
            disabled={busy}
            className={button("primary")}
          >
            {busy ? <Spinner /> : <Route aria-hidden className="h-4 w-4" />}
            {t.startJourney}
          </button>
        )
      )}
    </section>
  );
}
