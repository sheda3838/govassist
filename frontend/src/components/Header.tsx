"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Suspense } from "react";

import { useLanguage } from "@/components/LanguageProvider";
import { LANGS } from "@/lib/i18n";

export function Header() {
  const { lang, t, setLang } = useLanguage();

  return (
    <header className="border-b border-line bg-white">
      {/* Keyboard users can jump past the header to the page (WCAG 2.4.1). */}
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-50 focus:rounded-md focus:bg-brand-700 focus:px-3 focus:py-2 focus:text-white"
      >
        {t.skipToContent}
      </a>
      <div className="mx-auto flex max-w-4xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3">
        <Link href="/" className="flex items-center gap-2">
          <span
            aria-hidden
            className="grid h-8 w-8 place-items-center rounded-lg bg-brand-700 font-bold text-white"
          >
            G
          </span>
          <span className="text-lg font-semibold text-brand-800">GovAssist</span>
        </Link>

        {/* Which page is active is only known in the browser on pages like /journeys/[id]. */}
        <Suspense fallback={<NavLinks pathname="" />}>
          <ActiveNavLinks />
        </Suspense>

        <div role="group" aria-label={t.language} className="ml-auto flex rounded-md border border-line">
          {LANGS.map((l) => (
            <button
              key={l.code}
              type="button"
              lang={l.code}
              onClick={() => setLang(l.code)}
              aria-pressed={lang === l.code}
              className={`px-2.5 py-1 text-sm first:rounded-l-md last:rounded-r-md ${
                lang === l.code ? "bg-brand-700 text-white" : "text-ink-muted hover:bg-surface"
              }`}
            >
              {l.label}
            </button>
          ))}
        </div>
      </div>
    </header>
  );
}

function ActiveNavLinks() {
  return <NavLinks pathname={usePathname()} />;
}

function NavLinks({ pathname }: { pathname: string }) {
  const { t } = useLanguage();
  const nav = [
    { href: "/", label: t.navAsk, active: pathname === "/" },
    { href: "/services", label: t.navServices, active: pathname.startsWith("/services") },
    { href: "/journeys", label: t.navJourneys, active: pathname.startsWith("/journeys") },
  ];
  return (
    <nav aria-label={t.mainNav} className="flex flex-wrap gap-1">
      {nav.map((item) => (
        <Link
          key={item.href}
          href={item.href}
          aria-current={item.active ? "page" : undefined}
          className={`rounded-md px-3 py-1.5 text-sm font-medium ${
            item.active ? "bg-brand-50 text-brand-800" : "text-ink-muted hover:text-ink"
          }`}
        >
          {item.label}
        </Link>
      ))}
    </nav>
  );
}
