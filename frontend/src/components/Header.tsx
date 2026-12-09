"use client";

import { Compass, MessageCircle, Route } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Suspense, useEffect } from "react";

import { useLanguage } from "@/components/LanguageProvider";
import { Logo } from "@/components/Mascot";
import { prefetchCatalogue } from "@/lib/api";
import { LANGS } from "@/lib/i18n";

export function Header() {
  const { lang, t, setLang } = useLanguage();
  // Warm up the catalogue on any page, so Services and its categories open without a wait.
  useEffect(() => prefetchCatalogue(lang), [lang]);

  return (
    <header className="sticky top-0 z-40 border-b border-line bg-white/90 backdrop-blur">
      {/* Keyboard users can jump past the header to the page (WCAG 2.4.1). */}
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-50 focus:rounded-md focus:bg-brand-700 focus:px-3 focus:py-2 focus:text-white"
      >
        {t.skipToContent}
      </a>
      <div className="mx-auto flex max-w-5xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-2.5">
        <Link href="/" aria-label="GovAssist" className="rounded-lg">
          <Logo />
        </Link>

        {/* Which page is active is only known in the browser on pages like /journeys/[id]. */}
        <Suspense fallback={<NavLinks pathname="" />}>
          <ActiveNavLinks />
        </Suspense>

        <div
          role="group"
          aria-label={t.language}
          className="ml-auto flex rounded-xl border border-line bg-surface p-0.5"
        >
          {LANGS.map((l) => (
            <button
              key={l.code}
              type="button"
              lang={l.code}
              onClick={() => setLang(l.code)}
              aria-pressed={lang === l.code}
              className={`rounded-lg px-2.5 py-1 text-sm transition-colors ${
                lang === l.code
                  ? "bg-brand-700 font-medium text-white shadow-sm"
                  : "text-ink-muted hover:bg-white hover:text-brand-800"
              }`}
            >
              {l.label}
            </button>
          ))}
        </div>
      </div>
      {/* The gold and maroon sweep from the logo. */}
      <div aria-hidden className="h-1 bg-gradient-to-r from-brand-700 via-accent-400 to-maroon-600" />
    </header>
  );
}

function ActiveNavLinks() {
  return <NavLinks pathname={usePathname()} />;
}

function NavLinks({ pathname }: { pathname: string }) {
  const { t } = useLanguage();
  const nav = [
    { href: "/", label: t.navAsk, icon: MessageCircle, active: pathname === "/" },
    { href: "/services", label: t.navServices, icon: Compass, active: pathname.startsWith("/services") },
    { href: "/journeys", label: t.navJourneys, icon: Route, active: pathname.startsWith("/journeys") },
  ];
  return (
    <nav aria-label={t.mainNav} className="flex flex-wrap gap-1">
      {nav.map(({ href, label, icon: Icon, active }) => (
        <Link
          key={href}
          href={href}
          aria-current={active ? "page" : undefined}
          className={`flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-sm font-medium transition-colors ${
            active ? "bg-brand-50 text-brand-800" : "text-ink-muted hover:bg-brand-50/60 hover:text-brand-800"
          }`}
        >
          <Icon aria-hidden className="h-4 w-4" />
          {label}
        </Link>
      ))}
    </nav>
  );
}

export function Footer() {
  const { t } = useLanguage();
  return (
    <footer className="border-t border-line bg-white/70">
      <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-2 px-4 py-4 text-xs text-ink-muted">
        <p>
          <span className="font-semibold text-brand-900">Gov</span>
          <span className="font-semibold text-brand-600">Assist</span> · {t.tagline}
        </p>
        <p>{t.disclaimer}</p>
      </div>
    </footer>
  );
}
