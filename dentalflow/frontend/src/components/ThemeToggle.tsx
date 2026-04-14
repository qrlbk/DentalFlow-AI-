"use client";

import { useTranslations } from "next-intl";
import { Moon, Sun, Monitor } from "lucide-react";
import { useThemeStore, type ThemeMode } from "@/stores/themeStore";
import { cn } from "@/lib/utils";

const modes: ThemeMode[] = ["light", "system", "dark"];

export function ThemeToggle({ className }: { className?: string }) {
  const t = useTranslations("common");
  const theme = useThemeStore((s) => s.theme);
  const setTheme = useThemeStore((s) => s.setTheme);

  const cycle = () => {
    const i = modes.indexOf(theme);
    const next = modes[(i + 1) % modes.length];
    setTheme(next);
  };

  const Icon = theme === "dark" ? Moon : theme === "light" ? Sun : Monitor;
  const label =
    theme === "light" ? t("themeLight") : theme === "dark" ? t("themeDark") : t("themeSystem");

  return (
    <button
      type="button"
      onClick={cycle}
      className={cn(
        "inline-flex items-center gap-1.5 rounded-lg border border-border bg-background px-2.5 py-1.5 text-xs font-medium text-muted-foreground hover:bg-accent hover:text-foreground transition-colors",
        className
      )}
      aria-label={t("themeCycleAria")}
      title={t("themeCycleTitle")}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden />
      <span className="hidden sm:inline">{label}</span>
    </button>
  );
}
