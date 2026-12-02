"use client";

import { useSearchParams } from "next/navigation";
import { Suspense } from "react";

import { Chat } from "@/components/Chat";

// Chat-first home page (GA-044). `/?service=passport` focuses the chat on one service.
function Home() {
  const service = useSearchParams().get("service") || undefined;
  // A new key resets the conversation when the focused service changes.
  return <Chat key={service ?? "all"} serviceSlug={service} />;
}

export default function Page() {
  return (
    <Suspense>
      <Home />
    </Suspense>
  );
}
