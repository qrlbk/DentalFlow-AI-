"use client";

import { useLocale } from "next-intl";
import { useEffect } from "react";

export function LocaleHtmlLang() {
  const locale = useLocale();
  useEffect(() => {
    const root = document.documentElement;
    root.lang = locale;
    root.style.colorScheme = root.classList.contains("dark") ? "dark" : "light";
  }, [locale]);
  return null;
}
