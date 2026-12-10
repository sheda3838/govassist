"use client";

import { Compass, MessageCircle } from "lucide-react";
import Link from "next/link";

import { useLanguage } from "@/components/LanguageProvider";
import { Mascot } from "@/components/Mascot";
import { PageTitle } from "@/components/PageTitle";
import { button } from "@/components/ui";

export default function NotFound() {
  const { t } = useLanguage();

  return (
    <div className="flex flex-1 flex-col items-center justify-center py-10">
      <PageTitle>{t.notFoundTitle}</PageTitle>
      <div className="flex w-full max-w-lg flex-col items-center gap-4 rounded-2xl border border-dashed border-brand-200 bg-white p-10 text-center shadow-sm">
        <div className="relative isolate">
          <div aria-hidden className="absolute inset-0 -z-10 scale-150 rounded-full bg-brand-100 blur-2xl" />
          <Mascot size={80} mood="still" />
        </div>
        <h1 className="text-2xl font-bold text-brand-900 sm:text-3xl">{t.notFoundTitle}</h1>
        <p className="max-w-md text-ink-muted">{t.notFoundHelp}</p>
        <div className="mt-2 flex flex-wrap justify-center gap-3">
          <Link href="/" className={button("primary")}>
            <MessageCircle aria-hidden className="h-4 w-4" />
            {t.askGovAssist}
          </Link>
          <Link href="/services" className={button("secondary")}>
            <Compass aria-hidden className="h-4 w-4" />
            {t.browseServices}
          </Link>
        </div>
      </div>
    </div>
  );
}
