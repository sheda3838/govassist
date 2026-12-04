// The browser tab's title for this page, in the chosen language (WCAG 2.4.2, GA-031).
// Our pages are Client Components, which can't export `metadata`; React puts <title> in <head>.
export function PageTitle({ children }: { children: string }) {
  return <title>{`${children} · GovAssist`}</title>;
}
