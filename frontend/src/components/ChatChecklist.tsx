"use client";

/**
 * The service's own questions as buttons under a chat answer, then the personal checklist.
 *
 * The questions come from the official data (not the model's wording), and only the ones that
 * still change the checklist are asked: a follow-up appears when an answer makes it matter.
 * The checklist is built by the API directly, without another model call. Answering is
 * optional: the citizen can ignore this and keep chatting.
 */
import Link from "next/link";
import { useId, useRef, useState } from "react";

import { ChecklistView } from "@/components/ChecklistView";
import { useLanguage } from "@/components/LanguageProvider";
import { QuestionField } from "@/components/QuestionField";
import { useApi } from "@/components/useApi";
import { ApiError, buildChecklist, createApplication, getService } from "@/lib/api";
import type { Answers, ChecklistOffer } from "@/lib/types";

export function ChatChecklist({ offer }: { offer: ChecklistOffer }) {
  const { lang, t } = useLanguage();
  const slug = offer.service_slug;
  const name = useId(); // radio groups must be unique on the page (several answers may ask)
  const [answers, setAnswers] = useState<Answers>(offer.answers ?? {});
  const [shown, setShown] = useState(false);
  const [saving, setSaving] = useState<"idle" | "busy" | "saved">("idle");
  const [error, setError] = useState("");
  // Questions asked from the start; any other one is a follow-up that an answer revealed.
  const firstOpen = useRef<string[] | null>(null);

  const service = useApi(() => getService(slug, lang), [slug, lang]);
  const checklist = useApi(
    () => buildChecklist(slug, answers, lang),
    [slug, lang, JSON.stringify(answers)],
  );

  if (!service.data || !checklist.data) return null;
  const open = checklist.data.open_questions ?? [];
  const known = offer.answers ?? {};
  // Ask the open questions; keep showing the ones answered here, so they can be changed.
  const visible = service.data.questions.filter(
    (q) => open.includes(q.id) || (q.id in answers && !(q.id in known)),
  );
  if (visible.length === 0) return null;
  const complete = open.length === 0;

  function answer(id: string, value: boolean | string) {
    // Before the first click, `open` still reflects the chat's answers: those are the first
    // questions. Any question asked later is a follow-up that an answer revealed.
    firstOpen.current ??= open;
    const first = firstOpen.current;
    setSaving("idle");
    setAnswers((current) => {
      const next = { ...current, [id]: value };
      // Changing a first question drops follow-up answers: they may no longer apply, and
      // they come back (unanswered) if they still do.
      if (first.includes(id)) {
        for (const q of Object.keys(next)) if (!first.includes(q) && !(q in known)) delete next[q];
      }
      return next;
    });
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
    <div className="mt-3 rounded-lg border border-brand-200 bg-brand-50 p-3 text-sm">
      <p className="font-medium text-brand-800">{t.chatQuestionsTitle}</p>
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
            aria-describedby={complete ? undefined : `${name}-why`}
            className="rounded-lg bg-brand-700 px-3 py-1.5 font-medium text-white hover:bg-brand-800 disabled:opacity-50"
          >
            {t.showChecklist}
          </button>
          {!complete && (
            <span id={`${name}-why`} className="text-xs text-ink-muted">
              {t.answerAllFirst}
            </span>
          )}
        </div>
      )}

      {shown && complete && (
        <div className="mt-4 border-t border-brand-200 pt-3">
          <ChecklistView checklist={checklist.data} />
          <div className="mt-3 flex flex-wrap items-center gap-3">
            {saving === "saved" ? (
              <p className="text-ok">
                ✓ {t.saved} ·{" "}
                <Link href="/journeys" className="font-medium underline">
                  {t.openJourney}
                </Link>
              </p>
            ) : (
              <button
                type="button"
                onClick={save}
                disabled={saving === "busy"}
                className="rounded-lg border border-brand-700 bg-white px-3 py-1.5 font-medium text-brand-700 disabled:opacity-50"
              >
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
