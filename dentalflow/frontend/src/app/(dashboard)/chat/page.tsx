"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useAuthStore } from "@/stores/authStore";
import { aiApi } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

export default function ChatPage() {
  const token = useAuthStore((s) => s.accessToken);
  const [chatMessages, setChatMessages] = useState<{ role: "user" | "assistant"; content: string }[]>([]);
  const [chatInput, setChatInput] = useState("");
  const [chatLoading, setChatLoading] = useState(false);
  const chatEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [chatMessages]);

  const sendTestChat = useCallback(async () => {
    if (!token || !chatInput.trim() || chatLoading) return;
    const userMsg = chatInput.trim();
    setChatInput("");
    setChatMessages((prev) => [...prev, { role: "user", content: userMsg }]);
    setChatLoading(true);
    try {
      const nextHistory = [...chatMessages, { role: "user" as const, content: userMsg }];
      const res = await aiApi.chat(
        token,
        nextHistory.map((m) => ({ role: m.role, content: m.content }))
      );
      setChatMessages((prev) =>
        res.reply != null ? [...prev, { role: "assistant", content: res.reply }] : prev
      );
      if (res.reply == null) {
        setChatMessages((prev) => [...prev, { role: "assistant", content: "Ошибка: ИИ не ответил. Проверьте OPENAI_API_KEY в настройках бэкенда." }]);
      }
    } catch (e) {
      setChatMessages((prev) => [
        ...prev,
        { role: "assistant", content: "Ошибка: " + (e instanceof Error ? e.message : "не удалось отправить") },
      ]);
    } finally {
      setChatLoading(false);
    }
  }, [token, chatInput, chatLoading, chatMessages]);

  if (!token) {
    return (
      <div className="p-6">
        <p className="text-muted-foreground">Войдите в аккаунт.</p>
        <Link href="/login" className="text-primary underline mt-2 inline-block">Войти</Link>
      </div>
    );
  }

  return (
    <div className="space-y-6 max-w-2xl">
      <h1 className="text-2xl font-semibold">Тестовый чат</h1>
      <p className="text-muted-foreground text-sm">
        Проверьте, как отвечает ИИ: задайте вопрос о записи, услугах или режиме работы.
      </p>

      <Card>
        <CardContent className="p-0">
          <div
            className="rounded-t-lg border-b bg-muted/30 min-h-[280px] max-h-[420px] overflow-y-auto p-4 space-y-3"
            style={{ scrollBehavior: "smooth" }}
          >
            {chatMessages.length === 0 && (
              <p className="text-muted-foreground text-sm">Напишите сообщение ниже — ИИ ответит в том же стиле, что и в виджете на сайте.</p>
            )}
            {chatMessages.map((m, i) => (
              <div
                key={i}
                className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}
              >
                <div
                  className={`max-w-[85%] rounded-lg px-3 py-2 text-sm ${
                    m.role === "user"
                      ? "bg-primary text-primary-foreground"
                      : "bg-muted border"
                  }`}
                >
                  {m.content}
                </div>
              </div>
            ))}
            <div ref={chatEndRef} />
          </div>
          <div className="flex gap-2 p-4">
            <input
              type="text"
              placeholder="Например: Хочу записаться на чистку завтра"
              className="flex-1 rounded-md border px-3 py-2 text-sm"
              value={chatInput}
              onChange={(e) => setChatInput(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && !e.shiftKey && sendTestChat()}
              disabled={chatLoading}
            />
            <Button onClick={sendTestChat} disabled={chatLoading || !chatInput.trim()}>
              {chatLoading ? "…" : "Отправить"}
            </Button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
