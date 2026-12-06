"use client";

// Service details + personalised checklist + save to My journeys (GA-020).
import {
  ArrowLeft,
  BookmarkPlus,
  CircleCheck,
  Clock,
  FileText,
  Landmark,
  MapPin,
  MessageSquarePlus,
  Phone,
  Wallet,
} from "lucide-react";
import Link from "next/link";
import { Suspense, use, useState } from "react";

import { ChecklistView } from "@/components/ChecklistView";
import { ExternalLink } from "@/components/ExternalLink";
import { JourneyPlanner } from "@/components/JourneyPlanner";
import { useLanguage } from "@/components/LanguageProvider";
import { PageTitle } from "@/components/PageTitle";
import { QuestionField } from "@/components/QuestionField";
import { ServiceIcon } from "@/components/ServiceIcon";
import { ErrorBox, Loading, Spinner } from "@/components/Status";
import { button } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { useQuestionFlow } from "@/components/useQuestionFlow";
import { ApiError, createApplication, getService } from "@/lib/api";
import type { Application, Checklist, Service } from "@/lib/types";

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
      <PageTitle>{s.name}</PageTitle>
      <div>
        <Link href="/services" className={button("ghost", "sm", "-ml-3")}>
          <ArrowLeft aria-hidden className="h-4 w-4" />
          {t.back}
        </Link>
        <div className="mt-3 rounded-2xl border border-line bg-white p-5 shadow-sm">
          <div className="flex items-start gap-4">
            <span className="grid h-14 w-14 shrink-0 place-items-center rounded-2xl bg-brand-50 text-brand-700">
              <ServiceIcon slug={s.slug} className="h-7 w-7" />
            </span>
            <div className="min-w-0">
              <h1 className="text-2xl font-bold text-brand-900 sm:text-3xl">{s.name}</h1>
              <p className="flex items-center gap-1.5 text-sm text-ink-muted">
                <Landmark aria-hidden className="h-4 w-4" />
                {s.agency}
              </p>
            </div>
          </div>
          <p className="mt-4">{s.summary}</p>
          <div className="mt-4 flex flex-wrap gap-2">
            <Link href={`/?service=${s.slug}`} className={button("primary")}>
              <MessageSquarePlus aria-hidden className="h-4 w-4" />
              {t.askAboutService}
            </Link>
            {s.apply_online_url && (
              <ExternalLink href={s.apply_online_url} className={button("secondary")}>
                {t.applyOnline}
              </ExternalLink>
            )}
          </div>
        </div>
      </div>

      {/* Remount when the language changes, so answers and the checklist start fresh. */}
      <Personalise key={lang} service={s} />

      {/* No confirmed fee (e.g. police clearance): show none rather than a guess. */}
      {s.fees.length > 0 && (
        <Card title={t.fees} icon={<Wallet aria-hidden className="h-5 w-5" />}>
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
        <Card title={t.processingTime} icon={<Clock aria-hidden className="h-5 w-5" />}>
          <p className="text-sm">{s.processing_time}</p>
        </Card>
      )}

      <Card title={t.offices} icon={<MapPin aria-hidden className="h-5 w-5" />}>
        <ul className="grid gap-3 sm:grid-cols-2">
          {s.offices.map((o) => (
            <li key={o.name} className="rounded-xl bg-surface p-3 text-sm">
              <p className="font-semibold text-brand-900">{o.name}</p>
              <p>{o.address}</p>
              {o.hours && (
                <p className="mt-1 flex items-start gap-1.5 text-ink-muted">
                  <Clock aria-hidden className="mt-1 h-3.5 w-3.5 shrink-0" />
                  {o.hours}
                </p>
              )}
              {o.phone && (
                <p className="flex items-center gap-1.5">
                  <Phone aria-hidden className="h-3.5 w-3.5 text-ink-muted" />
                  <a href={`tel:${o.phone.replace(/[^\d+]/g, "")}`} className="hover:underline">
                    {o.phone}
                  </a>
                </p>
              )}
              {o.map_url && (
                <ExternalLink href={o.map_url} className={button("secondary", "sm", "mt-2")}>
                  <MapPin aria-hidden className="h-4 w-4" />
                  {t.map}
                </ExternalLink>
              )}
            </li>
          ))}
        </ul>
      </Card>

      {s.forms.length > 0 && (
        <Card title={t.forms} icon={<FileText aria-hidden className="h-5 w-5" />}>
          <ul className="space-y-1 text-sm">
            {s.forms.map((f) => (
              <li key={f.id}>
                {f.url ? (
                  <ExternalLink href={f.url} className="text-brand-700 underline">
                    {f.name}
                  </ExternalLink>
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
        <ExternalLink href={s.source_url} className="underline">
          {new URL(s.source_url).hostname}
        </ExternalLink>{" "}
        · {t.lastChecked}: {s.last_verified}
      </p>
    </div>
  );
}

function Card({
  title,
  icon,
  children,
}: {
  title: string;
  icon: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <section className="rounded-2xl border border-line bg-white p-5 shadow-sm">
      <h2 className="mb-3 flex items-center gap-2 font-semibold text-brand-900">
        <span className="text-brand-600">{icon}</span>
        {title}
      </h2>
      {children}
    </section>
  );
}

/**
 * Questions → personalised checklist → save. Shows the full list until the questions are
 * answered; follow-up questions appear only when an answer makes them matter.
 */
function Personalise({ service }: { service: Service }) {
  const { lang, t } = useLanguage();
  const { answers, answer, checklist, open, complete } = useQuestionFlow(service.slug, lang);
  const [shown, setShown] = useState(false);
  const [saved, setSaved] = useState<Application | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function save() {
    setBusy(true);
    setError("");
    try {
      setSaved(await createApplication(service.slug, answers));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : t.errorGeneric);
    } finally {
      setBusy(false);
    }
  }

  const setAnswer = (id: string, value: boolean | string) => {
    answer(id, value);
    setSaved(null);
  };

  // Ask what's open, and keep answered questions visible so they can be changed.
  const visible = service.questions.filter((q) => open.includes(q.id) || q.id in answers);
  const personal = shown && open.length === 0 && checklist.data;
  // Before personalising, show every document and step for the service.
  const list: Checklist = personal
    ? checklist.data!
    : {
        service_slug: service.slug,
        lang,
        documents: service.documents,
        steps: service.steps,
        source_url: service.source_url,
      };

  return (
    <>
      <section className="rounded-2xl border border-brand-200 bg-gradient-to-br from-brand-50 to-white p-5 shadow-sm">
        {service.questions.length > 0 && (
          <>
            <h2 className="font-semibold text-brand-900">{t.personalise}</h2>
            <p className="mb-3 text-sm text-ink-muted">{t.personaliseHelp}</p>
            <div className="flex min-h-12 flex-col gap-3">
              {visible.map((q) => (
                <QuestionField key={q.id} question={q} value={answers[q.id]} onChange={setAnswer} />
              ))}
            </div>
            {!personal && (
              <div className="mt-4 flex flex-wrap items-center gap-3">
                <button
                  type="button"
                  onClick={() => setShown(true)}
                  disabled={!complete}
                  aria-describedby={open.length > 0 ? "answer-all" : undefined}
                  className={button("primary")}
                >
                  {checklist.loading && <Spinner />}
                  {t.showChecklist}
                </button>
                {open.length > 0 && (
                  <span id="answer-all" className="text-xs text-ink-muted">
                    {t.answerAllFirst}
                  </span>
                )}
              </div>
            )}
          </>
        )}

        {error && (
          <p role="alert" className="mt-3 text-sm text-danger">
            {error}
          </p>
        )}

        <div className="mt-5">
          {personal && <h2 className="mb-3 font-semibold text-brand-900">{t.yourChecklist}</h2>}
          <ChecklistView checklist={list} />
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-3">
          {saved ? (
            <>
              <p className="flex items-center gap-1.5 text-sm font-medium text-ok">
                <CircleCheck aria-hidden className="h-4 w-4" />
                {t.saved}
              </p>
              <Link href={`/journeys/${saved.id}`} className={button("secondary", "sm")}>
                {t.openJourney}
              </Link>
            </>
          ) : (
            <button type="button" onClick={save} disabled={busy} className={button("secondary")}>
              {busy ? <Spinner /> : <BookmarkPlus aria-hidden className="h-4 w-4" />}
              {t.saveJourney}
            </button>
          )}
        </div>
      </section>

      {/* Services that need documents from other services: plan the order (GA-048). */}
      <JourneyPlanner service={service} answers={answers} />
    </>
  );
}
