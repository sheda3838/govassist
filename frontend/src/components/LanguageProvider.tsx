"use client";

/**
 * Holds the chosen language for the whole app and remembers it on this device.
 * Every page reads `lang` (sent to the backend) and `t` (interface text) from here.
 */
import { createContext, useCallback, useContext, useEffect, useState } from "react";

import { DICTIONARIES, type Dictionary } from "@/lib/i18n";
import type { Lang } from "@/lib/types";

const STORAGE_KEY = "govassist.lang";

type LanguageContext = { lang: Lang; t: Dictionary; setLang: (lang: Lang) => void };

const Context = createContext<LanguageContext | null>(null);

const isLang = (value: string | null): value is Lang =>
  value === "en" || value === "si" || value === "ta";

export function LanguageProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLangState] = useState<Lang>("en");

  useEffect(() => {
    const saved = localStorage.getItem(STORAGE_KEY);
    // Reading the device's saved choice can only happen after the first render.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (isLang(saved)) setLangState(saved);
  }, []);

  useEffect(() => {
    document.documentElement.lang = lang; // screen readers and fonts use this
  }, [lang]);

  const setLang = useCallback((next: Lang) => {
    localStorage.setItem(STORAGE_KEY, next);
    setLangState(next);
  }, []);

  return (
    <Context.Provider value={{ lang, t: DICTIONARIES[lang], setLang }}>{children}</Context.Provider>
  );
}

export function useLanguage(): LanguageContext {
  const value = useContext(Context);
  if (!value) throw new Error("useLanguage must be used inside <LanguageProvider>");
  return value;
}
