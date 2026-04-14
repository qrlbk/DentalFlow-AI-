"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { aiApi } from "@/lib/api";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { PageHeader } from "@/components/layout/PageHeader";
import { Input } from "@/components/ui/input";

export default function ChatPage() {
  const t = useTranslations("chat");
  const [chatMessages, setChatMessages] = useState<{ role: "user" | "assistant"; content: string }[]>([]);
  const [chatInput, setChatInput] = useState("");
  const [chatLoading, setChatLoading] = useState(false);
  const chatEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [chatMessages]);

  const sendTestChat = useCallback(async () => {
    if (!chatInput.trim() || chatLoading) return;
    const userMsg = chatInput.trim();
    setChatInput("");
    const nextHistory = [...chatMessages, { role: "user" as const, content: userMsg }];
    setChatMessages(nextHistory);
    setChatLoading(true);
    try {
      const res = await aiApi.chat(
        "",
        nextHistory.map((m) => ({ role: m.role, content: m.content }))
      );
      setChatMessages((prev) =>
        res.reply != null ? [...prev, { role: "assistant", content: res.reply }] : prev
      );
      if (res.reply == null) {
        setChatMessages((prev) => [...prev, { role: "assistant", content: t("errorNoAi") }]);
      }
    } catch (e) {
      setChatMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: t("errorSendPrefix") + " " + (e instanceof Error ? e.message : t("errorSendFallback")),
        },
      ]);
    } finally {
      setChatLoading(false);
    }
  }, [chatInput, chatLoading, chatMessages, t]);

  return (
    <div className="space-y-6 max-w-2xl">
      <PageHeader title={t("pageTitle")} description={t("pageHint")} />

      <Card>
        <CardContent className="p-0">
          <div
            className="rounded-t-lg border-b bg-muted/30 min-h-[280px] max-h-[420px] overflow-y-auto p-4 space-y-3"
            style={{ scrollBehavior: "smooth" }}
          >
            {chatMessages.length === 0 && (
              <p className="text-muted-foreground text-sm">{t("emptyHint")}</p>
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
            <Input
              type="text"
              placeholder={t("placeholder")}
              className="flex-1"
              value={chatInput}
              onChange={(e) => setChatInput(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && !e.shiftKey && sendTestChat()}
              disabled={chatLoading}
            />
            <Button onClick={sendTestChat} disabled={chatLoading || !chatInput.trim()}>
              {chatLoading ? t("thinking") : t("send")}
            </Button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
