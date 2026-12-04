"use client";

// A link to an official site, opened in a new tab. Screen readers are told it opens a new tab
// (sighted users see the ↗), so nobody is surprised that "back" doesn't work (GA-031).
import { useLanguage } from "@/components/LanguageProvider";

export function ExternalLink({
  href,
  className,
  children,
}: {
  href: string;
  className?: string;
  children: React.ReactNode;
}) {
  const { t } = useLanguage();
  return (
    <a href={href} target="_blank" rel="noopener noreferrer" className={className}>
      {children}
      <span className="sr-only"> {t.opensInNewTab}</span>
    </a>
  );
}
