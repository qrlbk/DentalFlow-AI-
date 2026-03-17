"use client";

import { useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useAuthStore } from "@/stores/authStore";
import { authApi } from "@/lib/api";
import { Menu } from "lucide-react";

function NavLink({ href, children }: { href: string; children: React.ReactNode }) {
  const pathname = usePathname();
  const active = pathname === href || pathname.startsWith(href + "/");
  return (
    <Link
      href={href}
      className={`rounded px-3 py-2 hover:bg-accent ${active ? "bg-accent font-medium" : ""}`}
    >
      {children}
    </Link>
  );
}

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const router = useRouter();
  const logout = useAuthStore((s) => s.logout);
  const [sidebarOpen, setSidebarOpen] = useState(false);

  async function handleLogout() {
    logout();
    try {
      await authApi.logout();
    } catch {
      // cookies may already be cleared
    }
    router.push("/login");
  }

  return (
    <div className="flex min-h-screen">
      {/* Mobile overlay when sidebar open */}
      <button
        type="button"
        aria-label="Закрыть меню"
        className="md:hidden fixed inset-0 bg-black/50 z-40 transition-opacity"
        style={{ opacity: sidebarOpen ? 1 : 0, pointerEvents: sidebarOpen ? "auto" : "none" }}
        onClick={() => setSidebarOpen(false)}
      />
      <aside
        className={`
          fixed md:static inset-y-0 left-0 z-50 w-56 border-r bg-card p-4 flex flex-col gap-2
          transform transition-transform duration-200 ease-out
          md:transform-none md:translate-x-0
          ${sidebarOpen ? "translate-x-0" : "-translate-x-full"}
        `}
      >
        <Link href="/dashboard" className="font-semibold text-lg" onClick={() => setSidebarOpen(false)}>
          DentalFlow AI
        </Link>
        <nav className="flex flex-col gap-1 mt-4">
          <NavLink href="/dashboard">Дашборд</NavLink>
          <NavLink href="/inbox">Инбокс</NavLink>
          <NavLink href="/clients">Клиенты</NavLink>
          <NavLink href="/appointments">Записи</NavLink>
          <NavLink href="/chat">Тестовый чат</NavLink>
          <NavLink href="/settings">Настройки</NavLink>
          <NavLink href="/admin">Админ</NavLink>
        </nav>
        <div className="mt-auto pt-4 border-t">
          <button
            type="button"
            onClick={handleLogout}
            className="w-full rounded px-3 py-2 text-left hover:bg-accent text-muted-foreground"
          >
            Выйти
          </button>
        </div>
      </aside>
      <div className="flex-1 flex flex-col min-w-0">
        <header className="md:hidden sticky top-0 z-30 flex items-center gap-2 border-b bg-background px-4 py-2">
          <button
            type="button"
            onClick={() => setSidebarOpen(true)}
            className="p-2 rounded-md hover:bg-accent"
            aria-label="Открыть меню"
          >
            <Menu className="h-5 w-5" />
          </button>
          <span className="font-semibold">DentalFlow AI</span>
        </header>
        <main className="flex-1 p-4 md:p-6 overflow-auto">{children}</main>
      </div>
    </div>
  );
}
