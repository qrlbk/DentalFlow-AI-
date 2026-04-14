"use client";

import { useLocale, useTranslations } from "next-intl";
import { Link, usePathname, useRouter } from "@/i18n/navigation";
import { routing, type AppLocale } from "@/i18n/routing";
import { cn } from "@/lib/utils";

const labelKey: Record<AppLocale, "langRussian" | "langEnglish" | "langKazakh"> = {
  ru: "langRussian",
  en: "langEnglish",
  kk: "langKazakh",
};

export function LanguageSwitcher({ className }: { className?: string }) {
  const locale = useLocale() as AppLocale;
  const pathname = usePathname();
  const router = useRouter();
  const t = useTranslations("common");
  const linkClass =
    className ??
    "text-sm text-muted-foreground hover:text-foreground underline-offset-4 hover:underline";

  return (
    <>
      <div className={cn("hidden sm:flex flex-wrap items-center gap-x-2 gap-y-1", className)}>
        {routing.locales.map((loc, i) => (
          <span key={loc} className="inline-flex items-center gap-2">
            {i > 0 && <span className="text-muted-foreground/50 select-none">·</span>}
            {loc === locale ? (
              <span className="font-medium text-foreground">{t(labelKey[loc])}</span>
            ) : (
              <Link href={pathname} locale={loc} className={linkClass}>
                {t(labelKey[loc])}
              </Link>
            )}
          </span>
        ))}
      </div>

      <div className={cn("sm:hidden", className)}>
        <select
          aria-label={t("chooseLanguage")}
          value={locale}
          onChange={(e) => router.replace(pathname, { locale: e.target.value as AppLocale })}
          className="mt-0.5 w-full max-w-[11rem] rounded-md border border-input bg-background px-2 py-1.5 text-xs text-foreground"
        >
          {routing.locales.map((loc) => (
            <option key={loc} value={loc}>
              {t(labelKey[loc])}
            </option>
          ))}
        </select>
      </div>
    </>
  );
}
