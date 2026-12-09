"use client";

/**
 * The chat assistant (GA-021, GA-027): streams the answer word by word, then shows the official
 * sources. Sources come from the backend's tool results, never from the model's text.
 */
import {
  CircleCheck,
  MessageSquarePlus,
  SendHorizontal,
  Sparkles,
  Square,
} from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";

import { ChatChecklist } from "@/components/ChatChecklist";
import { useDialog } from "@/components/Dialog";
import { ExternalLink } from "@/components/ExternalLink";
import { useLanguage } from "@/components/LanguageProvider";
import { Mascot } from "@/components/Mascot";
import { ServiceIcon } from "@/components/ServiceIcon";
import { Spinner } from "@/components/Status";
import { button } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { ApiError, askAssistant, createJourney, getService } from "@/lib/api";
import { DICTIONARIES } from "@/lib/i18n";
import { scriptLang } from "@/lib/lang";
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
  const { lang, t, setLang } = useLanguage();
  const { toast } = useDialog();
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const abort = useRef<AbortController | null>(null);
  const bottom = useRef<HTMLDivElement>(null);
  const box = useRef<HTMLTextAreaElement>(null);
  // In a chat about one service, show its name and its own suggested questions.
  const service = useApi(
    () => (serviceSlug ? getService(serviceSlug, lang) : Promise.resolve(null)),
    [serviceSlug, lang],
  );
  const suggestions = (serviceSlug && t.serviceSuggestions[serviceSlug]) || t.suggestions;

  // The question box grows with the text (up to a limit, then it scrolls).
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 200)}px`;
  }, [input]);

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

    // Answer in the language the question is written in. A question in Sinhala or Tamil script
    // switches the site too, so the answer, its question buttons and the page all match.
    const answerLang = scriptLang(question) ?? lang;
    if (answerLang !== lang) {
      setLang(answerLang);
      toast(DICTIONARIES[answerLang].languageSwitched);
    }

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
        { question, lang: answerLang, history, ...(serviceSlug ? { service_slug: serviceSlug } : {}) },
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
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-brand-200 bg-white px-4 py-3 shadow-sm">
          <p className="flex min-w-0 items-center gap-2 text-sm">
            <span className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-brand-50 text-brand-700">
              <ServiceIcon slug={serviceSlug} className="h-4 w-4" />
            </span>
            <span className="text-ink-muted">{t.askingAbout}:</span>
            <Link href={`/services/${serviceSlug}`} className="font-semibold text-brand-800 hover:underline">
              {service.data?.name ?? serviceSlug}
            </Link>
          </p>
          <Link href="/" className={button("ghost", "sm")}>
            <Sparkles aria-hidden className="h-4 w-4" />
            {t.askAboutAll}
          </Link>
        </div>
      )}

      {empty ? (
        <section className="flex flex-1 flex-col items-center justify-center gap-4 py-10 text-center">
          <div className="relative">
            <div aria-hidden className="absolute inset-0 -z-10 scale-150 rounded-full bg-brand-100 blur-2xl" />
            <Mascot size={88} mood="think" />
          </div>
          <h1 className="text-3xl font-bold tracking-tight text-brand-900 sm:text-4xl">{t.welcome}</h1>
          <p className="max-w-xl text-ink-muted">{t.welcomeHelp}</p>
          <ul className="mt-2 flex max-w-2xl flex-wrap justify-center gap-2">
            {suggestions.map((s) => (
              <li key={s}>
                <button
                  type="button"
                  onClick={() => ask(s)}
                  className="rounded-full border border-brand-200 bg-white px-4 py-2 text-sm text-brand-800 shadow-sm transition hover:-translate-y-0.5 hover:border-brand-500 hover:shadow"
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
              <div
                key={i}
                className="max-w-[85%] self-end rounded-2xl rounded-br-sm bg-brand-700 px-4 py-2.5 break-words whitespace-pre-wrap text-white shadow-sm motion-safe:animate-pop"
              >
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
        className="sticky bottom-0 mt-2 bg-gradient-to-t from-surface via-surface to-surface/0 pt-3 pb-2"
      >
        <div className="flex items-end gap-2 rounded-2xl border border-line bg-white p-2 shadow-md transition-shadow focus-within:border-brand-500 focus-within:ring-4 focus-within:ring-brand-500/20">
          <label htmlFor="question" className="sr-only">
            {t.askPlaceholder}
          </label>
          <textarea
            id="question"
            ref={box}
            rows={1}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              // Enter sends; Shift+Enter is a new line. Not while an input method (used for
              // Sinhala and Tamil) is still composing a letter.
              if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault();
                ask(input);
              }
            }}
            maxLength={1000}
            placeholder={t.askPlaceholder}
            autoComplete="off"
            aria-describedby="question-hint"
            className="max-h-[200px] min-w-0 flex-1 resize-none bg-transparent px-3 py-2 leading-6 focus:outline-none"
          />
          {busy ? (
            <button type="button" onClick={() => abort.current?.abort()} className={button("secondary")}>
              <Square aria-hidden className="h-4 w-4 fill-current" />
              {t.stop}
            </button>
          ) : (
            <button type="submit" disabled={!input.trim()} className={button("primary")}>
              {t.send}
              <SendHorizontal aria-hidden className="h-4 w-4" />
            </button>
          )}
        </div>
        <div className="flex items-center justify-between gap-4 px-1 pt-2 text-xs text-ink-muted">
          <p id="question-hint">{t.inputHint}</p>
          {!empty && !busy && (
            <button type="button" onClick={() => setMessages([])} className={button("ghost", "sm", "shrink-0")}>
              <MessageSquarePlus aria-hidden className="h-4 w-4" />
              {t.newChat}
            </button>
          )}
        </div>
      </form>
    </div>
  );
}

function AssistantMessage({ message: m }: { message: Extract<Message, { role: "assistant" }> }) {
  const { t } = useLanguage();
  return (
    <div className="flex max-w-[92%] items-start gap-2 self-start motion-safe:animate-pop">
    <Mascot size={32} mood={m.streaming ? "think" : "still"} className="mt-1 shrink-0" />
    <article className="min-w-0 flex-1 rounded-2xl rounded-tl-sm border border-line bg-white px-4 py-3 shadow-sm">
      {m.content ? (
        <div className="prose-answer">
          <ReactMarkdown>{hideRefs(m.content)}</ReactMarkdown>
        </div>
      ) : (
        m.streaming && (
            // The dot pulses, not the text: fading text would drop below the contrast minimum.
            <p className="flex items-center gap-2 text-ink-muted">
              <span aria-hidden className="flex gap-1">
                {[0, 150, 300].map((delay) => (
                  <span
                    key={delay}
                    className="h-2 w-2 rounded-full bg-brand-500 motion-safe:animate-bounce"
                    style={{ animationDelay: `${delay}ms` }}
                  />
                ))}
              </span>
              {t.thinking}
            </p>
          )
      )}

      {m.error && <p className="mt-2 text-sm text-danger">{m.error}</p>}

      {m.fallback && m.contact && (
        <div className="mt-3 rounded-xl border border-accent-400/40 bg-accent-100 p-3 text-sm">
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
    </div>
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
    <div className="mt-3 rounded-xl border border-brand-200 bg-brand-50 p-3 text-sm">
      {state === "saved" ? (
        <div className="flex flex-wrap items-center gap-3">
          <p className="flex items-center gap-1.5 font-medium text-ok">
            <CircleCheck aria-hidden className="h-4 w-4" />
            {t.journeyStarted}
          </p>
          <Link href="/journeys" className={button("secondary", "sm")}>
            {t.openJourney}
          </Link>
        </div>
      ) : (
        <>
          <p className="mb-2">{t.chatJourney}</p>
          <button
            type="button"
            onClick={start}
            disabled={state === "busy"}
            className={button("primary", "sm")}
          >
            {state === "busy" && <Spinner />}
            {t.startJourney}
          </button>
          {state === "error" && <p className="mt-2 text-danger">{t.errorGeneric}</p>}
        </>
      )}
    </div>
  );
}
