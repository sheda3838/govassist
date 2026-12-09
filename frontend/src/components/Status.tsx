"use client";

import { LoaderCircle, RotateCcw, TriangleAlert } from "lucide-react";
import { useEffect, useState } from "react";

import { useLanguage } from "@/components/LanguageProvider";
import { Mascot } from "@/components/Mascot";
import { button } from "@/components/ui";
import type { ApiError } from "@/lib/api";

/**
 * GovAssist's own loading screen: the robot floats and blinks while a magnifying glass scans
 * an official document, and the caption moves through what it's doing.
 */
export function Loading({ label }: { label?: string }) {
  const { t } = useLanguage();
  const [step, setStep] = useState(0);
  useEffect(() => {
    const timer = setInterval(() => setStep((s) => (s + 1) % t.loadingSteps.length), 1800);
    return () => clearInterval(timer);
  }, [t.loadingSteps.length]);

  return (
    <div role="status" className="flex flex-col items-center gap-3 py-12 text-center">
      <div className="relative h-20 w-24">
        <Mascot size={56} mood="think" className="absolute bottom-0 left-0" />
        {/* The document being checked, with a magnifier passing over it. */}
        <svg viewBox="0 0 40 48" className="absolute right-0 bottom-1 h-12 w-10" aria-hidden>
          <rect x="2" y="2" width="30" height="40" rx="4" className="fill-white stroke-brand-200" strokeWidth="2" />
          <path d="M8 12h18M8 19h18M8 26h12" className="stroke-brand-200" strokeWidth="2.5" strokeLinecap="round" />
          <path d="M8 34h8" className="stroke-maroon-600" strokeWidth="2.5" strokeLinecap="round" />
        </svg>
        <svg viewBox="0 0 24 24" className="absolute right-1 bottom-5 h-7 w-7 motion-safe:animate-scan" aria-hidden>
          <circle cx="10" cy="10" r="6" className="fill-brand-50/70 stroke-accent-500" strokeWidth="2.5" />
          <path d="m15 15 6 6" className="stroke-brand-900" strokeWidth="3" strokeLinecap="round" />
        </svg>
      </div>
      {/* The caption changes every few seconds: screen readers get one steady message instead. */}
      <p aria-hidden className="text-sm font-medium text-brand-800">
        {label ?? t.loadingSteps[step]}
      </p>
      <span className="sr-only">{label ?? t.loading}</span>
    </div>
  );
}

/** Small spinner for buttons that are working. */
export function Spinner({ className = "h-4 w-4" }: { className?: string }) {
  return <LoaderCircle aria-hidden className={`${className} motion-safe:animate-spin`} />;
}

/** Grey shapes in the layout of the content that's coming, so the page doesn't jump. */
export function Skeleton({ className, style }: { className: string; style?: React.CSSProperties }) {
  return <div aria-hidden className={`skeleton ${className}`} style={style} />;
}

export function CardsSkeleton({ count = 4 }: { count?: number }) {
  const { t } = useLanguage();
  return (
    <div role="status" aria-label={t.loading} className="grid gap-3 sm:grid-cols-2">
      {Array.from({ length: count }, (_, i) => (
        <Skeleton key={i} className="h-32" />
      ))}
    </div>
  );
}

export function ErrorBox({ error, onRetry }: { error: ApiError; onRetry?: () => void }) {
  const { t } = useLanguage();
  const message = error.status === 404 ? t.notFound : error.message || t.errorGeneric;
  return (
    <div role="alert" className="flex items-start gap-3 rounded-2xl border border-danger/30 bg-white p-4 text-danger shadow-sm">
      <TriangleAlert aria-hidden className="mt-0.5 h-5 w-5" />
      <div>
        <p>{message}</p>
        {onRetry && (
          <button type="button" onClick={onRetry} className={button("secondary", "sm", "mt-3")}>
            <RotateCcw aria-hidden className="h-4 w-4" />
            {t.retry}
          </button>
        )}
      </div>
    </div>
  );
}
