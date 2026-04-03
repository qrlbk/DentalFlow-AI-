"use client";

import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { WidgetContainer, type WidgetMessage } from "@/components/widget/WidgetContainer";
import { widgetApi } from "@/lib/api";

export default function WidgetPage() {
  const params = useParams();
  const slug = typeof params.slug === "string" ? params.slug : "";
  const [sessionToken, setSessionToken] = useState<string | null>(null);
  const [clinicName, setClinicName] = useState("");
  const [welcomeMessage, setWelcomeMessage] = useState("");
  const [messages, setMessages] = useState<WidgetMessage[]>([]);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const normalizeSenderType = (s: string): WidgetMessage["sender_type"] => {
    if (s === "client" || s === "ai" || s === "human") return s;
    // Backend might evolve; keep the widget functional with a safe fallback.
    return "human";
  };

  const loadMessages = useCallback(async (token: string) => {
    try {
      const data = await widgetApi.getMessages(token);
      setMessages((data.messages || []).map((m) => ({
        id: m.id,
        sender_type: normalizeSenderType(m.sender_type),
        text: m.text,
        created_at: m.created_at,
      })));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка загрузки сообщений");
    }
  }, []);

  useEffect(() => {
    if (!slug) return;
    let cancelled = false;
    (async () => {
      try {
        const data = await widgetApi.init(slug);
        if (cancelled) return;
        setSessionToken(data.session_token);
        setClinicName(data.clinic_name || "Клиника");
        setWelcomeMessage(data.welcome_message || "Здравствуйте! Чем могу помочь?");
        await loadMessages(data.session_token);
      } catch (e) {
        if (!cancelled) {
          setError(e instanceof Error ? e.message : "Ошибка инициализации виджета");
        }
      }
    })();
    return () => { cancelled = true; };
  }, [slug, loadMessages]);

  const handleSend = useCallback(
    async (text: string) => {
      if (!sessionToken) return;
      setSending(true);
      try {
        const data = await widgetApi.sendMessage(sessionToken, text);
        setMessages((prev) => [
          ...prev,
          {
            id: data.message_id,
            sender_type: "client",
            text,
            created_at: new Date().toISOString(),
          },
        ]);
        const aiResponse = data.ai_response;
        if (typeof aiResponse === "string" && aiResponse) {
          setMessages((prev) => [
            ...prev,
            {
              id: `ai-${Date.now()}`,
              sender_type: "ai",
              text: aiResponse,
              created_at: new Date().toISOString(),
            },
          ]);
        }
      } catch (e) {
        setError(e instanceof Error ? e.message : "Ошибка отправки");
      } finally {
        setSending(false);
      }
    },
    [sessionToken]
  );

  if (error && !sessionToken) {
    return (
      <div className="min-h-screen flex items-center justify-center p-4 bg-muted/30">
        <p className="text-destructive">{error}</p>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex items-center justify-center p-4 bg-muted/30">
      <div className="w-full max-w-md">
        <WidgetContainer
          clinicName={clinicName}
          welcomeMessage={welcomeMessage}
          messages={messages}
          onSend={handleSend}
          sending={sending}
        />
      </div>
    </div>
  );
}
