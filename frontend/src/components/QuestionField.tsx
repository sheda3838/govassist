"use client";

// One personalising question (yes/no or a choice), shown as buttons.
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
            className={`cursor-pointer rounded-lg border px-3 py-1.5 text-sm has-focus-visible:outline-3 has-focus-visible:outline-accent-500 ${
              value === o.value ? "border-brand-700 bg-brand-700 text-white" : "border-line bg-white"
            }`}
          >
            <input
              type="radio"
              name={name}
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
