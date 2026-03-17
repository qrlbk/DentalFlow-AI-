"use client";

import { useEffect } from "react";
import { Button } from "@/components/ui/button";

export default function DashboardError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <div className="flex flex-col items-center justify-center min-h-[40vh] gap-4 p-6">
      <h2 className="text-lg font-semibold text-destructive">Что-то пошло не так</h2>
      <p className="text-sm text-muted-foreground text-center max-w-md">
        {error.message || "Произошла ошибка. Попробуйте обновить страницу."}
      </p>
      <Button onClick={reset} variant="outline">
        Попробовать снова
      </Button>
    </div>
  );
}
