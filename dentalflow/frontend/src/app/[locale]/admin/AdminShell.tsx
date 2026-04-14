"use client";

import { useTranslations } from "next-intl";
import { useQueryClient } from "@tanstack/react-query";
import { useRouter } from "@/i18n/navigation";
import { useAuthStore } from "@/stores/authStore";
import { authApi } from "@/lib/api";
import { Coffee, LogOut } from "lucide-react";

export function AdminShell({ children }: { children: React.ReactNode }) {
  const t = useTranslations("adminShell");
  const router = useRouter();
  const logout = useAuthStore((s) => s.logout);
  const queryClient = useQueryClient();

  async function handleLogout() {
    logout();
    queryClient.removeQueries({ queryKey: ["me"] });
    try {
      await authApi.logout();
    } catch {
      /* cookie may already be cleared */
    }
    router.push("/login");
  }

  return (
    <div className="owner-admin min-h-screen flex flex-col bg-owner-bg text-owner-text">
      <header className="sticky top-0 z-50 border-b border-owner-border bg-owner-surface/90 backdrop-blur-md shadow-sm">
        <div className="mx-auto flex h-14 max-w-7xl items-center justify-between gap-4 px-4 md:px-8">
          <div className="flex items-center gap-3 min-w-0">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-owner-accent text-owner-accent-fg shadow-sm">
              <Coffee className="h-5 w-5" aria-hidden />
            </span>
            <div className="min-w-0">
              <p className="font-semibold tracking-tight text-owner-text truncate">{t("title")}</p>
              <p className="text-[11px] text-owner-muted truncate hidden sm:block">{t("subtitle")}</p>
            </div>
          </div>
          <nav className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex items-center gap-1.5 rounded-lg border border-owner-border px-3 py-2 text-sm text-owner-muted hover:bg-owner-border/30 hover:text-owner-text transition-colors"
            >
              <LogOut className="h-4 w-4" />
              <span className="hidden sm:inline">{t("logout")}</span>
            </button>
          </nav>
        </div>
      </header>
      <main className="flex-1 px-4 py-8 md:px-8 md:py-10">
        <div className="mx-auto max-w-7xl">{children}</div>
      </main>
    </div>
  );
}
