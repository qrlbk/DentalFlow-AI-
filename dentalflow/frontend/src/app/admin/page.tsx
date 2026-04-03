"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  auditApi,
  adminAnalyticsApi,
  adminUsersApi,
  type AuditLogResponse,
  type UserResponse,
  type DashboardResponse,
} from "@/lib/api";
import { useAuthStore } from "@/stores/authStore";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { Shield, BarChart3, ScrollText } from "lucide-react";

function TabBtn({
  active,
  onClick,
  icon: Icon,
  label,
}: {
  active: boolean;
  onClick: () => void;
  icon: React.ComponentType<{ className?: string }>;
  label: string;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={cn(
        "inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-medium transition-all border",
        active
          ? "bg-owner-accent text-owner-accent-fg border-owner-accent shadow-md"
          : "bg-owner-surface-2 text-owner-text border-owner-border hover:border-owner-accent/40 hover:bg-owner-surface"
      )}
    >
      <Icon className="h-4 w-4 opacity-90" />
      {label}
    </button>
  );
}

function Badge({
  children,
  variant = "neutral",
}: {
  children: React.ReactNode;
  variant?: "neutral" | "ok" | "warn" | "bad";
}) {
  const styles = {
    neutral: "bg-owner-border/50 text-owner-muted border-owner-border/80",
    ok: "bg-emerald-500/15 text-emerald-800 border-emerald-500/30",
    warn: "bg-amber-500/15 text-amber-900 border-amber-500/35",
    bad: "bg-red-500/12 text-red-800 border-red-500/30",
  }[variant];
  return (
    <span className={cn("inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium", styles)}>
      {children}
    </span>
  );
}

function OwnerCard({ title, children, className }: { title: string; children: React.ReactNode; className?: string }) {
  return (
    <section
      className={cn(
        "rounded-2xl border border-owner-border bg-owner-surface-2/90 shadow-sm backdrop-blur-sm overflow-hidden",
        className
      )}
    >
      <div className="border-b border-owner-border/80 bg-owner-surface/60 px-5 py-4">
        <h2 className="text-base font-semibold tracking-tight text-owner-text">{title}</h2>
      </div>
      <div className="p-5">{children}</div>
    </section>
  );
}

function fieldClass() {
  return cn(
    "rounded-xl border border-owner-border bg-owner-surface-2 px-3 py-2 text-sm text-owner-text",
    "placeholder:text-owner-muted/70 focus:outline-none focus:ring-2 focus:ring-owner-ring/40 focus:border-owner-accent/50"
  );
}

export default function AdminPage() {
  const token = useAuthStore((s) => s.accessToken);
  const queryClient = useQueryClient();

  const [tab, setTab] = useState<"users" | "analytics" | "audit">("users");

  const [usersPage, setUsersPage] = useState(1);
  const usersSize = 50;
  const [usersTenantId, setUsersTenantId] = useState("");
  const [usersEmail, setUsersEmail] = useState("");
  const [usersRole, setUsersRole] = useState("");

  const [analyticsFromDate, setAnalyticsFromDate] = useState("");
  const [analyticsToDate, setAnalyticsToDate] = useState("");
  const [analyticsTenantId, setAnalyticsTenantId] = useState("");

  const [entityType, setEntityType] = useState("");
  const [action, setAction] = useState("");
  const [auditFromDate, setAuditFromDate] = useState("");
  const [auditToDate, setAuditToDate] = useState("");
  const [auditPage, setAuditPage] = useState(1);

  const {
    data: users = [],
    isLoading: usersLoading,
  } = useQuery<UserResponse[]>({
    queryKey: ["admin-users", { usersTenantId, usersEmail, usersRole, usersPage, usersSize }],
    enabled: !!token && tab === "users",
    queryFn: () =>
      adminUsersApi.list(token || "", {
        page: usersPage,
        size: usersSize,
        tenant_id: usersTenantId || undefined,
        email: usersEmail || undefined,
        role: usersRole || undefined,
      }),
  });

  const {
    data: analytics,
    isLoading: analyticsLoading,
    refetch: refetchAnalytics,
  } = useQuery<DashboardResponse>({
    queryKey: ["admin-analytics", { analyticsFromDate, analyticsToDate, analyticsTenantId }],
    enabled: !!token && tab === "analytics",
    queryFn: () =>
      adminAnalyticsApi.dashboard(token || "", {
        from_date: analyticsFromDate ? `${analyticsFromDate}T00:00:00` : undefined,
        to_date: analyticsToDate ? `${analyticsToDate}T23:59:59` : undefined,
        tenant_id: analyticsTenantId || undefined,
      }),
  });

  const {
    data: logs = [],
    isLoading: auditLoading,
  } = useQuery<AuditLogResponse[]>({
    queryKey: ["audit-logs", { entityType, action, auditFromDate, auditToDate, auditPage }],
    enabled: tab === "audit" && !!token,
    queryFn: () =>
      auditApi.list(token || "", {
        entity_type: entityType || undefined,
        action: action || undefined,
        from_date: auditFromDate ? `${auditFromDate}T00:00:00` : undefined,
        to_date: auditToDate ? `${auditToDate}T23:59:59` : undefined,
        page: auditPage,
        size: 50,
      }),
  });

  const banMutation = useMutation({
    mutationFn: (payload: { userId: string; ban_until: string | null; ban_reason: string }) =>
      adminUsersApi.ban(token || "", payload.userId, {
        ban_until: payload.ban_until,
        ban_reason: payload.ban_reason,
      }),
    onSuccess: () => {
      toast.success("Бан обновлен");
      queryClient.invalidateQueries({ queryKey: ["admin-users"] });
    },
    onError: (e) => toast.error(e instanceof Error ? e.message : "Ошибка бана"),
  });

  const unbanMutation = useMutation({
    mutationFn: (userId: string) => adminUsersApi.unban(token || "", userId),
    onSuccess: () => {
      toast.success("Бан снят");
      queryClient.invalidateQueries({ queryKey: ["admin-users"] });
    },
    onError: (e) => toast.error(e instanceof Error ? e.message : "Ошибка разбанивания"),
  });

  const deactivateMutation = useMutation({
    mutationFn: (userId: string) => adminUsersApi.deactivate(token || "", userId),
    onSuccess: () => {
      toast.success("Пользователь деактивирован");
      queryClient.invalidateQueries({ queryKey: ["admin-users"] });
    },
    onError: (e) => toast.error(e instanceof Error ? e.message : "Ошибка деактивации"),
  });

  if (!token) {
    return (
      <div className="rounded-2xl border border-owner-border bg-owner-surface-2 p-8 text-center">
        <p className="text-owner-muted">Войдите как superadmin для доступа к этой панели.</p>
      </div>
    );
  }

  return (
    <div className="space-y-8">
      <div className="space-y-2">
        <h1 className="text-2xl md:text-3xl font-semibold tracking-tight text-owner-text">Панель владельца</h1>
        <p className="text-sm text-owner-muted max-w-2xl leading-relaxed">
          Модерация пользователей, агрегированная аналитика без ПДн и журнал аудита. Только для роли{" "}
          <code className="rounded-md bg-owner-border/40 px-1.5 py-0.5 text-xs">superadmin</code>.
        </p>
      </div>

      <div className="flex flex-wrap gap-2">
        <TabBtn active={tab === "users"} onClick={() => setTab("users")} icon={Shield} label="Пользователи" />
        <TabBtn
          active={tab === "analytics"}
          onClick={() => {
            setTab("analytics");
            refetchAnalytics();
          }}
          icon={BarChart3}
          label="Аналитика"
        />
        <TabBtn active={tab === "audit"} onClick={() => setTab("audit")} icon={ScrollText} label="Аудит" />
      </div>

      {tab === "users" && (
        <OwnerCard title="Пользователи (все клиники)">
          <div className="space-y-5">
            <div className="flex flex-wrap gap-4 items-end">
              <div>
                <label className="text-xs font-medium text-owner-muted block mb-1.5">Tenant ID</label>
                <input
                  value={usersTenantId}
                  onChange={(e) => {
                    setUsersTenantId(e.target.value);
                    setUsersPage(1);
                  }}
                  className={cn(fieldClass(), "w-44")}
                  placeholder="опционально"
                />
              </div>
              <div>
                <label className="text-xs font-medium text-owner-muted block mb-1.5">Email</label>
                <input
                  value={usersEmail}
                  onChange={(e) => {
                    setUsersEmail(e.target.value);
                    setUsersPage(1);
                  }}
                  className={cn(fieldClass(), "w-48")}
                  placeholder="фрагмент"
                />
              </div>
              <div>
                <label className="text-xs font-medium text-owner-muted block mb-1.5">Роль</label>
                <select
                  value={usersRole}
                  onChange={(e) => {
                    setUsersRole(e.target.value);
                    setUsersPage(1);
                  }}
                  className={cn(fieldClass(), "w-44")}
                >
                  <option value="">Все</option>
                  <option value="owner">owner</option>
                  <option value="admin">admin</option>
                  <option value="senior_admin">senior_admin</option>
                  <option value="doctor">doctor</option>
                  <option value="superadmin">superadmin</option>
                </select>
              </div>
            </div>

            {usersLoading ? (
              <p className="text-sm text-owner-muted">Загрузка...</p>
            ) : users.length === 0 ? (
              <p className="text-sm text-owner-muted">Пользователи не найдены.</p>
            ) : (
              <div className="rounded-xl border border-owner-border overflow-x-auto bg-owner-surface/40">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-owner-border bg-owner-surface/80 text-left text-xs uppercase tracking-wide text-owner-muted">
                      <th className="px-4 py-3 font-medium">Email</th>
                      <th className="px-4 py-3 font-medium">Tenant</th>
                      <th className="px-4 py-3 font-medium">Роль</th>
                      <th className="px-4 py-3 font-medium">Статус</th>
                      <th className="px-4 py-3 font-medium">Бан</th>
                      <th className="px-4 py-3 font-medium">Причина</th>
                      <th className="px-4 py-3 font-medium">Действия</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-owner-border/70">
                    {users.map((u) => {
                      const bannedForever = u.ban_until == null && !!u.ban_reason;
                      const bannedUntil = u.ban_until ? new Date(u.ban_until) : null;
                      const banLabel = bannedForever
                        ? "навсегда"
                        : bannedUntil
                          ? `до ${bannedUntil.toLocaleString("ru-RU")}`
                          : "—";
                      const roleLabel = u.role;
                      let roleVariant: "neutral" | "ok" | "warn" | "bad" = "neutral";
                      if (u.role === "superadmin") roleVariant = "warn";
                      else if (u.role === "owner") roleVariant = "ok";
                      const statusVariant = !u.is_active ? "bad" : bannedForever || (bannedUntil && bannedUntil > new Date()) ? "warn" : "ok";
                      const statusLabel = !u.is_active ? "Неактивен" : "Активен";
                      return (
                        <tr key={u.id} className="hover:bg-owner-surface/50 transition-colors">
                          <td className="px-4 py-3 font-medium text-owner-text">{u.email}</td>
                          <td className="px-4 py-3">
                            <span
                              className="font-mono text-xs text-owner-muted group relative cursor-default"
                              title={u.tenant_id || undefined}
                            >
                              {u.tenant_id ? `${u.tenant_id.slice(0, 8)}…` : "—"}
                            </span>
                          </td>
                          <td className="px-4 py-3">
                            <Badge variant={roleVariant}>{roleLabel}</Badge>
                          </td>
                          <td className="px-4 py-3">
                            <Badge variant={statusVariant}>{statusLabel}</Badge>
                          </td>
                          <td className="px-4 py-3 text-owner-muted">{banLabel}</td>
                          <td className="px-4 py-3 text-owner-muted max-w-[160px] truncate" title={u.ban_reason || ""}>
                            {u.ban_reason || "—"}
                          </td>
                          <td className="px-4 py-3">
                            <div className="flex flex-wrap gap-2">
                              <Button
                                size="sm"
                                variant="outline"
                                className="border-owner-border bg-owner-surface-2 hover:bg-owner-border/40 text-owner-text"
                                onClick={() => {
                                  if (!confirm(`Забанить ${u.email}?`)) return;
                                  const reason = (
                                    prompt("Причина бана (обязательно):", u.ban_reason || "") || ""
                                  ).trim();
                                  if (!reason) {
                                    toast.error("Причина бана обязательна");
                                    return;
                                  }
                                  const untilStr = prompt("До (YYYY-MM-DD HH:mm). Пусто = навсегда:", "") || "";
                                  let ban_until: string | null = null;
                                  if (untilStr.trim()) {
                                    const dt = new Date(untilStr.trim().replace(" ", "T"));
                                    if (Number.isNaN(dt.getTime())) {
                                      toast.error("Неверный формат даты");
                                      return;
                                    }
                                    ban_until = dt.toISOString();
                                  }
                                  banMutation.mutate({ userId: u.id, ban_until, ban_reason: reason });
                                }}
                                disabled={banMutation.isPending}
                              >
                                Ban
                              </Button>
                              <Button
                                size="sm"
                                variant="outline"
                                className="border-owner-border bg-owner-surface-2 hover:bg-owner-border/40 text-owner-text"
                                onClick={() => {
                                  if (!confirm(`Снять бан с ${u.email}?`)) return;
                                  unbanMutation.mutate(u.id);
                                }}
                                disabled={unbanMutation.isPending}
                              >
                                Unban
                              </Button>
                              <Button
                                size="sm"
                                variant="destructive"
                                className="bg-red-700 hover:bg-red-800 text-white border-0"
                                onClick={() => {
                                  if (!confirm(`Деактивировать аккаунт ${u.email}?`)) return;
                                  deactivateMutation.mutate(u.id);
                                }}
                                disabled={deactivateMutation.isPending}
                              >
                                Деактивировать
                              </Button>
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}

            <div className="flex gap-2 items-center">
              <Button
                variant="outline"
                size="sm"
                disabled={usersPage <= 1}
                onClick={() => setUsersPage(usersPage - 1)}
                className="border-owner-border bg-owner-surface-2"
              >
                Назад
              </Button>
              <span className="text-sm text-owner-muted">Стр. {usersPage}</span>
              <Button
                variant="outline"
                size="sm"
                disabled={users.length < usersSize}
                onClick={() => setUsersPage(usersPage + 1)}
                className="border-owner-border bg-owner-surface-2"
              >
                Далее
              </Button>
            </div>
          </div>
        </OwnerCard>
      )}

      {tab === "analytics" && (
        <OwnerCard title="Аналитика (агрегировано)">
          <div className="space-y-5">
            <div className="flex flex-wrap gap-4 items-end">
              <div>
                <label className="text-xs font-medium text-owner-muted block mb-1.5">Tenant ID</label>
                <input
                  value={analyticsTenantId}
                  onChange={(e) => setAnalyticsTenantId(e.target.value)}
                  className={cn(fieldClass(), "w-44")}
                  placeholder="опционально"
                />
              </div>
              <div>
                <label className="text-xs font-medium text-owner-muted block mb-1.5">С</label>
                <input
                  type="date"
                  value={analyticsFromDate}
                  onChange={(e) => setAnalyticsFromDate(e.target.value)}
                  className={fieldClass()}
                />
              </div>
              <div>
                <label className="text-xs font-medium text-owner-muted block mb-1.5">По</label>
                <input
                  type="date"
                  value={analyticsToDate}
                  onChange={(e) => setAnalyticsToDate(e.target.value)}
                  className={fieldClass()}
                />
              </div>
              <Button
                onClick={() => refetchAnalytics()}
                disabled={analyticsLoading}
                variant="outline"
                size="sm"
                className="border-owner-border bg-owner-accent text-owner-accent-fg hover:bg-owner-accent-hover hover:text-owner-accent-fg border-transparent"
              >
                Обновить
              </Button>
            </div>

            {analyticsLoading || !analytics ? (
              <p className="text-sm text-owner-muted">Загрузка...</p>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                {[
                  ["Лиды", analytics.total_leads],
                  ["Записи", analytics.total_appointments],
                  ["Конверсия", analytics.lead_to_appointment_conversion],
                  ["Подтверждения", analytics.appointment_confirmation_rate],
                  ["Неявка", analytics.no_show_rate],
                  ["Потерянные лиды", analytics.lost_lead_rate],
                  ["Слот → подтверждение", analytics.slot_offer_to_confirm_rate ?? "—"],
                  ["Удержание ИИ", analytics.ai_containment_rate ?? "—"],
                ].map(([label, val]) => (
                  <div
                    key={String(label)}
                    className="rounded-xl border border-owner-border bg-owner-surface p-4 shadow-sm"
                  >
                    <div className="text-xs font-medium text-owner-muted uppercase tracking-wide">{label}</div>
                    <div className="mt-2 text-2xl font-semibold tabular-nums text-owner-text">{val}</div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </OwnerCard>
      )}

      {tab === "audit" && (
        <OwnerCard title="Журнал аудита">
          <div className="space-y-5">
            <div className="flex flex-wrap items-end gap-4">
              <div>
                <label className="text-xs font-medium text-owner-muted block mb-1.5">Тип сущности</label>
                <input
                  type="text"
                  placeholder="user, client…"
                  value={entityType}
                  onChange={(e) => {
                    setEntityType(e.target.value);
                    setAuditPage(1);
                  }}
                  className={cn(fieldClass(), "w-40")}
                />
              </div>
              <div>
                <label className="text-xs font-medium text-owner-muted block mb-1.5">Действие</label>
                <input
                  type="text"
                  placeholder="user.create…"
                  value={action}
                  onChange={(e) => {
                    setAction(e.target.value);
                    setAuditPage(1);
                  }}
                  className={cn(fieldClass(), "w-44")}
                />
              </div>
              <div>
                <label className="text-xs font-medium text-owner-muted block mb-1.5">С</label>
                <input
                  type="date"
                  value={auditFromDate}
                  onChange={(e) => {
                    setAuditFromDate(e.target.value);
                    setAuditPage(1);
                  }}
                  className={fieldClass()}
                />
              </div>
              <div>
                <label className="text-xs font-medium text-owner-muted block mb-1.5">По</label>
                <input
                  type="date"
                  value={auditToDate}
                  onChange={(e) => {
                    setAuditToDate(e.target.value);
                    setAuditPage(1);
                  }}
                  className={fieldClass()}
                />
              </div>
            </div>

            {auditLoading ? (
              <p className="text-sm text-owner-muted">Загрузка...</p>
            ) : logs.length === 0 ? (
              <p className="text-sm text-owner-muted">Нет записей</p>
            ) : (
              <div className="rounded-xl border border-owner-border overflow-x-auto bg-owner-surface/40">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-owner-border bg-owner-surface/80 text-left text-xs uppercase tracking-wide text-owner-muted">
                      <th className="px-4 py-3 font-medium">Время</th>
                      <th className="px-4 py-3 font-medium">Действие</th>
                      <th className="px-4 py-3 font-medium">Сущность</th>
                      <th className="px-4 py-3 font-medium">ID</th>
                      <th className="px-4 py-3 font-medium">IP</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-owner-border/70">
                    {logs.map((l) => (
                      <tr key={l.id} className="hover:bg-owner-surface/50">
                        <td className="px-4 py-3 whitespace-nowrap text-owner-muted">
                          {new Date(l.created_at).toLocaleString("ru-RU")}
                        </td>
                        <td className="px-4 py-3 font-medium text-owner-text">{l.action}</td>
                        <td className="px-4 py-3 text-owner-muted">{l.entity_type || "—"}</td>
                        <td className="px-4 py-3 font-mono text-xs text-owner-muted group">
                          <span title={l.entity_id || ""}>{l.entity_id ? `${l.entity_id.slice(0, 8)}…` : "—"}</span>
                        </td>
                        <td className="px-4 py-3 text-owner-muted">{l.ip_address || "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            <div className="flex gap-2 items-center">
              <Button
                variant="outline"
                size="sm"
                disabled={auditPage <= 1}
                onClick={() => setAuditPage(auditPage - 1)}
                className="border-owner-border bg-owner-surface-2"
              >
                Назад
              </Button>
              <span className="text-sm text-owner-muted">Стр. {auditPage}</span>
              <Button
                variant="outline"
                size="sm"
                disabled={logs.length < 50}
                onClick={() => setAuditPage(auditPage + 1)}
                className="border-owner-border bg-owner-surface-2"
              >
                Далее
              </Button>
            </div>
          </div>
        </OwnerCard>
      )}
    </div>
  );
}
