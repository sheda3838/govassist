"use client";

import { useRef, useState } from "react";

import { useApi } from "@/components/useApi";
import { buildChecklist } from "@/lib/api";
import type { Answers, Lang } from "@/lib/types";

/**
 * A service's questions, asked one level at a time, and the checklist they give.
 *
 * The backend says which questions are still open (only those that change the checklist), so
 * a follow-up such as "Do the parents have passports?" only appears after "Under 16".
 * `complete` is true when nothing is open and the checklist shown matches the answers.
 */
export function useQuestionFlow(slug: string, lang: Lang, known: Answers = {}) {
  const [answers, setAnswers] = useState<Answers>(known);
  // Questions asked from the start; any other one is a follow-up that an answer revealed.
  const firstOpen = useRef<string[] | null>(null);
  const checklist = useApi(
    () => buildChecklist(slug, answers, lang),
    [slug, lang, JSON.stringify(answers)],
  );
  const open = checklist.data?.open_questions ?? [];
  const complete = !!checklist.data && !checklist.loading && open.length === 0;

  function answer(id: string, value: boolean | string) {
    // Before the first click, `open` still reflects the starting answers: those are the
    // first questions.
    firstOpen.current ??= open;
    const first = firstOpen.current;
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

  return { answers, answer, checklist, open, complete };
}
