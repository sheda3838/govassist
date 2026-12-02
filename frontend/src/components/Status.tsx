"use client";

import { useLanguage } from "@/components/LanguageProvider";
import type { ApiError } from "@/lib/api";

export function Loading() {
  const { t } = useLanguage();
  return <p className="animate-pulse py-8 text-center text-ink-muted">{t.loading}</p>;
}

export function ErrorBox({ error, onRetry }: { error: ApiError; onRetry?: () => void }) {
  const { t } = useLanguage();
  const message = error.status === 404 ? t.notFound : error.message || t.errorGeneric;
  return (
    <div role="alert" className="rounded-lg border border-danger/30 bg-white p-4 text-danger">
      <p>{message}</p>
      {onRetry && (
        <button type="button" onClick={onRetry} className="mt-2 text-sm font-medium underline">
          {t.retry}
        </button>
      )}
    </div>
  );
}
