"use client";

import { useEffect, useRef, useState, useCallback } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useInboxStore } from "@/stores/inboxStore";
import {
  useConversations,
  useConversationMessages,
  useReplyMutation,
  useUpdateConversationStatusMutation,
} from "@/hooks/useConversations";
import { useDebounce } from "@/hooks/useDebounce";
import { useClient } from "@/hooks/useClients";
import { useUsers } from "@/hooks/useUsers";
import { ChatBubble } from "@/components/widget/ChatBubble";
import { Button } from "@/components/ui/button";
import { conversationAiApi, type AIContextResponse } from "@/lib/api";
import { useBranches, useDoctors, useServices, useServiceAvailability } from "@/hooks/useTenantData";
import { useCreateAppointmentMutation, useRescheduleAppointmentMutation, useSlots, useAppointments } from "@/hooks/useAppointments";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";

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
    ? (() => {
        // NEXT_PUBLIC_API_URL может быть как:
        // - http://host:8000
        // - http://host:8000/api/v1
        // Для websocket нам нужен base: ws://host:8000 + /api/v1.
        const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";
        const apiRoot = apiUrl.replace(/\/api\/v1\/?$/, "");
        return apiRoot.replace(/^http/, "ws") + "/api/v1";
      })()
    : "";

export default function InboxPage() {
  const queryClient = useQueryClient();
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [channelFilter, setChannelFilter] = useState<string>("");
  const [search, setSearch] = useState("");
  const [replyText, setReplyText] = useState("");
  const [mobileView, setMobileView] = useState<"list" | "chat">("list");
  const debouncedSearch = useDebounce(search, 300);
  const { selectedConversation, setSelectedConversation, appendMessage, wsConnected, setWsConnected } =
    useInboxStore();

  const { data: conversations = [], isLoading: loading } = useConversations({
    status: statusFilter || undefined,
    channel: channelFilter || undefined,
    search: debouncedSearch || undefined,
    size: 50,
  });
  const selectedId = selectedConversation?.id ?? null;
  const { data: messages = [] } = useConversationMessages(selectedId);
  const { data: clientCard } = useClient(selectedConversation?.client_id ?? null);
  const replyMutation = useReplyMutation();
  const updateStatusMutation = useUpdateConversationStatusMutation();
  const { data: users = [] } = useUsers();
  const { data: branches = [] } = useBranches();
  const { data: doctors = [] } = useDoctors();
  const { data: services = [] } = useServices();
  const { data: serviceAvailability = [] } = useServiceAvailability();

  const [bookDoctorId, setBookDoctorId] = useState("");
  const [bookBranchId, setBookBranchId] = useState("");
  const [bookServiceId, setBookServiceId] = useState("");
  const [bookDate, setBookDate] = useState<string>("");
  const [selectedSlotStart, setSelectedSlotStart] = useState<string>("");
  const [bookingError, setBookingError] = useState<string | null>(null);
  const [createdAppointmentId, setCreatedAppointmentId] = useState<string | null>(null);

  // Reset booking form when changing conversation
  useEffect(() => {
    setBookDoctorId("");
    setBookBranchId("");
    setBookServiceId("");
    setBookDate("");
    setSelectedSlotStart("");
    setBookingError(null);
    setCreatedAppointmentId(null);
  }, [selectedId]);

  const availableServiceIds = bookDoctorId && bookBranchId
    ? new Set(
        serviceAvailability
          .filter((a) => a.doctor_id === bookDoctorId && a.branch_id === bookBranchId)
          .map((a) => a.service_id)
      )
    : null;
  useEffect(() => {
    if (availableServiceIds != null && bookServiceId && !availableServiceIds.has(bookServiceId)) {
      setBookServiceId("");
      setSelectedSlotStart("");
    }
  }, [availableServiceIds, bookServiceId]);

  const slotFrom = bookDate ? `${bookDate}T00:00:00` : undefined;
  const slotTo = bookDate ? `${bookDate}T23:59:59` : undefined;
  const { data: slots = [] } = useSlots({
    doctor_id: bookDoctorId || undefined,
    branch_id: bookBranchId || undefined,
    service_id: bookServiceId || undefined,
    from_date: slotFrom,
    to_date: slotTo,
  });
  const createAppointment = useCreateAppointmentMutation();
  const rescheduleAppointment = useRescheduleAppointmentMutation();
  const { data: clientAppointments = [] } = useAppointments(
    clientCard?.id ? { client_id: clientCard.id, size: 10 } : undefined,
    { enabled: !!clientCard?.id }
  );

  useEffect(() => {
    if (!clientAppointments || clientAppointments.length === 0) return;
    // Prefer the latest non-cancelled appointment for quick edit.
    const sorted = [...clientAppointments].sort((a, b) => (a.start_at < b.start_at ? 1 : -1));
    const latest = sorted.find((a) => a.status !== "cancelled") || sorted[0];
    if (latest?.id) setCreatedAppointmentId(latest.id);
  }, [clientAppointments]);

  const { data: aiContext } = useQuery<AIContextResponse>({
    queryKey: ["ai-context", selectedId],
    queryFn: () => (selectedId ? conversationAiApi.getAiContext("", selectedId) : Promise.reject()),
    enabled: !!selectedId,
  });

  const wsRef = useRef<WebSocket | null>(null);
  const selectedIdRef = useRef<string | null>(null);
  selectedIdRef.current = selectedId;

  useEffect(() => {
    if (!WS_BASE) return;
    let cancelled = false;
    const url = `${WS_BASE}/ws/inbox`;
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
          queryClient.invalidateQueries({ queryKey: ["conversations"] });
          if (selectedIdRef.current === data.conversation_id) {
            queryClient.invalidateQueries({ queryKey: ["conversation-messages", data.conversation_id] });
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
      if (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CLOSING) ws.close();
    };
  }, [queryClient, setWsConnected, appendMessage]);

  const handleReply = useCallback(async () => {
    if (!selectedConversation || !replyText.trim()) return;
    try {
      await replyMutation.mutateAsync({ conversationId: selectedConversation.id, text: replyText.trim() });
      setReplyText("");
    } catch (e) { console.error(e); }
  }, [selectedConversation, replyText, replyMutation]);

  const handleAssignOperator = useCallback(async (userId: string | null) => {
    if (!selectedConversation) return;
    await updateStatusMutation.mutateAsync({
      conversationId: selectedConversation.id,
      data: { status: selectedConversation.status, assigned_user_id: userId },
    });
  }, [selectedConversation, updateStatusMutation]);

  const useSuggestedReply = useCallback(() => {
    if (aiContext?.suggested_response) setReplyText(aiContext.suggested_response);
  }, [aiContext]);

  const insertMention = useCallback((userEmail: string) => {
    const mention = `@${userEmail} `;
    setReplyText((prev) => (prev.trim() ? `${prev.trim()} ${mention}` : mention));
  }, []);

  const handleBook = useCallback(async () => {
    if (!selectedConversation || !clientCard) return;
    if (!bookDoctorId || !bookBranchId || !bookServiceId || !selectedSlotStart) {
      setBookingError("Выберите врача, филиал, услугу, дату и слот.");
      return;
    }
    setBookingError(null);
    try {
      const appt = await createAppointment.mutateAsync({
        client_id: clientCard.id,
        doctor_id: bookDoctorId,
        branch_id: bookBranchId,
        service_id: bookServiceId,
        start_at: selectedSlotStart,
        source: "inbox_operator",
      });
      setCreatedAppointmentId(appt?.id || null);
      // Mark conversation as scheduled
      await updateStatusMutation.mutateAsync({
        conversationId: selectedConversation.id,
        data: { status: "scheduled" },
      });
      // refresh UI
      queryClient.invalidateQueries({ queryKey: ["appointments"] });
      queryClient.invalidateQueries({ queryKey: ["conversations"] });
    } catch (e) {
      setBookingError(e instanceof Error ? e.message : "Ошибка записи");
    }
  }, [
    selectedConversation,
    clientCard,
    bookDoctorId,
    bookBranchId,
    bookServiceId,
    selectedSlotStart,
    createAppointment,
    updateStatusMutation,
    queryClient,
  ]);

  const handleReschedule = useCallback(async () => {
    if (!createdAppointmentId || !selectedSlotStart) return;
    setBookingError(null);
    try {
      await rescheduleAppointment.mutateAsync({
        appointmentId: createdAppointmentId,
        data: { start_at: selectedSlotStart },
      });
      if (selectedConversation) {
        await updateStatusMutation.mutateAsync({
          conversationId: selectedConversation.id,
          data: { status: "scheduled" },
        });
      }
      queryClient.invalidateQueries({ queryKey: ["appointments"] });
    } catch (e) {
      setBookingError(e instanceof Error ? e.message : "Ошибка переноса записи");
    }
  }, [createdAppointmentId, selectedSlotStart, rescheduleAppointment, selectedConversation, updateStatusMutation, queryClient]);

  // Auto-fill from AI extracted entities (date/time). We map date => bookDate and select nearest slot by time.
  useEffect(() => {
    if (!aiContext?.extracted_entities) return;
    const ent = aiContext.extracted_entities;
    const dateStr = (ent.date || "").trim();
    const timeStr = (ent.time || "").trim();
    if (dateStr && !bookDate) {
      // Accept YYYY-MM-DD or DD.MM.YYYY
      const m1 = dateStr.match(/^(\d{4})-(\d{2})-(\d{2})$/);
      const m2 = dateStr.match(/^(\d{2})\.(\d{2})\.(\d{4})$/);
      if (m1) setBookDate(`${m1[1]}-${m1[2]}-${m1[3]}`);
      if (m2) setBookDate(`${m2[3]}-${m2[2]}-${m2[1]}`);
    }
    // time-based slot select happens below when slots are available
    if (timeStr && slots.length > 0 && !selectedSlotStart) {
      const tm = timeStr.match(/^(\d{1,2}):(\d{2})$/);
      if (!tm) return;
      const hh = Number(tm[1]);
      const mm = Number(tm[2]);
      const targetMin = hh * 60 + mm;
      let best: { s: string; diff: number } | null = null;
      for (const s of slots) {
        const d = new Date(s.start_at);
        const diff = Math.abs((d.getHours() * 60 + d.getMinutes()) - targetMin);
        if (!best || diff < best.diff) best = { s: s.start_at, diff };
      }
      if (best) setSelectedSlotStart(best.s);
    }
  }, [aiContext?.extracted_entities, bookDate, slots, selectedSlotStart]);

  const onSelectConversation = useCallback((c: (typeof conversations)[0]) => {
    setSelectedConversation(c);
    setMobileView("chat");
  }, [setSelectedConversation]);

  return (
    <div className="flex h-[calc(100vh-6rem)] md:h-[calc(100vh-8rem)] gap-0 border rounded-lg overflow-hidden bg-card">
      {/* Left: conversation list */}
      <aside className={`w-80 border-r flex flex-col bg-muted/30 shrink-0 lg:flex ${mobileView === "list" ? "flex" : "hidden lg:flex"}`}>
        <div className="p-2 border-b flex items-center gap-2">
          <span className="text-xs font-medium text-muted-foreground shrink-0">
            {wsConnected ? "● В сети" : "○ Не в сети"}
          </span>
        </div>
        <div className="p-2 space-y-2">
          <input
            type="search"
            placeholder="Поиск по клиенту / тексту..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full rounded border border-input px-2 py-1.5 text-sm"
            aria-label="Поиск диалогов"
          />
          <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="w-full rounded border border-input px-2 py-1.5 text-sm">
            <option value="">Все статусы</option>
            <option value="new">Новый</option>
            <option value="in_progress">В работе</option>
            <option value="waiting_for_client">Ожидание клиента</option>
            <option value="waiting_for_admin">Ожидание оператора</option>
            <option value="escalated">Эскалирован</option>
            <option value="scheduled">Записан</option>
            <option value="closed">Закрыт</option>
            <option value="lost">Потерян</option>
          </select>
          <select value={channelFilter} onChange={(e) => setChannelFilter(e.target.value)} className="w-full rounded border border-input px-2 py-1.5 text-sm">
            <option value="">Все каналы</option>
            <option value="web_widget">Виджет</option>
            <option value="whatsapp">WhatsApp</option>
            <option value="email">Email</option>
          </select>
        </div>
        <ul className="flex-1 overflow-y-auto p-2 space-y-1">
          {loading ? (
            <li className="text-sm text-muted-foreground">Загрузка...</li>
          ) : conversations.length === 0 ? (
            <li className="text-sm text-muted-foreground">Нет диалогов</li>
          ) : (
            conversations.map((c) => (
              <li key={c.id}>
                <button
                  type="button"
                  onClick={() => onSelectConversation(c)}
                  className={`w-full text-left rounded-lg px-3 py-2 text-sm border transition-colors ${
                    selectedConversation?.id === c.id ? "bg-primary/10 border-primary" : "border-transparent hover:bg-muted/50"
                  }`}
                >
                  <span className="font-medium truncate block">Клиент {c.client_id.slice(0, 8)}</span>
                  <span className="text-muted-foreground text-xs">{STATUS_LABEL[c.status] ?? c.status}</span>
                  <span className="ml-1 text-xs bg-muted px-1 rounded">{c.channel}</span>
                </button>
              </li>
            ))
          )}
        </ul>
      </aside>

      {/* Center: chat */}
      <section className={`flex-1 flex flex-col min-w-0 min-h-0 ${mobileView === "list" ? "hidden lg:flex" : "flex"}`}>
        {!selectedConversation ? (
          <div className="flex-1 flex items-center justify-center text-muted-foreground">Выберите диалог</div>
        ) : (
          <>
            <div className="p-2 border-b text-sm text-muted-foreground flex items-center gap-2 flex-wrap">
              <button type="button" onClick={() => setMobileView("list")} className="lg:hidden p-1 rounded hover:bg-muted" aria-label="Назад к списку">
                <ArrowLeft className="h-4 w-4" />
              </button>
              <span>Диалог {selectedConversation.id.slice(0, 8)} · {STATUS_LABEL[selectedConversation.status] ?? selectedConversation.status}</span>
              <select
                value={selectedConversation.assigned_user_id || ""}
                onChange={(e) => handleAssignOperator(e.target.value || null)}
                className="ml-auto rounded border border-input px-2 py-1 text-xs"
              >
                <option value="">Не назначен</option>
                {users.map((u) => (
                  <option key={u.id} value={u.id}>{u.email}</option>
                ))}
              </select>
            </div>
            <div className="flex-1 overflow-y-auto p-4 space-y-3">
              {messages.map((m) => (
                <ChatBubble
                  key={m.id}
                  text={m.text}
                  sender={m.sender_type === "client" ? "client" : m.sender_type === "ai" ? "ai" : "human"}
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
                aria-label="Введите ответ"
              />
              <select
                onChange={(e) => {
                  if (e.target.value) insertMention(e.target.value);
                  e.currentTarget.value = "";
                }}
                className="rounded border border-input px-2 py-2 text-xs w-36"
                aria-label="Упомянуть оператора"
                defaultValue=""
              >
                <option value="" disabled>Упомянуть</option>
                {users.map((u) => (
                  <option key={u.id} value={u.email}>{u.email}</option>
                ))}
              </select>
              <Button onClick={handleReply} disabled={replyMutation.isPending || !replyText.trim()}>Отправить</Button>
            </div>
          </>
        )}
      </section>

      {/* Right: client card + AI context */}
      <aside className="hidden lg:flex w-72 border-l flex-col bg-muted/20 p-4 overflow-y-auto shrink-0">
        {selectedConversation && !clientCard ? (
          <p className="text-sm text-muted-foreground">Загрузка клиента...</p>
        ) : !selectedConversation ? (
          <p className="text-sm text-muted-foreground">Выберите диалог</p>
        ) : clientCard ? (
          <div className="space-y-4">
            <h3 className="font-semibold">Клиент</h3>
            <div className="text-sm space-y-1">
              <p><span className="text-muted-foreground">Имя:</span> {clientCard.full_name || "—"}</p>
              <p><span className="text-muted-foreground">Телефон:</span> {clientCard.phone || "—"}</p>
              <p><span className="text-muted-foreground">Email:</span> {clientCard.email || "—"}</p>
              <p><span className="text-muted-foreground">Статус:</span> {clientCard.status === "lead" ? "Лид" : clientCard.status === "patient" ? "Пациент" : clientCard.status === "inactive" ? "Неактивен" : clientCard.status}</p>
            </div>

            {clientCard.ai_summary && (
              <div className="pt-2 border-t">
                <p className="text-xs text-muted-foreground mb-1">AI Summary</p>
                <p className="text-sm">{clientCard.ai_summary}</p>
              </div>
            )}

            <div className="pt-2 border-t">
              <p className="text-xs text-muted-foreground mb-1">Последняя классификация</p>
              {aiContext?.intent ? (
                <div className="text-sm space-y-1">
                  <p><span className="text-muted-foreground">Intent:</span> {aiContext.intent} ({((aiContext.confidence ?? 0) * 100).toFixed(0)}%)</p>
                  {aiContext.escalation_required && (
                    <p className="text-xs text-red-600">Эскалация: {aiContext.escalation_reason || "да"}</p>
                  )}
                </div>
              ) : (
                <p className="text-sm text-muted-foreground italic">Нет данных</p>
              )}
            </div>

            {aiContext?.suggested_response && (
              <div className="pt-2 border-t">
                <p className="text-xs text-muted-foreground mb-1">Предложенный ответ (ИИ)</p>
                <p className="text-sm italic">{aiContext.suggested_response}</p>
                <Button variant="outline" size="sm" className="mt-1 w-full" onClick={useSuggestedReply}>
                  Использовать
                </Button>
              </div>
            )}

            <div className="pt-2 border-t space-y-2">
              <p className="text-xs text-muted-foreground">Запись на приём</p>
              {bookingError && <p className="text-xs text-destructive">{bookingError}</p>}
              <div className="space-y-2">
                <select
                  value={bookDoctorId}
                  onChange={(e) => { setBookDoctorId(e.target.value); setSelectedSlotStart(""); }}
                  className="w-full rounded border border-input px-2 py-1.5 text-xs"
                >
                  <option value="">Врач</option>
                  {doctors.map((d) => (
                    <option key={d.id} value={d.id}>{d.full_name}</option>
                  ))}
                </select>

                <select
                  value={bookBranchId}
                  onChange={(e) => { setBookBranchId(e.target.value); setSelectedSlotStart(""); }}
                  className="w-full rounded border border-input px-2 py-1.5 text-xs"
                >
                  <option value="">Филиал</option>
                  {branches.map((b) => (
                    <option key={b.id} value={b.id}>{b.name}</option>
                  ))}
                </select>

                <select
                  value={bookServiceId}
                  onChange={(e) => { setBookServiceId(e.target.value); setSelectedSlotStart(""); }}
                  className="w-full rounded border border-input px-2 py-1.5 text-xs"
                  disabled={availableServiceIds != null && availableServiceIds.size === 0}
                >
                  <option value="">Услуга</option>
                  {(availableServiceIds != null
                    ? services.filter((s) => availableServiceIds.has(s.id))
                    : services
                  ).map((s) => (
                    <option key={s.id} value={s.id}>{s.name}</option>
                  ))}
                </select>

                <input
                  type="date"
                  value={bookDate}
                  onChange={(e) => { setBookDate(e.target.value); setSelectedSlotStart(""); }}
                  className="w-full rounded border border-input px-2 py-1.5 text-xs"
                />

                <div className="border rounded p-2 max-h-28 overflow-y-auto flex flex-wrap gap-1">
                  {(!bookDoctorId || !bookBranchId || !bookServiceId || !bookDate) ? (
                    <p className="text-[11px] text-muted-foreground">
                      Выберите врача, филиал, услугу и дату — появятся слоты.
                    </p>
                  ) : slots.length === 0 ? (
                    <p className="text-[11px] text-muted-foreground">Нет слотов на выбранную дату.</p>
                  ) : (
                    slots.map((slot) => (
                      <button
                        key={slot.start_at}
                        type="button"
                        onClick={() => setSelectedSlotStart(slot.start_at)}
                        className={`rounded px-2 py-1 text-[11px] border ${
                          selectedSlotStart === slot.start_at ? "bg-primary text-primary-foreground" : "bg-muted/50"
                        }`}
                      >
                        {new Date(slot.start_at).toLocaleString("ru-RU", { hour: "2-digit", minute: "2-digit" })}
                      </button>
                    ))
                  )}
                </div>
              </div>

              <Button
                size="sm"
                className="w-full"
                onClick={handleBook}
                disabled={createAppointment.isPending || !selectedSlotStart}
              >
                Записать на приём
              </Button>

              <Button
                variant="outline"
                size="sm"
                className="w-full"
                onClick={handleReschedule}
                disabled={rescheduleAppointment.isPending || !createdAppointmentId || !selectedSlotStart}
              >
                Редактировать (перенести)
              </Button>

              <Link href={`/appointments?new=1&client=${clientCard.id}`}>
                <Button variant="outline" size="sm" className="w-full">Открыть календарь</Button>
              </Link>
            </div>
          </div>
        ) : null}
      </aside>
    </div>
  );
}
