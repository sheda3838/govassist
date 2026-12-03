"use client";

// Service details + personalised checklist + save to My journeys (GA-020).
import Link from "next/link";
import { Suspense, use, useState } from "react";

import { ChecklistView } from "@/components/ChecklistView";
import { useLanguage } from "@/components/LanguageProvider";
import { ErrorBox, Loading } from "@/components/Status";
import { useApi } from "@/components/useApi";
import { ApiError, buildChecklist, createApplication, getService } from "@/lib/api";
import type { Answers, Application, Checklist, Question, Service } from "@/lib/types";

const lkr = new Intl.NumberFormat("en-LK");

// The slug in the URL is only known when the page is opened, so it loads inside a Suspense boundary.
export default function ServicePage({ params }: PageProps<"/services/[slug]">) {
  return (
    <Suspense fallback={<Loading />}>
      <ServiceView params={params} />
    </Suspense>
  );
}

function ServiceView({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = use(params);
  const { lang, t } = useLanguage();
  const service = useApi(() => getService(slug, lang), [slug, lang]);

  if (service.error) return <ErrorBox error={service.error} onRetry={service.reload} />;
  if (!service.data) return <Loading />;
  const s = service.data;

  return (
    <div className="flex flex-col gap-6">
      <div>
        <Link href="/services" className="text-sm text-ink-muted underline">
          {t.back}
        </Link>
        <h1 className="mt-2 text-2xl font-semibold text-brand-800">{s.name}</h1>
        <p className="text-sm text-ink-muted">{s.agency}</p>
        <p className="mt-3">{s.summary}</p>
        <div className="mt-4 flex flex-wrap gap-2">
          <Link
            href={`/?service=${s.slug}`}
            className="rounded-lg bg-brand-700 px-4 py-2 text-sm font-medium text-white hover:bg-brand-800"
          >
            {t.askAboutService}
          </Link>
          {s.apply_online_url && (
            <a
              href={s.apply_online_url}
              target="_blank"
              rel="noopener noreferrer"
              className="rounded-lg border border-brand-700 px-4 py-2 text-sm font-medium text-brand-700"
            >
              {t.applyOnline} ↗
            </a>
          )}
        </div>
      </div>

      {/* Remount when the language changes, so answers and the checklist start fresh. */}
      <Personalise key={lang} service={s} />

      {/* No confirmed fee (e.g. police clearance): show none rather than a guess. */}
      {s.fees.length > 0 && (
        <Card title={t.fees}>
          <table className="w-full text-sm">
            <tbody>
              {s.fees.map((f) => (
                <tr key={f.label} className="border-b border-line last:border-0">
                  <td className="py-2 pr-4">{f.label}</td>
                  <td className="py-2 text-right font-medium whitespace-nowrap">
                    Rs {lkr.format(f.amount)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-2 text-xs text-ink-muted">{t.feeConfirm}</p>
        </Card>
      )}

      {s.processing_time && (
        <Card title={t.processingTime}>
          <p className="text-sm">{s.processing_time}</p>
        </Card>
      )}

      <Card title={t.offices}>
        <ul className="grid gap-3 sm:grid-cols-2">
          {s.offices.map((o) => (
            <li key={o.name} className="text-sm">
              <p className="font-medium">{o.name}</p>
              <p>{o.address}</p>
              {o.hours && <p className="text-ink-muted">{o.hours}</p>}
              {o.phone && <p>{o.phone}</p>}
              {o.map_url && (
                <a href={o.map_url} target="_blank" rel="noopener noreferrer" className="text-brand-700 underline">
                  Map ↗
                </a>
              )}
            </li>
          ))}
        </ul>
      </Card>

      {s.forms.length > 0 && (
        <Card title={t.forms}>
          <ul className="space-y-1 text-sm">
            {s.forms.map((f) => (
              <li key={f.id}>
                {f.url ? (
                  <a href={f.url} target="_blank" rel="noopener noreferrer" className="text-brand-700 underline">
                    {f.name} ↗
                  </a>
                ) : (
                  f.name
                )}
              </li>
            ))}
          </ul>
        </Card>
      )}

      <p className="text-xs text-ink-muted">
        {t.officialSource}:{" "}
        <a href={s.source_url} target="_blank" rel="noopener noreferrer" className="underline">
          {new URL(s.source_url).hostname}
        </a>{" "}
        · {t.lastChecked}: {s.last_verified}
      </p>
    </div>
  );
}

function Card({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="rounded-xl border border-line bg-white p-4 shadow-sm">
      <h2 className="mb-3 font-semibold text-brand-800">{title}</h2>
      {children}
    </section>
  );
}

/** Questions → personalised checklist → save. Shows the full list until questions are answered. */
function Personalise({ service }: { service: Service }) {
  const { lang, t } = useLanguage();
  const [answers, setAnswers] = useState<Answers>({});
  const [checklist, setChecklist] = useState<Checklist | null>(null);
  const [saved, setSaved] = useState<Application | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const run = async (action: () => Promise<void>) => {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : t.errorGeneric);
    } finally {
      setBusy(false);
    }
  };

  const show = () => run(async () => setChecklist(await buildChecklist(service.slug, answers, lang)));
  const save = () => run(async () => setSaved(await createApplication(service.slug, answers)));

  const setAnswer = (id: string, value: boolean | string) => {
    setAnswers((a) => ({ ...a, [id]: value }));
    setChecklist(null);
    setSaved(null);
  };

  // Before personalising, show every document and step for the service.
  const shown: Checklist = checklist ?? {
    service_slug: service.slug,
    lang,
    documents: service.documents,
    steps: service.steps,
    source_url: service.source_url,
  };

  return (
    <section className="rounded-xl border-2 border-brand-200 bg-brand-50 p-4">
      {service.questions.length > 0 && (
        <>
          <h2 className="font-semibold text-brand-800">{t.personalise}</h2>
          <p className="mb-3 text-sm text-ink-muted">{t.personaliseHelp}</p>
          <div className="flex flex-col gap-3">
            {service.questions.map((q) => (
              <QuestionField key={q.id} question={q} value={answers[q.id]} onChange={setAnswer} />
            ))}
          </div>
          <button
            type="button"
            onClick={show}
            disabled={busy}
            className="mt-4 rounded-lg bg-brand-700 px-4 py-2 text-sm font-medium text-white hover:bg-brand-800 disabled:opacity-50"
          >
            {t.showChecklist}
          </button>
        </>
      )}

      {error && (
        <p role="alert" className="mt-3 text-sm text-danger">
          {error}
        </p>
      )}

      <div className="mt-5">
        {checklist && <h2 className="mb-3 font-semibold text-brand-800">{t.yourChecklist}</h2>}
        <ChecklistView checklist={shown} />
      </div>

      <div className="mt-4">
        {saved ? (
          <p className="text-sm text-ok">
            ✓ {t.saved} ·{" "}
            <Link href={`/journeys/${saved.id}`} className="font-medium underline">
              {t.openJourney}
            </Link>
          </p>
        ) : (
          <button
            type="button"
            onClick={save}
            disabled={busy}
            className="rounded-lg border border-brand-700 bg-white px-4 py-2 text-sm font-medium text-brand-700 disabled:opacity-50"
          >
            {t.saveJourney}
          </button>
        )}
      </div>
    </section>
  );
}

function QuestionField({
  question: q,
  value,
  onChange,
}: {
  question: Question;
  value: boolean | string | undefined;
  onChange: (id: string, value: boolean | string) => void;
}) {
  const { t } = useLanguage();
  const options: { value: boolean | string; label: string }[] =
    q.type === "boolean"
      ? [
          { value: true, label: t.yes },
          { value: false, label: t.no },
        ]
      : (q.options ?? []);

  return (
    <fieldset>
      <legend className="mb-1 text-sm font-medium">{q.text}</legend>
      <div className="flex flex-wrap gap-2">
        {options.map((o) => (
          <label
            key={String(o.value)}
            className={`cursor-pointer rounded-lg border px-3 py-1.5 text-sm has-focus-visible:outline-3 has-focus-visible:outline-accent-500 ${
              value === o.value ? "border-brand-700 bg-brand-700 text-white" : "border-line bg-white"
            }`}
          >
            <input
              type="radio"
              name={q.id}
              checked={value === o.value}
              onChange={() => onChange(q.id, o.value)}
              className="sr-only"
            />
            {o.label}
          </label>
        ))}
      </div>
    </fieldset>
  );
}
