"use client";

// Browse and search services (GA-019).
import Link from "next/link";
import { useEffect, useState } from "react";

import { useLanguage } from "@/components/LanguageProvider";
import { PageTitle } from "@/components/PageTitle";
import { ErrorBox, Loading } from "@/components/Status";
import { useApi } from "@/components/useApi";
import { getCategories, searchServices } from "@/lib/api";

export default function ServicesPage() {
  const { lang, t } = useLanguage();
  const [input, setInput] = useState("");
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("");

  // Search after the citizen stops typing, not on every key press.
  useEffect(() => {
    const timer = setTimeout(() => setQuery(input.trim()), 300);
    return () => clearTimeout(timer);
  }, [input]);

  const categories = useApi(() => getCategories(lang), [lang]);
  const services = useApi(() => searchServices(lang, query, category), [lang, query, category]);

  return (
    <div className="flex flex-col gap-5">
      <PageTitle>{t.servicesTitle}</PageTitle>
      <h1 className="text-2xl font-semibold text-brand-800">{t.servicesTitle}</h1>

      <input
        type="search"
        value={input}
        onChange={(e) => setInput(e.target.value)}
        placeholder={t.searchPlaceholder}
        aria-label={t.searchPlaceholder}
        className="rounded-xl border border-line bg-white px-4 py-3 shadow-sm"
      />

      {categories.data && (
        <div className="flex flex-wrap gap-2" role="group" aria-label={t.servicesTitle}>
          {[{ slug: "", name: t.all, service_count: 0 }, ...categories.data].map((c) => (
            <button
              key={c.slug || "all"}
              type="button"
              aria-pressed={category === c.slug}
              onClick={() => setCategory(c.slug)}
              className={`rounded-full border px-3 py-1 text-sm ${
                category === c.slug
                  ? "border-brand-700 bg-brand-700 text-white"
                  : "border-line bg-white text-ink-muted hover:text-ink"
              }`}
            >
              {c.name}
            </button>
          ))}
        </div>
      )}

      {services.error ? (
        <ErrorBox error={services.error} onRetry={services.reload} />
      ) : services.loading && !services.data ? (
        <Loading />
      ) : services.data?.items.length === 0 ? (
        <p className="py-8 text-center text-ink-muted">{t.noServices}</p>
      ) : (
        <ul className="grid gap-3 sm:grid-cols-2">
          {services.data?.items.map((s) => (
            <li key={s.slug}>
              <Link
                href={`/services/${s.slug}`}
                className="flex h-full flex-col gap-1 rounded-xl border border-line bg-white p-4 shadow-sm hover:border-brand-500"
              >
                <span className="font-semibold text-brand-800">{s.name}</span>
                <span className="text-sm text-ink-muted">{s.agency}</span>
                <span className="mt-1 text-sm">{s.summary}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
