"use client";

import { useEffect, useRef, useState, useCallback } from "react";
import { useAuthStore } from "@/stores/authStore";
import { useInboxStore } from "@/stores/inboxStore";
import { conversationsApi, clientsApi } from "@/lib/api";
import { ChatBubble } from "@/components/widget/ChatBubble";
import { Button } from "@/components/ui/button";
import Link from "next/link";

const STATUS_LABEL: Record<string, string> = {
  new: "Новый",
  in_progress: "В работе",
  waiting_for_client: "Ожидание клиента",
  waiting_for_admin: "Ожидание оператора",
  escalated: "Эскалирован",
  scheduled: "Записан",
  closed: "Закрыт",
  lost: "Потерян",
};

const WS_BASE =
  typeof window !== "undefined"
    ? (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/^http/, "ws") + "/api/v1"
    : "";

export default function InboxPage() {
  const token = useAuthStore((s) => s.accessToken);
  const {
    conversations,
    selectedConversation,
    messages,
    clientCard,
    wsConnected,
    setConversations,
    setSelectedConversation,
    setMessages,
    appendMessage,
    setClientCard,
    setWsConnected,
  } = useInboxStore();

  const [statusFilter, setStatusFilter] = useState<string>("");
  const [search, setSearch] = useState("");
  const [replyText, setReplyText] = useState("");
  const [sending, setSending] = useState(false);
  const [loading, setLoading] = useState(true);
  const wsRef = useRef<WebSocket | null>(null);
  const selectedIdRef = useRef<string | null>(null);
  selectedIdRef.current = selectedConversation?.id ?? null;

  const loadConversations = useCallback(async () => {
    if (!token) return;
    try {
      const list = await conversationsApi.list(token, {
        status: statusFilter || undefined,
        channel: "web_widget",
        size: 50,
      });
      setConversations(list);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  }, [token, statusFilter, setConversations]);

  useEffect(() => {
    loadConversations();
  }, [loadConversations]);

  useEffect(() => {
    if (!token || !WS_BASE) return;
    let cancelled = false;
    const url = `${WS_BASE}/ws/inbox?token=${encodeURIComponent(token)}`;
    const ws = new WebSocket(url);
    wsRef.current = ws;
    ws.onopen = () => {
      if (cancelled) { ws.close(); return; }
      setWsConnected(true);
    };
    ws.onclose = () => { if (!cancelled) setWsConnected(false); };
    ws.onmessage = (ev) => {
      if (cancelled) return;
      try {
        const data = JSON.parse(ev.data as string);
        if (data.type === "ping") return;
        if (data.type === "new_message" && data.conversation_id) {
          loadConversations();
          if (selectedIdRef.current === data.conversation_id) {
            conversationsApi.getMessages(token!, data.conversation_id).then((msgs) => setMessages(msgs));
          }
        }
        if (data.type === "human_reply" && selectedIdRef.current) {
          appendMessage({
            id: data.message_id,
            conversation_id: selectedIdRef.current,
            sender_type: "human",
            text: data.text,
            created_at: new Date().toISOString(),
          });
        }
      } catch {}
    };
    return () => {
      cancelled = true;
      wsRef.current = null;
      // Не закрывать сокет в состоянии CONNECTING — иначе браузер пишет "closed before connection established" (React Strict Mode)
      if (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CLOSING) {
        ws.close();
      }
      // Если CONNECTING — onopen потом вызовет ws.close() из-за cancelled
    };
  }, [token, loadConversations, setMessages, setWsConnected, appendMessage]);

  useEffect(() => {
    if (!selectedConversation || !token) return;
    conversationsApi.getMessages(token, selectedConversation.id).then(setMessages).catch(console.error);
    clientsApi.get(token, selectedConversation.client_id).then(setClientCard).catch(() => setClientCard(null));
  }, [selectedConversation?.id, token, setMessages, setClientCard]);

  const handleReply = useCallback(async () => {
    if (!token || !selectedConversation || !replyText.trim()) return;
    setSending(true);
    try {
      const msg = await conversationsApi.reply(token, selectedConversation.id, replyText.trim());
      appendMessage(msg);
      setReplyText("");
    } catch (e) {
      console.error(e);
    } finally {
      setSending(false);
    }
  }, [token, selectedConversation, replyText, appendMessage]);

  const filteredConversations = search.trim()
    ? conversations.filter(
        (c) =>
          c.id.toLowerCase().includes(search.toLowerCase()) ||
          c.client_id.toLowerCase().includes(search.toLowerCase())
      )
    : conversations;

  if (!token) {
    return (
      <div className="p-6">
        <p className="text-muted-foreground">Войдите в аккаунт, чтобы открыть инбокс.</p>
        <Link href="/login" className="text-primary underline mt-2 inline-block">
          Войти
        </Link>
      </div>
    );
  }

  return (
    <div className="flex h-[calc(100vh-8rem)] gap-0 border rounded-lg overflow-hidden bg-card">
      {/* Left: conversation list */}
      <aside className="w-80 border-r flex flex-col bg-muted/30">
        <div className="p-2 border-b flex items-center gap-2">
          <span className="text-xs font-medium text-muted-foreground shrink-0">
            {wsConnected ? "● В сети" : "○ Не в сети"}
          </span>
        </div>
        <div className="p-2 space-y-2">
          <input
            type="text"
            placeholder="Поиск..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full rounded border border-input px-2 py-1.5 text-sm"
          />
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="w-full rounded border border-input px-2 py-1.5 text-sm"
          >
            <option value="">Все статусы</option>
            <option value="new">Новый</option>
            <option value="in_progress">В работе</option>
            <option value="waiting_for_client">Ожидание клиента</option>
            <option value="escalated">Эскалирован</option>
            <option value="closed">Закрыт</option>
          </select>
        </div>
        <ul className="flex-1 overflow-y-auto p-2 space-y-1">
          {loading ? (
            <li className="text-sm text-muted-foreground">Загрузка…</li>
          ) : filteredConversations.length === 0 ? (
            <li className="text-sm text-muted-foreground">Нет диалогов</li>
          ) : (
            filteredConversations.map((c) => (
              <li key={c.id}>
                <button
                  type="button"
                  onClick={() => setSelectedConversation(c)}
                  className={`w-full text-left rounded-lg px-3 py-2 text-sm border transition-colors ${
                    selectedConversation?.id === c.id
                      ? "bg-primary/10 border-primary"
                      : "border-transparent hover:bg-muted/50"
                  }`}
                >
                  <span className="font-medium truncate block">
                    Клиент {c.client_id.slice(0, 8)}
                  </span>
                  <span className="text-muted-foreground text-xs">{STATUS_LABEL[c.status] ?? c.status}</span>
                  <span className="ml-1 text-xs bg-muted px-1 rounded">{c.channel}</span>
                </button>
              </li>
            ))
          )}
        </ul>
      </aside>

      {/* Center: chat */}
      <section className="flex-1 flex flex-col min-w-0">
        {!selectedConversation ? (
          <div className="flex-1 flex items-center justify-center text-muted-foreground">
            Выберите диалог
          </div>
        ) : (
          <>
            <div className="p-2 border-b text-sm text-muted-foreground">
              Диалог {selectedConversation.id.slice(0, 8)} · {STATUS_LABEL[selectedConversation.status] ?? selectedConversation.status}
            </div>
            <div className="flex-1 overflow-y-auto p-4 space-y-3">
              {messages.map((m) => (
                <ChatBubble
                  key={m.id}
                  text={m.text}
                  sender={
                    m.sender_type === "client"
                      ? "client"
                      : m.sender_type === "ai"
                        ? "ai"
                        : "human"
                  }
                />
              ))}
            </div>
            <div className="p-2 border-t flex gap-2">
              <input
                type="text"
                value={replyText}
                onChange={(e) => setReplyText(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && !e.shiftKey && handleReply()}
                placeholder="Введите ответ..."
                className="flex-1 rounded border border-input px-3 py-2 text-sm"
              />
              <Button onClick={handleReply} disabled={sending || !replyText.trim()}>
                Отправить
              </Button>
            </div>
          </>
        )}
      </section>

      {/* Right: client card */}
      <aside className="w-72 border-l flex flex-col bg-muted/20 p-4 overflow-y-auto">
        {!clientCard ? (
          <p className="text-sm text-muted-foreground">
            {selectedConversation ? "Загрузка клиента…" : "Выберите диалог"}
          </p>
        ) : (
          <div className="space-y-4">
            <h3 className="font-semibold">Клиент</h3>
            <div className="text-sm space-y-1">
              <p>
                <span className="text-muted-foreground">Имя:</span>{" "}
                {clientCard.full_name || "—"}
              </p>
              <p>
                <span className="text-muted-foreground">Телефон:</span>{" "}
                {clientCard.phone || "—"}
              </p>
              <p>
                <span className="text-muted-foreground">Email:</span>{" "}
                {clientCard.email || "—"}
              </p>
              <p>
                <span className="text-muted-foreground">Статус:</span> {clientCard.status === "lead" ? "Лид" : clientCard.status === "patient" ? "Пациент" : clientCard.status === "inactive" ? "Неактивен" : clientCard.status}
              </p>
            </div>
            <div className="pt-2 border-t">
              <p className="text-xs text-muted-foreground mb-1">Предложенный ответ (ИИ)</p>
              <p className="text-sm text-muted-foreground italic">—</p>
            </div>
            <Link href={`/appointments?new=1&client=${clientCard.id}`}>
              <Button variant="outline" size="sm" className="w-full">
                Записать на приём
              </Button>
            </Link>
          </div>
        )}
      </aside>
    </div>
  );
}
