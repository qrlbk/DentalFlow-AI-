"use client";

import { useRef, useEffect, useCallback, useState } from "react";
import { useTranslations } from "next-intl";
import { aiApi } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

export function AITab() {
  const t = useTranslations("aiTab");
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
      const res = await aiApi.chat("", nextHistory.map((m) => ({ role: m.role, content: m.content })));
      setChatMessages((prev) => (res.reply != null ? [...prev, { role: "assistant", content: res.reply }] : prev));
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
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>{t("cardTitleSettings")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex items-center gap-2">
            <input type="checkbox" id="auto-reply" defaultChecked className="rounded" />
            <label htmlFor="auto-reply" className="text-sm">
              {t("autoReply")}
            </label>
          </div>
          <p className="text-muted-foreground text-xs">{t("serverHint")}</p>
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>{t("testTitle")}</CardTitle>
          <p className="text-sm text-muted-foreground font-normal">{t("testHint")}</p>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="rounded-lg border bg-muted/30 min-h-[200px] max-h-[320px] overflow-y-auto p-3 space-y-2">
            {chatMessages.length === 0 && <p className="text-muted-foreground text-sm">{t("emptyHint")}</p>}
            {chatMessages.map((m, i) => (
              <div key={i} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
                <div
                  className={`max-w-[85%] rounded-lg px-3 py-2 text-sm ${
                    m.role === "user" ? "bg-primary text-primary-foreground" : "bg-muted border"
                  }`}
                >
                  {m.content}
                </div>
              </div>
            ))}
            <div ref={chatEndRef} />
          </div>
          <div className="flex gap-2">
            <input
              type="text"
              placeholder={t("placeholder")}
              className="flex-1 rounded-md border px-3 py-2 text-sm"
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
