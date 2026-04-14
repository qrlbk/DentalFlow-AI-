"use client";

import { useEffect, useLayoutEffect, useRef, useState, useCallback, useMemo } from "react";
import { useLocale, useTranslations } from "next-intl";
import { useQuery, useQueries, useQueryClient } from "@tanstack/react-query";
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
import {
  clientsApi,
  conversationAiApi,
  type AIContextResponse,
  type ClientResponse,
} from "@/lib/api";
import { conversationListTitle, formatMessageTime, formatShortDateTime } from "@/lib/inbox-display";
import { PageHeader } from "@/components/layout/PageHeader";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { useBranches, useDoctors, useServices, useServiceAvailability } from "@/hooks/useTenantData";
import { useCreateAppointmentMutation, useRescheduleAppointmentMutation, useSlots, useAppointments } from "@/hooks/useAppointments";
import { useRouter } from "@/i18n/navigation";
import { ArrowLeft, Inbox, MessageSquare } from "lucide-react";
import { intlLocaleForAppLocale } from "@/lib/intl-locale";
import { cn } from "@/lib/utils";

/** Max height of reply field (px); then scroll inside the textarea. ~6–7 lines at 15px. */
const REPLY_TEXTAREA_MAX_HEIGHT_PX = 168;

const CONV_STATUS_KEYS = [
  "new",
  "in_progress",
  "waiting_for_client",
  "waiting_for_admin",
  "escalated",
  "scheduled",
  "closed",
  "lost",
] as const;

const WS_BASE =
  typeof window !== "undefined"
    ? (() => {
        const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";
        const apiRoot = apiUrl.replace(/\/api\/v1\/?$/, "");
        return apiRoot.replace(/^http/, "ws") + "/api/v1";
      })()
    : "";

export default function InboxPage() {
  const t = useTranslations("inbox");
  const tc = useTranslations("common");
  const tcs = useTranslations("clients");
  const ts = useTranslations("inbox.status");
  const locale = useLocale();
  const dateLocale = intlLocaleForAppLocale(locale);
  const router = useRouter();

  const convStatusLabel = (s: string) =>
    (CONV_STATUS_KEYS as readonly string[]).includes(s) ? ts(s as (typeof CONV_STATUS_KEYS)[number]) : s;

  const clientStatusLabel = (s: string) => {
    if (s === "lead") return tcs("lead");
    if (s === "patient") return tcs("patient");
    if (s === "inactive") return tcs("inactive");
    return s;
  };

  const queryClient = useQueryClient();
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [channelFilter, setChannelFilter] = useState<string>("");
  const [search, setSearch] = useState("");
  const [replyText, setReplyText] = useState("");
  const [mobileView, setMobileView] = useState<"list" | "chat">("list");
  const debouncedSearch = useDebounce(search, 300);
  const { selectedConversation, setSelectedConversation, wsConnected, setWsConnected } = useInboxStore();

  const { data: conversations = [], isLoading: loading } = useConversations({
    status: statusFilter || undefined,
    channel: channelFilter || undefined,
    search: debouncedSearch || undefined,
    size: 50,
  });

  const clientIds = useMemo(
    () => Array.from(new Set(conversations.map((c) => c.client_id))),
    [conversations]
  );
  const clientQueries = useQueries({
    queries: clientIds.map((id) => ({
      queryKey: ["client", id] as const,
      queryFn: () => clientsApi.get("", id),
      staleTime: 5 * 60 * 1000,
    })),
  });
  const clientById = useMemo(() => {
    const m = new Map<string, ClientResponse>();
    clientIds.forEach((id, i) => {
      const row = clientQueries[i]?.data;
      if (row) m.set(id, row);
    });
    return m;
  }, [clientIds, clientQueries]);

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

  useEffect(() => {
    setBookDoctorId("");
    setBookBranchId("");
    setBookServiceId("");
    setBookDate("");
    setSelectedSlotStart("");
    setBookingError(null);
    setCreatedAppointmentId(null);
  }, [selectedId]);

  const availableServiceIds = useMemo(() => {
    if (!bookDoctorId || !bookBranchId) return null;
    return new Set(
      serviceAvailability
        .filter((a) => a.doctor_id === bookDoctorId && a.branch_id === bookBranchId)
        .map((a) => a.service_id)
    );
  }, [bookDoctorId, bookBranchId, serviceAvailability]);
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
  const messagesScrollRef = useRef<HTMLDivElement | null>(null);
  const replyTextareaRef = useRef<HTMLTextAreaElement | null>(null);
  const selectedIdRef = useRef<string | null>(null);
  selectedIdRef.current = selectedId;

  const syncReplyTextareaSize = useCallback(() => {
    const el = replyTextareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    const sh = el.scrollHeight;
    const next = Math.min(sh, REPLY_TEXTAREA_MAX_HEIGHT_PX);
    el.style.height = `${next}px`;
    el.style.overflowY = sh > REPLY_TEXTAREA_MAX_HEIGHT_PX ? "auto" : "hidden";
  }, []);

  useLayoutEffect(() => {
    syncReplyTextareaSize();
  }, [replyText, selectedId, syncReplyTextareaSize]);

  useEffect(() => {
    const el = messagesScrollRef.current;
    if (!el) return;
    el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
  }, [selectedId, messages.length]);

  const handleConversationStatusChange = useCallback(
    async (nextStatus: string) => {
      if (!selectedConversation) return;
      const res = await updateStatusMutation.mutateAsync({
        conversationId: selectedConversation.id,
        data: {
          status: nextStatus,
          assigned_user_id: selectedConversation.assigned_user_id,
        },
      });
      setSelectedConversation(res);
    },
    [selectedConversation, updateStatusMutation, setSelectedConversation]
  );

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
        if (data.type === "human_reply") {
          const cid =
            typeof data.conversation_id === "string"
              ? data.conversation_id
              : selectedIdRef.current;
          if (cid) {
            queryClient.invalidateQueries({ queryKey: ["conversations"] });
            queryClient.invalidateQueries({ queryKey: ["conversation-messages", cid] });
          }
        }
      } catch (err) {
        console.warn("inbox WebSocket message parse failed", err);
      }
    };
    return () => {
      cancelled = true;
      wsRef.current = null;
      if (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CLOSING) ws.close();
    };
  }, [queryClient, setWsConnected]);

  const handleReply = useCallback(async () => {
    if (!selectedConversation || !replyText.trim()) return;
    try {
      await replyMutation.mutateAsync({ conversationId: selectedConversation.id, text: replyText.trim() });
      setReplyText("");
    } catch (e) { console.error(e); }
  }, [selectedConversation, replyText, replyMutation]);

  const handleAssignOperator = useCallback(
    async (userId: string | null) => {
      if (!selectedConversation) return;
      const res = await updateStatusMutation.mutateAsync({
        conversationId: selectedConversation.id,
        data: { status: selectedConversation.status, assigned_user_id: userId },
      });
      setSelectedConversation(res);
    },
    [selectedConversation, updateStatusMutation, setSelectedConversation]
  );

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
      setBookingError(t("bookingErrorFields"));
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
      await updateStatusMutation.mutateAsync({
        conversationId: selectedConversation.id,
        data: { status: "scheduled" },
      });
      queryClient.invalidateQueries({ queryKey: ["appointments"] });
      queryClient.invalidateQueries({ queryKey: ["conversations"] });
    } catch (e) {
      setBookingError(e instanceof Error ? e.message : t("bookingError"));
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
    t,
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
      setBookingError(e instanceof Error ? e.message : t("rescheduleError"));
    }
  }, [createdAppointmentId, selectedSlotStart, rescheduleAppointment, selectedConversation, updateStatusMutation, queryClient, t]);

  useEffect(() => {
    if (!aiContext?.extracted_entities) return;
    const ent = aiContext.extracted_entities;
    const dateStr = (ent.date || "").trim();
    const timeStr = (ent.time || "").trim();
    if (dateStr && !bookDate) {
      const m1 = dateStr.match(/^(\d{4})-(\d{2})-(\d{2})$/);
      const m2 = dateStr.match(/^(\d{2})\.(\d{2})\.(\d{4})$/);
      if (m1) setBookDate(`${m1[1]}-${m1[2]}-${m1[3]}`);
      if (m2) setBookDate(`${m2[3]}-${m2[2]}-${m2[1]}`);
    }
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

  const channelBadgeClass = (ch: string) => {
    if (ch === "whatsapp") return "bg-emerald-500/15 text-emerald-800 dark:text-emerald-200";
    if (ch === "email") return "bg-sky-500/15 text-sky-800 dark:text-sky-200";
    return "bg-primary/10 text-primary";
  };

  const channelLabel = (ch: string) => {
    if (ch === "web_widget") return t("channel_web_widget");
    if (ch === "whatsapp") return t("channel_whatsapp");
    if (ch === "email") return t("channel_email");
    return ch;
  };

  const activeClientPreview = selectedConversation
    ? clientById.get(selectedConversation.client_id)
    : undefined;
  const chatHeaderClient = clientCard ?? activeClientPreview;

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4 overflow-hidden">
      <PageHeader title={t("pageTitle")} description={t("pageHint")} className="shrink-0" />
      <div className="flex min-h-0 flex-1 divide-x divide-border overflow-hidden rounded-2xl border border-border/80 bg-card shadow-sm ring-1 ring-border/50 dark:ring-border/30">
      <aside
        className={`flex min-h-0 w-[min(100%,20rem)] shrink-0 flex-col bg-muted/20 lg:w-80 ${mobileView === "list" ? "flex" : "hidden lg:flex"}`}
      >
        <div className="flex items-center justify-between gap-2 border-b border-border/80 bg-card/40 px-3 py-2.5">
          <span className="text-xs font-semibold tracking-tight text-foreground">
            {loading ? "—" : t("listCount", { count: conversations.length })}
          </span>
          <span
            className={`inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${
              wsConnected
                ? "border-emerald-500/35 bg-emerald-500/10 text-emerald-900 dark:text-emerald-100"
                : "border-border bg-muted text-muted-foreground"
            }`}
            title={wsConnected ? t("connectionLive") : t("connectionOff")}
          >
            <span
              className={`h-1.5 w-1.5 shrink-0 rounded-full ${wsConnected ? "bg-emerald-500 shadow-[0_0_0_2px] shadow-emerald-500/40" : "bg-muted-foreground/50"}`}
              aria-hidden
            />
            {wsConnected ? t("connectionShortOn") : t("connectionShortOff")}
          </span>
        </div>
        <div className="border-b border-border/80 p-3">
          <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">{t("filtersGroup")}</p>
          <div className="space-y-3 rounded-xl border border-border/60 bg-card/80 p-3 shadow-inner">
            <div className="space-y-1.5">
              <Label htmlFor="inbox-search" className="text-xs text-muted-foreground">
                {t("searchLabel")}
              </Label>
              <Input
                id="inbox-search"
                type="search"
                placeholder={t("searchPlaceholder")}
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="h-9 text-sm"
                aria-label={t("searchAria")}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="inbox-status" className="text-xs text-muted-foreground">
                {t("allStatuses")}
              </Label>
              <Select
                id="inbox-status"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="h-9 text-sm"
              >
                <option value="">{t("allStatuses")}</option>
                {CONV_STATUS_KEYS.map((k) => (
                  <option key={k} value={k}>
                    {ts(k)}
                  </option>
                ))}
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="inbox-channel" className="text-xs text-muted-foreground">
                {t("allChannels")}
              </Label>
              <Select
                id="inbox-channel"
                value={channelFilter}
                onChange={(e) => setChannelFilter(e.target.value)}
                className="h-9 text-sm"
              >
                <option value="">{t("allChannels")}</option>
                <option value="web_widget">{t("channel_web_widget")}</option>
                <option value="whatsapp">{t("channel_whatsapp")}</option>
                <option value="email">{t("channel_email")}</option>
              </Select>
            </div>
          </div>
        </div>
        <ul className="min-h-0 flex-1 space-y-0.5 overflow-y-auto overscroll-y-contain p-2 [scrollbar-gutter:stable]">
          {loading ? (
            <>
              {Array.from({ length: 7 }).map((_, i) => (
                <li key={i} className="px-0.5 py-1">
                  <div className="h-[4.25rem] animate-pulse rounded-xl bg-muted/70" />
                </li>
              ))}
            </>
          ) : conversations.length === 0 ? (
            <li className="px-2 py-8 text-center">
              <Inbox className="mx-auto h-9 w-9 text-muted-foreground/40" aria-hidden />
              <p className="mt-3 text-sm font-medium text-foreground">{t("noConversations")}</p>
              <p className="mt-1 text-xs leading-relaxed text-muted-foreground">{t("emptyInboxHint")}</p>
              <Button type="button" variant="outline" size="sm" className="mt-4 w-full" onClick={() => router.push("/settings")}>
                {t("emptyInboxCta")}
              </Button>
            </li>
          ) : (
            conversations.map((c) => {
              const rowClient = clientById.get(c.client_id);
              const title = conversationListTitle(rowClient, c.client_id, (args) => t("listIdSuffix", args));
              const activity = formatShortDateTime(c.last_message_at, dateLocale);
              const isActive = selectedConversation?.id === c.id;
              return (
                <li key={c.id}>
                  <button
                    type="button"
                    aria-current={isActive ? "true" : undefined}
                    onClick={() => onSelectConversation(c)}
                    className={`w-full rounded-xl border px-3 py-2.5 text-left text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background ${
                      isActive
                        ? "border-primary/50 bg-primary/[0.08] shadow-sm ring-1 ring-primary/15"
                        : "border-transparent hover:bg-muted/70 active:bg-muted/90"
                    }`}
                  >
                    <span className="line-clamp-1 block font-medium text-foreground">{title}</span>
                    <div className="mt-1.5 flex flex-wrap items-center gap-1">
                      <span
                        className={`inline-flex rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${channelBadgeClass(c.channel)}`}
                      >
                        {channelLabel(c.channel)}
                      </span>
                      <span className="rounded-full bg-muted/90 px-2 py-0.5 text-[10px] font-medium text-muted-foreground">
                        {convStatusLabel(c.status)}
                      </span>
                    </div>
                    <p className="mt-1 text-[11px] tabular-nums text-muted-foreground">
                      {activity ? `${t("lastActivity")}: ${activity}` : t("noActivityYet")}
                    </p>
                  </button>
                </li>
              );
            })
          )}
        </ul>
      </aside>

      <section
        className={`flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden bg-background ${mobileView === "list" ? "hidden lg:flex" : "flex"}`}
      >
        {!selectedConversation ? (
          <div className="flex min-h-0 flex-1 flex-col items-center justify-center gap-2 p-8 text-center">
            <div className="max-w-sm rounded-2xl border border-dashed border-border/90 bg-muted/20 px-8 py-10">
              <MessageSquare className="mx-auto h-10 w-10 text-muted-foreground/45" aria-hidden />
              <p className="mt-4 text-sm font-semibold text-foreground">{t("pickChatTitle")}</p>
              <p className="mt-2 text-xs leading-relaxed text-muted-foreground">{t("pickChatHint")}</p>
            </div>
          </div>
        ) : (
          <>
            <header className="flex shrink-0 flex-wrap items-start gap-2 border-b border-border/80 bg-muted/15 px-3 py-3 sm:items-center sm:gap-3">
              <button
                type="button"
                onClick={() => setMobileView("list")}
                className="shrink-0 rounded-lg p-2 text-muted-foreground transition-colors hover:bg-muted hover:text-foreground lg:hidden"
                aria-label={t("backToListAria")}
              >
                <ArrowLeft className="h-4 w-4" />
              </button>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="truncate text-base font-semibold tracking-tight text-foreground">
                    {chatHeaderClient?.full_name?.trim() || chatHeaderClient?.phone || t("unnamedLead")}
                  </h2>
                  <span
                    className={`shrink-0 rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${channelBadgeClass(selectedConversation.channel)}`}
                  >
                    {channelLabel(selectedConversation.channel)}
                  </span>
                </div>
                <p className="mt-0.5 truncate font-mono text-[11px] text-muted-foreground" title={selectedConversation.id}>
                  {t("conversationId")}: {selectedConversation.id}
                </p>
              </div>
              <div className="flex w-full flex-col gap-2 sm:w-auto sm:min-w-[11rem]">
                <div className="space-y-1">
                  <Label htmlFor="inbox-status-thread" className="text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
                    {t("statusField")}
                  </Label>
                  <Select
                    id="inbox-status-thread"
                    value={selectedConversation.status}
                    onChange={(e) => void handleConversationStatusChange(e.target.value)}
                    className="h-9 text-xs"
                    disabled={updateStatusMutation.isPending}
                  >
                    {CONV_STATUS_KEYS.map((k) => (
                      <option key={k} value={k}>
                        {ts(k)}
                      </option>
                    ))}
                  </Select>
                </div>
                <div className="space-y-1">
                  <Label htmlFor="inbox-assign" className="text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
                    {t("assignField")}
                  </Label>
                  <Select
                    id="inbox-assign"
                    value={selectedConversation.assigned_user_id || ""}
                    onChange={(e) => void handleAssignOperator(e.target.value || null)}
                    className="h-9 text-xs"
                    disabled={updateStatusMutation.isPending}
                  >
                    <option value="">{t("unassigned")}</option>
                    {users.map((u) => (
                      <option key={u.id} value={u.id}>
                        {u.email}
                      </option>
                    ))}
                  </Select>
                </div>
              </div>
            </header>
            <div
              ref={messagesScrollRef}
              className="min-h-0 flex-1 space-y-3 overflow-y-auto overscroll-y-contain bg-gradient-to-b from-muted/15 to-background px-3 py-4 sm:px-5"
              role="log"
              aria-label={t("messagesTitle")}
            >
              {messages.length === 0 ? (
                <p className="py-8 text-center text-sm text-muted-foreground">{t("noMessagesYet")}</p>
              ) : (
                messages.map((m) => (
                  <ChatBubble
                    key={m.id}
                    text={m.text}
                    sender={m.sender_type === "client" ? "client" : m.sender_type === "ai" ? "ai" : "human"}
                    meta={formatMessageTime(m.created_at, dateLocale)}
                  />
                ))
              )}
            </div>
            <footer className="shrink-0 border-t border-border/80 bg-card/95 p-3 shadow-[0_-4px_24px_-8px_rgba(15,23,42,0.08)] dark:shadow-[0_-4px_24px_-8px_rgba(0,0,0,0.35)]">
              <div className="mx-auto flex max-w-3xl flex-col gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <Label htmlFor="inbox-mention" className="sr-only">
                    {t("mentionAria")}
                  </Label>
                  <Select
                    id="inbox-mention"
                    onChange={(e) => {
                      if (e.target.value) insertMention(e.target.value);
                      e.currentTarget.value = "";
                    }}
                    className="h-9 max-w-full flex-1 text-xs sm:max-w-[14rem] sm:flex-none"
                    aria-label={t("mentionAria")}
                    defaultValue=""
                  >
                    <option value="" disabled>
                      {t("mentionOption")}
                    </option>
                    {users.map((u) => (
                      <option key={u.id} value={u.email}>
                        {u.email}
                      </option>
                    ))}
                  </Select>
                  {aiContext?.suggested_response ? (
                    <Button type="button" variant="secondary" size="sm" className="h-9 shrink-0 text-xs" onClick={useSuggestedReply}>
                      {t("useSuggested")}
                    </Button>
                  ) : null}
                </div>
                <div className="flex items-end gap-2">
                  <div className="min-w-0 flex-1 space-y-1">
                    <Label htmlFor="inbox-reply" className="sr-only">
                      {t("replyAria")}
                    </Label>
                    <textarea
                      ref={replyTextareaRef}
                      id="inbox-reply"
                      rows={1}
                      value={replyText}
                      onChange={(e) => setReplyText(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" && !e.shiftKey) {
                          e.preventDefault();
                          void handleReply();
                        }
                      }}
                      placeholder={t("replyPlaceholder")}
                      aria-label={t("replyAria")}
                      className={cn(
                        "box-border w-full min-h-[2.75rem] resize-none rounded-md border border-input bg-background px-3 py-2.5 text-[15px] leading-snug text-foreground shadow-sm transition-colors sm:text-sm",
                        "placeholder:text-muted-foreground",
                        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background",
                        "disabled:cursor-not-allowed disabled:opacity-50"
                      )}
                      style={{ maxHeight: REPLY_TEXTAREA_MAX_HEIGHT_PX }}
                    />
                    <p className="text-[11px] text-muted-foreground">{t("replyHint")}</p>
                  </div>
                  <Button
                    className="h-11 shrink-0 px-5 font-semibold shadow-sm"
                    onClick={() => void handleReply()}
                    disabled={replyMutation.isPending || !replyText.trim()}
                  >
                    {replyMutation.isPending ? t("sending") : tc("send")}
                  </Button>
                </div>
              </div>
            </footer>
          </>
        )}
      </section>

      <aside className="hidden min-h-0 w-[min(100%,22rem)] shrink-0 flex-col overflow-hidden bg-muted/10 lg:flex lg:w-80">
        {!selectedConversation ? (
          <div className="flex min-h-0 flex-1 flex-col items-center justify-center gap-2 p-6 text-center">
            <p className="text-xs text-muted-foreground">{t("contextEmpty")}</p>
          </div>
        ) : !clientCard ? (
          <div className="min-h-0 flex-1 space-y-2 overflow-y-auto overscroll-y-contain p-4">
            <div className="h-4 w-28 animate-pulse rounded bg-muted" />
            <div className="h-20 animate-pulse rounded-xl bg-muted/80" />
            <div className="h-32 animate-pulse rounded-xl bg-muted/60" />
          </div>
        ) : (
          <div className="flex min-h-0 flex-1 flex-col gap-5 overflow-y-auto overscroll-y-contain p-4 [scrollbar-gutter:stable]">
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">{t("sectionContact")}</p>
              <h3 className="mt-1 text-lg font-semibold tracking-tight text-foreground">{t("clientCardTitle")}</h3>
              <dl className="mt-3 space-y-2.5 text-sm">
                <div>
                  <dt className="text-[11px] font-medium uppercase tracking-wide text-muted-foreground">{t("fieldName")}</dt>
                  <dd className="mt-0.5 font-medium text-foreground">{clientCard.full_name || "—"}</dd>
                </div>
                <div>
                  <dt className="text-[11px] font-medium uppercase tracking-wide text-muted-foreground">{t("fieldPhone")}</dt>
                  <dd className="mt-0.5 tabular-nums text-foreground">{clientCard.phone || "—"}</dd>
                </div>
                <div>
                  <dt className="text-[11px] font-medium uppercase tracking-wide text-muted-foreground">{t("fieldEmail")}</dt>
                  <dd className="mt-0.5 break-all text-foreground">{clientCard.email || "—"}</dd>
                </div>
                <div>
                  <dt className="text-[11px] font-medium uppercase tracking-wide text-muted-foreground">{t("fieldClientStatus")}</dt>
                  <dd className="mt-0.5">
                    <span className="inline-flex rounded-full bg-muted px-2 py-0.5 text-xs font-medium text-foreground">
                      {clientStatusLabel(clientCard.status)}
                    </span>
                  </dd>
                </div>
              </dl>
            </div>

            {clientCard.ai_summary ? (
              <div className="rounded-xl border border-border/80 bg-card p-3 shadow-sm">
                <p className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">{t("aiSummary")}</p>
                <p className="mt-2 text-sm leading-relaxed text-foreground">{clientCard.ai_summary}</p>
              </div>
            ) : null}

            <div className="rounded-xl border border-border/80 bg-card/80 p-3 shadow-sm">
              <p className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">{t("sectionAiContext")}</p>
              {aiContext?.intent ? (
                <div className="mt-2 space-y-2 text-sm">
                  <p>
                    <span className="text-muted-foreground">{t("intent")}</span>{" "}
                    <span className="font-medium">{aiContext.intent}</span>{" "}
                    <span className="tabular-nums text-muted-foreground">({((aiContext.confidence ?? 0) * 100).toFixed(0)}%)</span>
                  </p>
                  {aiContext.escalation_required ? (
                    <p className="rounded-md border border-destructive/30 bg-destructive/5 px-2 py-1.5 text-xs text-destructive">
                      {t("escalation")} {aiContext.escalation_reason || tc("yes")}
                    </p>
                  ) : null}
                </div>
              ) : (
                <p className="mt-2 text-sm italic text-muted-foreground">{t("noData")}</p>
              )}
            </div>

            <div className="space-y-3 border-t border-border/80 pt-4">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">{t("sectionBooking")}</p>
              <p className="text-sm font-semibold text-foreground">{t("bookingTitle")}</p>
              {bookingError ? (
                <p className="rounded-md border border-destructive/40 bg-destructive/10 px-2 py-1.5 text-xs text-destructive" role="alert">
                  {bookingError}
                </p>
              ) : null}

              <div className="space-y-4 rounded-xl border border-border/80 bg-card p-3 shadow-sm">
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground mb-2">{t("bookingStep1Title")}</p>
                  <div className="space-y-2">
                    <div className="space-y-1">
                      <Label htmlFor="book-doctor" className="text-xs">{t("doctor")}</Label>
                      <Select
                        id="book-doctor"
                        value={bookDoctorId}
                        onChange={(e) => { setBookDoctorId(e.target.value); setSelectedSlotStart(""); }}
                        className="h-9 text-xs"
                      >
                        <option value="">{t("doctor")}</option>
                        {doctors.map((d) => (
                          <option key={d.id} value={d.id}>{d.full_name}</option>
                        ))}
                      </Select>
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="book-branch" className="text-xs">{t("branch")}</Label>
                      <Select
                        id="book-branch"
                        value={bookBranchId}
                        onChange={(e) => { setBookBranchId(e.target.value); setSelectedSlotStart(""); }}
                        className="h-9 text-xs"
                      >
                        <option value="">{t("branch")}</option>
                        {branches.map((b) => (
                          <option key={b.id} value={b.id}>{b.name}</option>
                        ))}
                      </Select>
                    </div>
                  </div>
                </div>

                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground mb-2">{t("bookingStep2Title")}</p>
                  <div className="space-y-2">
                    <div className="space-y-1">
                      <Label htmlFor="book-service" className="text-xs">{t("service")}</Label>
                      <Select
                        id="book-service"
                        value={bookServiceId}
                        onChange={(e) => { setBookServiceId(e.target.value); setSelectedSlotStart(""); }}
                        className="h-9 text-xs"
                        disabled={availableServiceIds != null && availableServiceIds.size === 0}
                      >
                        <option value="">{t("service")}</option>
                        {(availableServiceIds != null
                          ? services.filter((s) => availableServiceIds.has(s.id))
                          : services
                        ).map((s) => (
                          <option key={s.id} value={s.id}>{s.name}</option>
                        ))}
                      </Select>
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="book-date" className="text-xs">{t("bookDate")}</Label>
                      <Input
                        id="book-date"
                        type="date"
                        value={bookDate}
                        onChange={(e) => { setBookDate(e.target.value); setSelectedSlotStart(""); }}
                        className="h-9 text-xs"
                      />
                    </div>
                  </div>
                </div>

                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground mb-2">{t("bookingStep3Title")}</p>
                  <div className="border border-border rounded-md p-2 max-h-28 overflow-y-auto flex flex-wrap gap-1 bg-muted/20">
                    {(!bookDoctorId || !bookBranchId || !bookServiceId || !bookDate) ? (
                      <p className="text-[11px] text-muted-foreground">{t("bookingPickHint")}</p>
                    ) : slots.length === 0 ? (
                      <p className="text-[11px] text-muted-foreground">{t("noSlots")}</p>
                    ) : (
                      slots.map((slot) => (
                        <button
                          key={slot.start_at}
                          type="button"
                          onClick={() => setSelectedSlotStart(slot.start_at)}
                          className={`min-h-9 rounded-lg border px-3 py-1.5 text-xs font-medium tabular-nums transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${
                            selectedSlotStart === slot.start_at
                              ? "border-primary bg-primary text-primary-foreground shadow-sm"
                              : "border-border bg-card hover:bg-muted/60 active:bg-muted"
                          }`}
                        >
                          {new Date(slot.start_at).toLocaleString(dateLocale, { hour: "2-digit", minute: "2-digit" })}
                        </button>
                      ))
                    )}
                  </div>
                </div>
              </div>

              <div className="space-y-2">
                <Button
                  size="sm"
                  className="w-full"
                  onClick={() => void handleBook()}
                  disabled={createAppointment.isPending || !selectedSlotStart}
                >
                  {t("bookAppointment")}
                </Button>

                <Button
                  variant="outline"
                  size="sm"
                  className="w-full"
                  type="button"
                  onClick={() => void handleReschedule()}
                  disabled={rescheduleAppointment.isPending || !createdAppointmentId || !selectedSlotStart}
                >
                  {t("reschedule")}
                </Button>

                <Button
                  variant="outline"
                  size="sm"
                  className="w-full"
                  type="button"
                  onClick={() => router.push(`/appointments?new=1&client=${clientCard.id}`)}
                >
                  {t("openCalendar")}
                </Button>
              </div>
            </div>
          </div>
        )}
      </aside>
      </div>
    </div>
  );
}
