import Link from "next/link";
import { Button } from "@/components/ui/button";

export default function HomePage() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-6 p-8">
      <h1 className="text-3xl font-bold">DentalFlow AI</h1>
      <p className="text-muted-foreground text-center max-w-md">
        AI для стоматологических клиник. Лиды, записи и напоминания.
      </p>
      <div className="flex gap-4">
        <Link href="/login">
          <Button>Войти</Button>
        </Link>
        <Link href="/register">
          <Button variant="outline">Регистрация</Button>
        </Link>
      </div>
    </div>
  );
}
