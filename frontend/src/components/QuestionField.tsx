"use client";

// One personalising question (yes/no or a choice), shown as buttons.
import { Check } from "lucide-react";

import { useLanguage } from "@/components/LanguageProvider";
import type { Question } from "@/lib/types";

export function QuestionField({
  question: q,
  value,
  onChange,
  name = q.id,
}: {
  question: Question;
  value: boolean | string | undefined;
  onChange: (id: string, value: boolean | string) => void;
  /** Radio group name; must be unique on the page (e.g. prefix with the service). */
  name?: string;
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
            className={`inline-flex cursor-pointer items-center gap-1.5 rounded-xl border px-3.5 py-1.5 text-sm transition-colors has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-accent-500 ${
              value === o.value
                ? "border-brand-700 bg-brand-700 font-medium text-white shadow-sm"
                : "border-line bg-white hover:border-brand-500 hover:bg-brand-50"
            }`}
          >
            <input
              type="radio"
              name={name}
              checked={value === o.value}
              onChange={() => onChange(q.id, o.value)}
              className="sr-only"
            />
            {value === o.value && <Check aria-hidden className="h-4 w-4" />}
            {o.label}
          </label>
        ))}
      </div>
    </fieldset>
  );
}
