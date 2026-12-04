"use client";

import { useSearchParams } from "next/navigation";
import { Suspense } from "react";

import { Chat } from "@/components/Chat";
import { useLanguage } from "@/components/LanguageProvider";
import { PageTitle } from "@/components/PageTitle";

// Chat-first home page (GA-044). `/?service=passport` focuses the chat on one service.
function Home() {
  const service = useSearchParams().get("service") || undefined;
  const { t } = useLanguage();
  // A new key resets the conversation when the focused service changes.
  return (
    <>
      <PageTitle>{t.navAsk}</PageTitle>
      <Chat key={service ?? "all"} serviceSlug={service} />
    </>
  );
}

export default function Page() {
  return (
    <Suspense>
      <Home />
    </Suspense>
  );
}
