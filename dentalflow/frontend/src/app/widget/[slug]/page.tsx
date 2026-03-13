"use client";

import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { WidgetContainer, type WidgetMessage } from "@/components/widget/WidgetContainer";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export default function WidgetPage() {
  const params = useParams();
  const slug = typeof params.slug === "string" ? params.slug : "";
  const [sessionToken, setSessionToken] = useState<string | null>(null);
  const [clinicName, setClinicName] = useState("");
  const [welcomeMessage, setWelcomeMessage] = useState("");
  const [messages, setMessages] = useState<WidgetMessage[]>([]);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadMessages = useCallback(async (token: string) => {
    try {
      const res = await fetch(
        `${API_BASE}/widget/messages?session_token=${encodeURIComponent(token)}`
      );
      if (!res.ok) throw new Error("Не удалось загрузить сообщения");
      const data = await res.json();
      setMessages((data.messages || []).map((m: { id: string; sender_type: string; text: string; created_at: string }) => ({
        id: m.id,
        sender_type: m.sender_type,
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
        const res = await fetch(`${API_BASE}/widget/init`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ tenant_slug: slug }),
        });
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error((err as { detail?: string }).detail || "Клиника не найдена");
        }
        const data = await res.json();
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
        const res = await fetch(`${API_BASE}/widget/messages`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ session_token: sessionToken, text }),
        });
        if (!res.ok) throw new Error("Ошибка отправки");
        const data = await res.json();
        setMessages((prev) => [
          ...prev,
          {
            id: data.message_id,
            sender_type: "client",
            text,
            created_at: new Date().toISOString(),
          },
        ]);
        if (data.ai_response) {
          setMessages((prev) => [
            ...prev,
            {
              id: `ai-${Date.now()}`,
              sender_type: "ai",
              text: data.ai_response,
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
