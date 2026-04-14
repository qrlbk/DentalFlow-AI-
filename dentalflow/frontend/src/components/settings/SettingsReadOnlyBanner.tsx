"use client";

import { useTranslations } from "next-intl";

export function SettingsReadOnlyBanner({ show }: { show: boolean }) {
  const t = useTranslations("settingsPage");
  if (!show) return null;
  return (
    <div
      className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-sm text-amber-950 dark:text-amber-100"
      role="status"
    >
      {t("readOnlyBanner")}
    </div>
  );
}
