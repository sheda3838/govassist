import type { Lang } from "@/lib/types";

/**
 * The language a question is written in, from its script: Sinhala (U+0D80–U+0DFF) or Tamil
 * (U+0B80–U+0BFF). Text in Latin letters returns null, so the chosen site language is kept:
 * that covers English, and Sinhala or Tamil typed in English letters by someone using the
 * Sinhala or Tamil site. The backend applies the same rule (app/language.py).
 */
export function scriptLang(text: string): Exclude<Lang, "en"> | null {
  const si = (text.match(/[඀-෿]/g) ?? []).length;
  const ta = (text.match(/[஀-௿]/g) ?? []).length;
  if (!si && !ta) return null;
  return si >= ta ? "si" : "ta";
}
