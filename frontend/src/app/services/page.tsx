"use client";

// Browse and search services (GA-019).
import { ChevronRight, MessageSquarePlus, Search } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import { useLanguage } from "@/components/LanguageProvider";
import { PageTitle } from "@/components/PageTitle";
import { ServiceIcon } from "@/components/ServiceIcon";
import { CardsSkeleton, ErrorBox, Skeleton } from "@/components/Status";
import { button } from "@/components/ui";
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
      <div>
        <h1 className="text-2xl font-bold text-brand-900 sm:text-3xl">{t.servicesTitle}</h1>
        <p className="mt-1 text-ink-muted">{t.tagline}</p>
      </div>

      <div className="relative">
        <Search aria-hidden className="pointer-events-none absolute top-1/2 left-4 h-5 w-5 -translate-y-1/2 text-ink-muted" />
        <input
          type="search"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={t.searchPlaceholder}
          aria-label={t.searchPlaceholder}
          className="w-full rounded-2xl border border-line bg-white py-3 pr-4 pl-12 shadow-sm focus:border-brand-500"
        />
      </div>

      {/* Same height while loading, so the list below doesn't jump when the chips arrive. */}
      <div className="flex min-h-9 flex-wrap gap-2" role="group" aria-label={t.servicesTitle}>
        {categories.data
          ? [{ slug: "", name: t.all, service_count: 0 }, ...categories.data].map((c) => (
              <button
                key={c.slug || "all"}
                type="button"
                aria-pressed={category === c.slug}
                onClick={() => setCategory(c.slug)}
                className={`rounded-full border px-4 py-1.5 text-sm font-medium transition-colors ${
                  category === c.slug
                    ? "border-brand-700 bg-brand-700 text-white shadow-sm"
                    : "border-line bg-white text-ink-muted hover:border-brand-500 hover:text-brand-800"
                }`}
              >
                {c.name}
              </button>
            ))
          : [4, 7, 9, 5, 8].map((w, i) => (
              <Skeleton key={i} className="h-9 rounded-full" style={{ width: `${w}rem` }} />
            ))}
      </div>

      {services.error ? (
        <ErrorBox error={services.error} onRetry={services.reload} />
      ) : !services.data ? (
        <CardsSkeleton />
      ) : services.data.items.length === 0 ? (
        <p className="rounded-2xl border border-dashed border-line bg-white py-10 text-center text-ink-muted">
          {t.noServices}
        </p>
      ) : (
        <ul className={`grid gap-4 sm:grid-cols-2 ${services.loading ? "opacity-60" : ""} transition-opacity`}>
          {services.data.items.map((s) => (
            <li
              key={s.slug}
              className="group flex flex-col gap-3 rounded-2xl border border-line bg-white p-5 shadow-sm transition hover:-translate-y-0.5 hover:border-brand-200 hover:shadow-md"
            >
              <div className="flex items-start gap-3">
                <span className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-brand-50 text-brand-700">
                  <ServiceIcon slug={s.slug} />
                </span>
                <div className="min-w-0">
                  <h2 className="font-semibold text-brand-900">{s.name}</h2>
                  <p className="text-sm text-ink-muted">{s.agency}</p>
                </div>
              </div>
              <p className="flex-1 text-sm">{s.summary}</p>
              <div className="flex flex-wrap gap-2">
                <Link href={`/services/${s.slug}`} className={button("primary", "sm")}>
                  {t.viewDetails}
                  <ChevronRight aria-hidden className="h-4 w-4" />
                  <span className="sr-only">: {s.name}</span>
                </Link>
                {/* A fresh chat about only this service, with its own suggested questions. */}
                <Link href={`/?service=${s.slug}`} className={button("secondary", "sm")}>
                  <MessageSquarePlus aria-hidden className="h-4 w-4" />
                  {t.askShort}
                  <span className="sr-only">: {s.name}</span>
                </Link>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
