import Link from "next/link";

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <div className="flex min-h-screen">
      <aside className="w-56 border-r bg-card p-4 flex flex-col gap-2">
        <Link href="/dashboard" className="font-semibold text-lg">DentalFlow AI</Link>
        <nav className="flex flex-col gap-1 mt-4">
          <Link href="/dashboard" className="rounded px-3 py-2 hover:bg-accent">Дашборд</Link>
          <Link href="/inbox" className="rounded px-3 py-2 hover:bg-accent">Инбокс</Link>
          <Link href="/clients" className="rounded px-3 py-2 hover:bg-accent">Клиенты</Link>
          <Link href="/appointments" className="rounded px-3 py-2 hover:bg-accent">Записи</Link>
          <Link href="/chat" className="rounded px-3 py-2 hover:bg-accent">Тестовый чат</Link>
          <Link href="/settings" className="rounded px-3 py-2 hover:bg-accent">Настройки</Link>
          <Link href="/admin" className="rounded px-3 py-2 hover:bg-accent text-muted-foreground">Админ</Link>
        </nav>
      </aside>
      <main className="flex-1 p-6 overflow-auto">{children}</main>
    </div>
  );
}
