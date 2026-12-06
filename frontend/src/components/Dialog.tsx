"use client";

/**
 * In-app pop-ups instead of the browser's confirm() and alerts: a confirmation dialog in the
 * GovAssist style, and short toast messages after an action.
 *
 *   const { confirm, toast } = useDialog();
 *   if (await confirm({ title, message, action: t.remove, danger: true })) { ...; toast(t.removed); }
 *
 * The dialog is a native <dialog> opened with showModal(), so the browser keeps keyboard focus
 * inside it, Escape cancels, and the page behind can't be used (accessibility, GA-031).
 */
import { CircleCheck, TriangleAlert, X } from "lucide-react";
import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";

import { useLanguage } from "@/components/LanguageProvider";
import { Mascot } from "@/components/Mascot";
import { button } from "@/components/ui";

type Ask = { title: string; message?: string; action: string; danger?: boolean };
type Toast = { id: number; text: string; kind: "ok" | "error" };
type DialogApi = {
  confirm: (ask: Ask) => Promise<boolean>;
  toast: (text: string, kind?: Toast["kind"]) => void;
};

const DialogContext = createContext<DialogApi | null>(null);

export function useDialog() {
  const api = useContext(DialogContext);
  if (!api) throw new Error("useDialog must be used inside DialogProvider");
  return api;
}

export function DialogProvider({ children }: { children: React.ReactNode }) {
  const { t } = useLanguage();
  const [ask, setAsk] = useState<Ask | null>(null);
  const [toasts, setToasts] = useState<Toast[]>([]);
  const answer = useRef<((ok: boolean) => void) | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const nextId = useRef(0);

  useEffect(() => {
    if (ask && !dialog.current?.open) dialog.current?.showModal();
  }, [ask]);

  const confirm = useCallback(
    (next: Ask) =>
      new Promise<boolean>((resolve) => {
        answer.current?.(false); // a dialog still open counts as cancelled
        answer.current = resolve;
        setAsk(next);
      }),
    [],
  );

  const close = (ok: boolean) => {
    dialog.current?.close();
    answer.current?.(ok);
    answer.current = null;
    setAsk(null);
  };

  const dismiss = useCallback((id: number) => setToasts((all) => all.filter((x) => x.id !== id)), []);
  const toast = useCallback(
    (text: string, kind: Toast["kind"] = "ok") => {
      const id = ++nextId.current;
      setToasts((all) => [...all, { id, text, kind }]);
      setTimeout(() => dismiss(id), 4000);
    },
    [dismiss],
  );

  return (
    <DialogContext value={{ confirm, toast }}>
      {children}

      <dialog
        ref={dialog}
        aria-labelledby="dialog-title"
        aria-describedby={ask?.message ? "dialog-message" : undefined}
        onCancel={(e) => {
          e.preventDefault();
          close(false);
        }}
        // A click on the dimmed backdrop (outside the box) cancels.
        onClick={(e) => e.target === dialog.current && close(false)}
        className="m-auto w-[calc(100%-2rem)] max-w-sm rounded-2xl border-0 bg-white p-0 text-ink shadow-2xl backdrop:bg-brand-900/45 backdrop:backdrop-blur-sm open:motion-safe:animate-pop"
      >
        {ask && (
          <div className="p-6">
            <div
              className={`mb-4 grid h-12 w-12 place-items-center rounded-full ${
                ask.danger ? "bg-danger/10 text-danger" : "bg-brand-50"
              }`}
            >
              {ask.danger ? <TriangleAlert aria-hidden className="h-6 w-6" /> : <Mascot size={34} />}
            </div>
            <h2 id="dialog-title" className="text-lg font-semibold text-brand-900">
              {ask.title}
            </h2>
            {ask.message && (
              <p id="dialog-message" className="mt-1 text-sm text-ink-muted">
                {ask.message}
              </p>
            )}
            <div className="mt-6 flex flex-wrap justify-end gap-2">
              {/* Cancel gets focus first: the safe choice if Enter is pressed by habit. */}
              <button type="button" autoFocus onClick={() => close(false)} className={button("secondary")}>
                {t.cancel}
              </button>
              <button
                type="button"
                onClick={() => close(true)}
                className={
                  ask.danger
                    ? button("primary", "md", "bg-danger hover:bg-[#8f1c13]")
                    : button("primary")
                }
              >
                {ask.action}
              </button>
            </div>
          </div>
        )}
      </dialog>

      <div
        role="status"
        aria-live="polite"
        className="pointer-events-none fixed inset-x-0 bottom-4 z-50 flex flex-col items-center gap-2 px-4 sm:items-end"
      >
        {toasts.map((x) => (
          <div
            key={x.id}
            className="pointer-events-auto flex items-center gap-2 rounded-xl border border-line bg-white py-2.5 pr-2 pl-3 text-sm shadow-lg motion-safe:animate-pop"
          >
            {x.kind === "ok" ? (
              <CircleCheck aria-hidden className="h-5 w-5 text-ok" />
            ) : (
              <TriangleAlert aria-hidden className="h-5 w-5 text-danger" />
            )}
            <span>{x.text}</span>
            <button
              type="button"
              onClick={() => dismiss(x.id)}
              aria-label={t.close}
              className="rounded-lg p-1 text-ink-muted hover:bg-surface"
            >
              <X aria-hidden className="h-4 w-4" />
            </button>
          </div>
        ))}
      </div>
    </DialogContext>
  );
}
