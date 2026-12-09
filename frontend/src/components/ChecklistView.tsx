"use client";

/**
 * Documents and steps for one service. Used on the service page (read-only) and in
 * My journeys, where the citizen ticks items off. Ticks are stored by id, never by position.
 */
import { FileText, Info } from "lucide-react";

import { useLanguage } from "@/components/LanguageProvider";
import type { Checklist } from "@/lib/types";

type Ticks = {
  documents: string[];
  steps: string[];
  onToggle: (kind: "documents" | "steps", id: string) => void;
};

export function ChecklistView({ checklist, ticks }: { checklist: Checklist; ticks?: Ticks }) {
  const { t } = useLanguage();

  const box = (kind: "documents" | "steps", id: string, label: string) =>
    ticks ? (
      <input
        type="checkbox"
        checked={ticks[kind].includes(id)}
        onChange={() => ticks.onToggle(kind, id)}
        aria-label={label}
        className="mt-0.5 h-7 w-7 shrink-0 cursor-pointer accent-brand-700"
      />
    ) : null;

  return (
    <div className="flex flex-col gap-5">
      <section>
        <h3 className="mb-2 flex items-center gap-2 font-semibold text-brand-900">
          <FileText aria-hidden className="h-4 w-4 text-brand-600" />
          {t.documents}
        </h3>
        <ul className="flex flex-col gap-2">
          {checklist.documents.map((d) => (
            <li key={d.id} className="flex gap-3 rounded-xl border border-line bg-white p-3 shadow-sm">
              {box("documents", d.id, d.name)}
              <div>
                <p className="font-medium">
                  {d.name}{" "}
                  <span
                    className={`ml-1 rounded-full px-2 py-0.5 text-xs font-medium ${
                      d.required ? "bg-brand-50 text-brand-800" : "bg-accent-100 text-accent-700"
                    }`}
                  >
                    {d.required ? t.required : t.ifApplies}
                  </span>
                </p>
                {d.description && <p className="text-sm text-ink-muted">{d.description}</p>}
              </div>
            </li>
          ))}
        </ul>
      </section>

      <section>
        <h3 className="mb-2 font-semibold text-brand-900">{t.steps}</h3>
        <ol className="flex flex-col gap-2">
          {checklist.steps.map((s) => (
            <li key={s.id} className="flex gap-3 rounded-xl border border-line bg-white p-3 shadow-sm">
              {box("steps", s.id, s.title)}
              <span
                aria-hidden
                className="grid h-6 w-6 shrink-0 place-items-center rounded-full bg-brand-700 text-xs font-semibold text-white"
              >
                {s.order}
              </span>
              <div>
                <p className="font-medium">{s.title}</p>
                {s.detail && <p className="text-sm text-ink-muted">{s.detail}</p>}
              </div>
            </li>
          ))}
        </ol>
      </section>

      {checklist.notes && checklist.notes.length > 0 && (
        <section className="rounded-xl border border-accent-400/40 bg-accent-100 p-4">
          <h3 className="mb-1 flex items-center gap-2 font-semibold text-accent-700">
            <Info aria-hidden className="h-4 w-4" />
            {t.notes}
          </h3>
          <ul className="list-disc space-y-1 pl-5 text-sm">
            {checklist.notes.map((n) => (
              <li key={n}>{n}</li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
