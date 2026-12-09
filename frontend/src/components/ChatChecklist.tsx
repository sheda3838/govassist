"use client";

/**
 * The service's own questions as buttons under a chat answer, then the personal checklist.
 *
 * The questions come from the official data (not the model's wording), and only the ones that
 * still change the checklist are asked: a follow-up appears when an answer makes it matter.
 * The checklist is built by the API directly, without another model call. Answering is
 * optional: the citizen can ignore this and keep chatting.
 */
import { BookmarkPlus, CircleCheck, ListChecks } from "lucide-react";
import Link from "next/link";
import { useId, useState } from "react";

import { ChecklistView } from "@/components/ChecklistView";
import { useLanguage } from "@/components/LanguageProvider";
import { QuestionField } from "@/components/QuestionField";
import { Spinner } from "@/components/Status";
import { button } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { useQuestionFlow } from "@/components/useQuestionFlow";
import { ApiError, createApplication, getService } from "@/lib/api";
import type { ChecklistOffer } from "@/lib/types";

export function ChatChecklist({ offer }: { offer: ChecklistOffer }) {
  const { lang, t } = useLanguage();
  const slug = offer.service_slug;
  const name = useId(); // radio groups must be unique on the page (several answers may ask)
  const known = offer.answers ?? {};
  const { answers, answer: setAnswer, checklist, open, complete } = useQuestionFlow(slug, lang, known);
  const [shown, setShown] = useState(false);
  const [saving, setSaving] = useState<"idle" | "busy" | "saved">("idle");
  const [error, setError] = useState("");

  const service = useApi(() => getService(slug, lang), [slug, lang]);

  if (!service.data || !checklist.data) return null;
  // Ask the open questions; keep showing the ones answered here, so they can be changed.
  const visible = service.data.questions.filter(
    (q) => open.includes(q.id) || (q.id in answers && !(q.id in known)),
  );
  if (visible.length === 0) return null;

  function answer(id: string, value: boolean | string) {
    setSaving("idle");
    setAnswer(id, value);
  }

  async function save() {
    setSaving("busy");
    setError("");
    try {
      await createApplication(slug, answers);
      setSaving("saved");
    } catch (e) {
      setSaving("idle");
      setError(e instanceof ApiError ? e.message : t.errorGeneric);
    }
  }

  return (
    <div className="mt-3 rounded-xl border border-brand-200 bg-brand-50 p-4 text-sm">
      <p className="flex items-center gap-2 font-semibold text-brand-800">
        <ListChecks aria-hidden className="h-4 w-4" />
        {t.chatQuestionsTitle}
      </p>
      <p className="mb-3 text-xs text-ink-muted">{t.chatQuestionsHelp}</p>
      <div className="flex flex-col gap-3">
        {visible.map((q) => (
          <QuestionField
            key={q.id}
            question={q}
            value={answers[q.id]}
            onChange={answer}
            name={`${name}-${q.id}`}
          />
        ))}
      </div>

      {!shown && (
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={() => setShown(true)}
            disabled={!complete}
            aria-describedby={open.length > 0 ? `${name}-why` : undefined}
            className={button("primary", "sm")}
          >
            {checklist.loading && <Spinner />}
            {t.showChecklist}
          </button>
          {open.length > 0 && (
            <span id={`${name}-why`} className="text-xs text-ink-muted">
              {t.answerAllFirst}
            </span>
          )}
        </div>
      )}

      {shown && open.length === 0 && (
        <div className="mt-4 border-t border-brand-200 pt-3">
          <ChecklistView checklist={checklist.data} />
          <div className="mt-3 flex flex-wrap items-center gap-3">
            {saving === "saved" ? (
              <>
                <p className="flex items-center gap-1.5 font-medium text-ok">
                  <CircleCheck aria-hidden className="h-4 w-4" />
                  {t.saved}
                </p>
                <Link href="/journeys" className={button("secondary", "sm")}>
                  {t.openJourney}
                </Link>
              </>
            ) : (
              <button
                type="button"
                onClick={save}
                disabled={saving === "busy"}
                className={button("secondary", "sm")}
              >
                {saving === "busy" ? <Spinner /> : <BookmarkPlus aria-hidden className="h-4 w-4" />}
                {t.saveJourney}
              </button>
            )}
          </div>
        </div>
      )}

      {error && (
        <p role="alert" className="mt-2 text-danger">
          {error}
        </p>
      )}
    </div>
  );
}
