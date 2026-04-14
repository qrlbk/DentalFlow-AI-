"use client";

import { useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { Link, usePathname, useRouter } from "@/i18n/navigation";
import { cn } from "@/lib/utils";
import { useAuthStore } from "@/stores/authStore";
import { authApi } from "@/lib/api";
import { useConversations } from "@/hooks/useConversations";
import { useMe } from "@/hooks/useMe";
import {
  canAccessAppointments,
  canAccessClients,
  canAccessInbox,
  canAccessSettings,
} from "@/lib/permissions";
import { Menu } from "lucide-react";
import { LanguageSwitcher } from "@/components/LanguageSwitcher";
import { ThemeToggle } from "@/components/ThemeToggle";

function NavLink({ href, children, badge }: { href: string; children: React.ReactNode; badge?: number }) {
  const pathname = usePathname();
  const active = pathname === href || pathname.startsWith(href + "/");
  return (
    <Link
      href={href}
      className={`rounded-xl px-3 py-2.5 text-sm hover:bg-accent/80 flex items-center justify-between transition-colors ${active ? "bg-accent font-medium text-foreground shadow-sm" : "text-muted-foreground"}`}
    >
      <span>{children}</span>
      {badge != null && badge > 0 && (
        <span className="ml-2 bg-red-500 text-white text-xs rounded-full px-1.5 py-0.5 min-w-[1.25rem] text-center leading-none">
          {badge > 99 ? "99+" : badge}
        </span>
      )}
    </Link>
  );
}

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const t = useTranslations("nav");
  const router = useRouter();
  const logout = useAuthStore((s) => s.logout);
  const queryClient = useQueryClient();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [isSuperadmin, setIsSuperadmin] = useState(false);
  const pathname = usePathname();
  const isInboxRoute = pathname.includes("/inbox");

  const { data: me, isSuccess: meReady } = useMe();
  const role = me?.role ?? null;
  const showInbox = !meReady || canAccessInbox(role);
  const showClients = !meReady || canAccessClients(role);
  const showAppointments = !meReady || canAccessAppointments(role);
  const showSettings = !meReady || canAccessSettings(role);

  const { data: newConversations = [] } = useConversations(
    { status: "new", size: 100 },
    { enabled: showInbox }
  );
  const newLeadCount = newConversations.length;

  useEffect(() => {
    if (typeof document === "undefined") return;
    const match = document.cookie.match(/(?:^|;\s*)dentalflow_role=([^;]+)/);
    const role = match ? decodeURIComponent(match[1]) : "";
    setIsSuperadmin(role === "superadmin");
  }, []);

  async function handleLogout() {
    logout();
    queryClient.removeQueries({ queryKey: ["me"] });
    try {
      await authApi.logout();
    } catch {
      // cookies may already be cleared
    }
    router.push("/login");
  }

  return (
    <div className="flex h-[100dvh] min-h-0 overflow-hidden bg-background">
      {/* Mobile overlay when sidebar open */}
      <button
        type="button"
        aria-label={t("closeMenu")}
        className="md:hidden fixed inset-0 bg-black/50 z-40 transition-opacity"
        style={{ opacity: sidebarOpen ? 1 : 0, pointerEvents: sidebarOpen ? "auto" : "none" }}
        onClick={() => setSidebarOpen(false)}
      />
      {/* Навигация: всегда fixed слева на весь экран по высоте — на десктопе не двигается при прокрутке контента */}
      <aside
        className={`
          fixed inset-y-0 left-0 z-50 flex h-screen w-60 shrink-0 flex-col gap-2 border-r border-border/80 bg-card p-4 shadow-soft
          transition-transform duration-200 ease-out md:translate-x-0
          ${sidebarOpen ? "translate-x-0" : "-translate-x-full"}
        `}
      >
        <Link
          href="/dashboard"
          className="shrink-0 font-semibold text-lg tracking-tight text-foreground"
          onClick={() => setSidebarOpen(false)}
        >
          {t("brand")}
        </Link>
        <nav className="mt-4 flex min-h-0 flex-1 flex-col gap-1 overflow-y-auto overscroll-contain">
          <NavLink href="/dashboard">{t("dashboard")}</NavLink>
          {showInbox && <NavLink href="/inbox" badge={newLeadCount}>{t("inbox")}</NavLink>}
          {showClients && <NavLink href="/clients">{t("clients")}</NavLink>}
          {showAppointments && <NavLink href="/appointments">{t("appointments")}</NavLink>}
          <NavLink href="/chat">{t("chat")}</NavLink>
          {showSettings && <NavLink href="/settings">{t("settings")}</NavLink>}
          {isSuperadmin && <NavLink href="/admin">{t("admin")}</NavLink>}
        </nav>
        <div className="shrink-0 space-y-2 border-t pt-4">
          <div className="flex flex-col gap-2 px-1">
            <ThemeToggle className="w-full justify-center sm:justify-start" />
            <LanguageSwitcher className="block text-xs text-muted-foreground px-3 py-1 hover:text-foreground" />
          </div>
          <button
            type="button"
            onClick={handleLogout}
            className="w-full rounded px-3 py-2 text-left hover:bg-accent text-muted-foreground"
          >
            {t("logout")}
          </button>
        </div>
      </aside>
      <div className="flex min-h-0 flex-1 flex-col overflow-hidden md:pl-60">
        <header className="md:hidden sticky top-0 z-30 flex items-center gap-2 border-b bg-background px-4 py-2">
          <button
            type="button"
            onClick={() => setSidebarOpen(true)}
            className="p-2 rounded-md hover:bg-accent"
            aria-label={t("openMenu")}
          >
            <Menu className="h-5 w-5" />
          </button>
          <span className="font-semibold">{t("brand")}</span>
        </header>
        <main
          className={cn(
            "mx-auto w-full max-w-[1600px] flex-1 p-4 md:p-8",
            isInboxRoute
              ? "flex min-h-0 flex-col overflow-hidden"
              : "min-h-0 overflow-auto"
          )}
        >
          {children}
        </main>
      </div>
    </div>
  );
}
