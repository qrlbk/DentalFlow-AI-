import type { AppLocale } from "@/i18n/routing";

/** BCP 47 tag for `Intl` date/number formatting per app locale */
export function intlLocaleForAppLocale(locale: string): string {
  const loc = locale as AppLocale;
  if (loc === "kk") return "kk-KZ";
  if (loc === "en") return "en-US";
  return "ru-RU";
}
