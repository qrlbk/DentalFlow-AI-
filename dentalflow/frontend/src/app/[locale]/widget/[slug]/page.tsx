"use client";

import { useParams } from "next/navigation";
import { useLocale } from "next-intl";
import { useCallback, useEffect, useState } from "react";
import { useTranslations } from "next-intl";
import { WidgetContainer, type WidgetMessage } from "@/components/widget/WidgetContainer";
import { widgetApi } from "@/lib/api";

function normalizeWidgetSlug(raw: string): string {
  if (!raw) return "";
  let s = raw;
  try {
    s = decodeURIComponent(s);
  } catch {
    // already decoded or invalid escape
  }
  try {
    return s.normalize("NFC").trim();
  } catch {
    return s.trim();
  }
}

export default function WidgetPage() {
  const t = useTranslations("widget");
  const locale = useLocale();
  const params = useParams();
  const slugParam = typeof params.slug === "string" ? params.slug : "";
  const slug = normalizeWidgetSlug(slugParam);
  const [sessionToken, setSessionToken] = useState<string | null>(null);
  const [initLoading, setInitLoading] = useState(true);
  const [clinicName, setClinicName] = useState("");
  const [welcomeMessage, setWelcomeMessage] = useState("");
  const [messages, setMessages] = useState<WidgetMessage[]>([]);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const normalizeSenderType = (s: string): WidgetMessage["sender_type"] => {
    if (s === "client" || s === "ai" || s === "human") return s;
    return "human";
  };

  const loadMessages = useCallback(
    async (token: string) => {
      try {
        const data = await widgetApi.getMessages(token);
        setMessages((data.messages || []).map((m) => ({
          id: m.id,
          sender_type: normalizeSenderType(m.sender_type),
          text: m.text,
          created_at: m.created_at,
        })));
      } catch (e) {
        setError(e instanceof Error ? e.message : t("loadMessagesError"));
      }
    },
    [t]
  );

  useEffect(() => {
    if (!slug) return;
    let cancelled = false;
    (async () => {
      setInitLoading(true);
      try {
        const data = await widgetApi.init(slug);
        if (cancelled) return;
        setSessionToken(data.session_token);
        setClinicName(data.clinic_name || t("clinicFallback"));
        setWelcomeMessage(data.welcome_message || t("welcomeFallback"));
        await loadMessages(data.session_token);
      } catch (e) {
        if (!cancelled) {
          setError(e instanceof Error ? e.message : t("initError"));
        }
      } finally {
        if (!cancelled) setInitLoading(false);
      }
    })();
    return () => { cancelled = true; };
  }, [slug, loadMessages, t]);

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
        setError(e instanceof Error ? e.message : t("sendError"));
      } finally {
        setSending(false);
      }
    },
    [sessionToken, t]
  );

  if (error && !sessionToken) {
    return (
      <div className="min-h-screen flex items-center justify-center p-4 bg-muted/30">
        <p className="text-destructive">{error}</p>
      </div>
    );
  }

  if (initLoading && !sessionToken) {
    return (
      <div className="min-h-screen flex items-center justify-center p-4 bg-muted/30">
        <div className="w-full max-w-md space-y-3 animate-pulse">
          <div className="h-8 bg-muted rounded w-2/3" />
          <div className="h-24 bg-muted rounded" />
          <div className="h-10 bg-muted rounded" />
        </div>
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
          sessionToken={sessionToken}
          sttLanguage={locale}
          onTranscribeError={(msg) => setError(msg)}
        />
      </div>
    </div>
  );
}
