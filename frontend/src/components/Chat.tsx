"use client";

/**
 * The chat assistant (GA-021, GA-027): streams the answer word by word, then shows the official
 * sources. Sources come from the backend's tool results, never from the model's text.
 */
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";

import { ChatChecklist } from "@/components/ChatChecklist";
import { ExternalLink } from "@/components/ExternalLink";
import { useLanguage } from "@/components/LanguageProvider";
import { ApiError, askAssistant, createJourney } from "@/lib/api";
import { hideRefs } from "@/lib/refs";
import type { ChatTurn, ChecklistOffer, Citation, Office, PlanRequest } from "@/lib/types";

type Message =
  | { role: "user"; content: string }
  | {
      role: "assistant";
      content: string;
      citations: Citation[];
      fallback?: boolean;
      contact?: Office;
      journey?: PlanRequest;
      personalise?: ChecklistOffer;
      error?: string;
      streaming?: boolean;
    };

const MAX_HISTORY = 10; // the API accepts up to 10 earlier turns

export function Chat({ serviceSlug }: { serviceSlug?: string }) {
  const { lang, t } = useLanguage();
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const abort = useRef<AbortController | null>(null);
  const bottom = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    bottom.current?.scrollIntoView({ behavior: still ? "auto" : "smooth", block: "end" });
  }, [messages]);

  useEffect(() => () => abort.current?.abort(), []);

  /** Updates the last message (the assistant's answer being written). */
  const patchLast = (patch: Partial<Extract<Message, { role: "assistant" }>>) =>
    setMessages((all) => {
      const last = all[all.length - 1];
      if (last?.role !== "assistant") return all;
      return [...all.slice(0, -1), { ...last, ...patch }];
    });

  async function ask(question: string) {
    question = question.trim();
    if (!question || busy) return;

    const history: ChatTurn[] = messages
      .filter((m) => m.content && !(m.role === "assistant" && m.error))
      .map((m) => ({ role: m.role, content: m.content }))
      .slice(-MAX_HISTORY);

    setInput("");
    setBusy(true);
    setMessages((all) => [
      ...all,
      { role: "user", content: question },
      { role: "assistant", content: "", citations: [], streaming: true },
    ]);

    const controller = new AbortController();
    abort.current = controller;
    let text = "";
    try {
      const answer = await askAssistant(
        { question, lang, history, ...(serviceSlug ? { service_slug: serviceSlug } : {}) },
        {
          onToken: (token) => {
            text += token;
            patchLast({ content: text });
          },
          onCitations: (citations) => patchLast({ citations }),
        },
        controller.signal,
      );
      patchLast({
        content: answer.answer,
        citations: answer.citations,
        fallback: answer.fallback,
        contact: answer.contact,
        journey: answer.journey,
        personalise: answer.personalise,
        streaming: false,
      });
    } catch (e) {
      if (controller.signal.aborted) patchLast({ streaming: false });
      else patchLast({ streaming: false, error: e instanceof ApiError ? e.message : t.errorGeneric });
    } finally {
      setBusy(false);
      abort.current = null;
    }
  }

  const empty = messages.length === 0;
  // Read to screen readers once, when the answer is complete: announcing the list while it
  // streams would read the growing answer again after every few words (WCAG 4.1.3).
  const last = messages.at(-1);
  const announce =
    last?.role !== "assistant"
      ? ""
      : last.streaming
        ? t.thinking
        : [last.content && hideRefs(last.content).replace(/[*_#`>]/g, ""), last.error]
            .filter(Boolean)
            .join(" ");

  return (
    <div className="flex flex-1 flex-col">
      {serviceSlug && (
        <p className="mb-3 text-sm text-ink-muted">
          {t.askingAbout}:{" "}
          <Link href={`/services/${serviceSlug}`} className="font-medium text-brand-700 underline">
            {serviceSlug}
          </Link>
        </p>
      )}

      {empty ? (
        <section className="flex flex-1 flex-col items-center justify-center gap-4 py-10 text-center">
          <h1 className="text-2xl font-semibold text-brand-800 sm:text-3xl">{t.welcome}</h1>
          <p className="max-w-xl text-ink-muted">{t.welcomeHelp}</p>
          <ul className="mt-2 flex flex-wrap justify-center gap-2">
            {t.suggestions.map((s) => (
              <li key={s}>
                <button
                  type="button"
                  onClick={() => ask(s)}
                  className="rounded-full border border-brand-200 bg-white px-4 py-2 text-sm text-brand-800 hover:bg-brand-50"
                >
                  {s}
                </button>
              </li>
            ))}
          </ul>
        </section>
      ) : (
        <div className="flex flex-1 flex-col gap-4 pb-4">
          <h1 className="sr-only">{t.welcome}</h1>
          {messages.map((m, i) =>
            m.role === "user" ? (
              <div key={i} className="self-end rounded-2xl rounded-br-sm bg-brand-700 px-4 py-2.5 text-white">
                {m.content}
              </div>
            ) : (
              <AssistantMessage key={i} message={m} />
            ),
          )}
          <div ref={bottom} />
        </div>
      )}

      <p role="status" className="sr-only">
        {announce}
      </p>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          ask(input);
        }}
        className="sticky bottom-0 mt-2 flex gap-2 bg-surface pt-2 pb-1"
      >
        <label htmlFor="question" className="sr-only">
          {t.askPlaceholder}
        </label>
        <input
          id="question"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          maxLength={1000}
          placeholder={t.askPlaceholder}
          autoComplete="off"
          className="min-w-0 flex-1 rounded-xl border border-line bg-white px-4 py-3 shadow-sm"
        />
        {busy ? (
          <button
            type="button"
            onClick={() => abort.current?.abort()}
            className="rounded-xl border border-line bg-white px-4 font-medium text-ink"
          >
            {t.stop}
          </button>
        ) : (
          <button
            type="submit"
            disabled={!input.trim()}
            className="rounded-xl bg-brand-700 px-5 font-medium text-white hover:bg-brand-800 disabled:opacity-50"
          >
            {t.send}
          </button>
        )}
      </form>

      <div className="flex items-center justify-between gap-4 pt-2 text-xs text-ink-muted">
        <p>{t.disclaimer}</p>
        {!empty && !busy && (
          <button type="button" onClick={() => setMessages([])} className="shrink-0 underline">
            {t.newChat}
          </button>
        )}
      </div>
    </div>
  );
}

function AssistantMessage({ message: m }: { message: Extract<Message, { role: "assistant" }> }) {
  const { t } = useLanguage();
  return (
    <article className="max-w-[90%] self-start rounded-2xl rounded-bl-sm border border-line bg-white px-4 py-3 shadow-sm">
      {m.content ? (
        <div className="prose-answer">
          <ReactMarkdown>{hideRefs(m.content)}</ReactMarkdown>
        </div>
      ) : (
        m.streaming && (
            // The dot pulses, not the text: fading text would drop below the contrast minimum.
            <p className="text-ink-muted">
              <span aria-hidden className="mr-2 inline-block text-brand-500 motion-safe:animate-pulse">
                ●
              </span>
              {t.thinking}
            </p>
          )
      )}

      {m.error && <p className="mt-2 text-sm text-danger">{m.error}</p>}

      {m.fallback && m.contact && (
        <div className="mt-3 rounded-lg bg-accent-100 p-3 text-sm">
          <p className="font-medium text-accent-700">{t.notSure}</p>
          <p className="mt-1 font-medium">{m.contact.name}</p>
          <p>{m.contact.address}</p>
          {m.contact.phone && <p>{m.contact.phone}</p>}
          {m.contact.hours && <p className="text-ink-muted">{m.contact.hours}</p>}
        </div>
      )}

      {m.personalise && !m.streaming && <ChatChecklist offer={m.personalise} />}

      {m.journey && !m.streaming && <StartJourney journey={m.journey} />}

      {m.citations.length > 0 && (
        <div className="mt-3 border-t border-line pt-2">
          <p className="text-xs font-semibold tracking-wide text-ink-muted uppercase">{t.sources}</p>
          <ul className="mt-1 space-y-1">
            {m.citations.map((c) => (
              <li key={c.url} className="text-sm">
                <ExternalLink href={c.url} className="text-brand-700 underline">
                  {c.title}
                </ExternalLink>{" "}
                <span className="text-xs text-ink-muted">({new URL(c.url).hostname})</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </article>
  );
}

/** The planner's journey behind this answer (GA-048): saved only when the citizen clicks. */
function StartJourney({ journey }: { journey: PlanRequest }) {
  const { t } = useLanguage();
  const [state, setState] = useState<"idle" | "busy" | "saved" | "error">("idle");

  async function start() {
    setState("busy");
    try {
      await createJourney(journey);
      setState("saved");
    } catch {
      setState("error");
    }
  }

  return (
    <div className="mt-3 rounded-lg border border-brand-200 bg-brand-50 p-3 text-sm">
      {state === "saved" ? (
        <p className="text-ok">
          ✓ {t.journeyStarted} ·{" "}
          <Link href="/journeys" className="font-medium underline">
            {t.openJourney}
          </Link>
        </p>
      ) : (
        <>
          <p className="mb-2">{t.chatJourney}</p>
          <button
            type="button"
            onClick={start}
            disabled={state === "busy"}
            className="rounded-lg bg-brand-700 px-3 py-1.5 font-medium text-white hover:bg-brand-800 disabled:opacity-50"
          >
            {t.startJourney}
          </button>
          {state === "error" && <p className="mt-2 text-danger">{t.errorGeneric}</p>}
        </>
      )}
    </div>
  );
}
