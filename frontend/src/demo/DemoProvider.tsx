"use client";

import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import type { DemoLocale } from "./responder";

export const DEMO_SITE_URL = "https://sanjehtech.ir/work/ai-assistant/";

type DemoContextValue = {
  locale: DemoLocale;
  setLocale: (locale: DemoLocale) => void;
  dark: boolean;
  setDark: (dark: boolean) => void;
};

const DemoContext = createContext<DemoContextValue>({
  locale: "fa",
  setLocale: () => {},
  dark: false,
  setDark: () => {},
});

export function useDemo() {
  return useContext(DemoContext);
}

function readStored(key: string): string | null {
  try {
    return window.localStorage.getItem(key);
  } catch {
    return null;
  }
}

function store(key: string, value: string) {
  try {
    window.localStorage.setItem(key, value);
  } catch {
    // Storage may be blocked; the choice then lasts only for this page.
  }
}

/** Language, theme and the demo banner shared by every demo screen. */
export default function DemoProvider({ children }: { children: ReactNode }) {
  const [locale, setLocaleState] = useState<DemoLocale>("fa");
  const [dark, setDarkState] = useState(false);

  useEffect(() => {
    const storedLocale = readStored("demo_locale");
    if (storedLocale === "en" || storedLocale === "fa") setLocaleState(storedLocale);
    const storedTheme = readStored("demo_theme");
    if (storedTheme === "dark") setDarkState(true);
    else if (storedTheme === null && window.matchMedia?.("(prefers-color-scheme: dark)").matches) setDarkState(true);
  }, []);

  useEffect(() => {
    const html = document.documentElement;
    html.setAttribute("lang", locale);
    html.setAttribute("dir", locale === "fa" ? "rtl" : "ltr");
  }, [locale]);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
  }, [dark]);

  const value: DemoContextValue = {
    locale,
    setLocale: (next) => {
      setLocaleState(next);
      store("demo_locale", next);
    },
    dark,
    setDark: (next) => {
      setDarkState(next);
      store("demo_theme", next ? "dark" : "light");
    },
  };

  return (
    <DemoContext.Provider value={value}>
      <div className="flex h-dvh flex-col" dir={locale === "fa" ? "rtl" : "ltr"}>
        <DemoBanner locale={locale} />
        <div className="min-h-0 flex-1">{children}</div>
      </div>
    </DemoContext.Provider>
  );
}

export function DemoBanner({ locale }: { locale: DemoLocale }) {
  const isEn = locale === "en";
  return (
    <div
      role="note"
      className="shrink-0 border-b border-[var(--color-warning-border)] bg-[var(--color-warning-bg)] px-3 py-1.5 text-center text-xs font-bold text-[var(--color-warning-text)] sm:text-sm"
    >
      {isEn ? "This is a demo version with sample answers." : "این یک نسخهٔ نمایشی با پاسخ‌های نمونه است"}{" "}
      <a href={DEMO_SITE_URL} className="underline underline-offset-4 hover:opacity-80">
        {isEn ? "About this project" : "دربارهٔ این پروژه"}
      </a>
    </div>
  );
}
