"use client";

import { useState } from "react";
import { useLocale, useTranslations } from "next-intl";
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
import { intlLocaleForAppLocale } from "@/lib/intl-locale";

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
  const t = useTranslations("admin");
  const tc = useTranslations("common");
  const locale = useLocale();
  const dateIntl = intlLocaleForAppLocale(locale);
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
      toast.success(t("toastBanOk"));
      queryClient.invalidateQueries({ queryKey: ["admin-users"] });
    },
    onError: (e) => toast.error(e instanceof Error ? e.message : t("toastBanErr")),
  });

  const unbanMutation = useMutation({
    mutationFn: (userId: string) => adminUsersApi.unban(token || "", userId),
    onSuccess: () => {
      toast.success(t("toastUnbanOk"));
      queryClient.invalidateQueries({ queryKey: ["admin-users"] });
    },
    onError: (e) => toast.error(e instanceof Error ? e.message : t("toastUnbanErr")),
  });

  const deactivateMutation = useMutation({
    mutationFn: (userId: string) => adminUsersApi.deactivate(token || "", userId),
    onSuccess: () => {
      toast.success(t("toastDeactivateOk"));
      queryClient.invalidateQueries({ queryKey: ["admin-users"] });
    },
    onError: (e) => toast.error(e instanceof Error ? e.message : t("toastDeactivateErr")),
  });

  if (!token) {
    return (
      <div className="rounded-2xl border border-owner-border bg-owner-surface-2 p-8 text-center">
        <p className="text-owner-muted">{t("needLogin")}</p>
      </div>
    );
  }

  return (
    <div className="space-y-8">
      <div className="space-y-2">
        <h1 className="text-2xl md:text-3xl font-semibold tracking-tight text-owner-text">{t("pageTitle")}</h1>
        <p className="text-sm text-owner-muted max-w-2xl leading-relaxed">
          {t("pageSubtitle")}{" "}
          <code className="rounded-md bg-owner-border/40 px-1.5 py-0.5 text-xs">superadmin</code>.
        </p>
      </div>

      <div className="flex flex-wrap gap-2">
        <TabBtn active={tab === "users"} onClick={() => setTab("users")} icon={Shield} label={t("tabUsers")} />
        <TabBtn
          active={tab === "analytics"}
          onClick={() => {
            setTab("analytics");
            refetchAnalytics();
          }}
          icon={BarChart3}
          label={t("tabAnalytics")}
        />
        <TabBtn active={tab === "audit"} onClick={() => setTab("audit")} icon={ScrollText} label={t("tabAudit")} />
      </div>

      {tab === "users" && (
        <OwnerCard title={t("cardUsersTitle")}>
          <div className="space-y-5">
            <div className="flex flex-wrap gap-4 items-end">
              <div>
                <label className="text-xs font-medium text-owner-muted block mb-1.5">{t("tenantId")}</label>
                <input
                  value={usersTenantId}
                  onChange={(e) => {
                    setUsersTenantId(e.target.value);
                    setUsersPage(1);
                  }}
                  className={cn(fieldClass(), "w-44")}
                  placeholder={tc("optional")}
                />
              </div>
              <div>
                <label className="text-xs font-medium text-owner-muted block mb-1.5">{t("email")}</label>
                <input
                  value={usersEmail}
                  onChange={(e) => {
                    setUsersEmail(e.target.value);
                    setUsersPage(1);
                  }}
                  className={cn(fieldClass(), "w-48")}
                  placeholder={tc("fragment")}
                />
              </div>
              <div>
                <label className="text-xs font-medium text-owner-muted block mb-1.5">{t("role")}</label>
                <select
                  value={usersRole}
                  onChange={(e) => {
                    setUsersRole(e.target.value);
                    setUsersPage(1);
                  }}
                  className={cn(fieldClass(), "w-44")}
                >
                  <option value="">{tc("all")}</option>
                  <option value="owner">owner</option>
                  <option value="admin">admin</option>
                  <option value="senior_admin">senior_admin</option>
                  <option value="doctor">doctor</option>
                  <option value="superadmin">superadmin</option>
                </select>
              </div>
            </div>

            {usersLoading ? (
              <p className="text-sm text-owner-muted">{t("usersLoading")}</p>
            ) : users.length === 0 ? (
              <p className="text-sm text-owner-muted">{t("usersNotFound")}</p>
            ) : (
              <div className="rounded-xl border border-owner-border overflow-x-auto bg-owner-surface/40">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-owner-border bg-owner-surface/80 text-left text-xs uppercase tracking-wide text-owner-muted">
                      <th className="px-4 py-3 font-medium">{t("thEmail")}</th>
                      <th className="px-4 py-3 font-medium">{t("thTenant")}</th>
                      <th className="px-4 py-3 font-medium">{t("thRole")}</th>
                      <th className="px-4 py-3 font-medium">{t("thStatus")}</th>
                      <th className="px-4 py-3 font-medium">{t("thBan")}</th>
                      <th className="px-4 py-3 font-medium">{t("thReason")}</th>
                      <th className="px-4 py-3 font-medium">{t("thActions")}</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-owner-border/70">
                    {users.map((u) => {
                      const bannedForever = u.ban_until == null && !!u.ban_reason;
                      const bannedUntil = u.ban_until ? new Date(u.ban_until) : null;
                      const banLabel = bannedForever
                        ? tc("forever")
                        : bannedUntil
                          ? tc("until", { date: bannedUntil.toLocaleString(dateIntl) })
                          : tc("dash");
                      const roleLabel = u.role;
                      let roleVariant: "neutral" | "ok" | "warn" | "bad" = "neutral";
                      if (u.role === "superadmin") roleVariant = "warn";
                      else if (u.role === "owner") roleVariant = "ok";
                      const statusVariant = !u.is_active ? "bad" : bannedForever || (bannedUntil && bannedUntil > new Date()) ? "warn" : "ok";
                      const statusLabel = !u.is_active ? t("statusInactive") : t("statusActive");
                      return (
                        <tr key={u.id} className="hover:bg-owner-surface/50 transition-colors">
                          <td className="px-4 py-3 font-medium text-owner-text">{u.email}</td>
                          <td className="px-4 py-3">
                            <span
                              className="font-mono text-xs text-owner-muted group relative cursor-default"
                              title={u.tenant_id || undefined}
                            >
                              {u.tenant_id ? `${u.tenant_id.slice(0, 8)}…` : tc("dash")}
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
                            {u.ban_reason || tc("dash")}
                          </td>
                          <td className="px-4 py-3">
                            <div className="flex flex-wrap gap-2">
                              <Button
                                size="sm"
                                variant="outline"
                                className="border-owner-border bg-owner-surface-2 hover:bg-owner-border/40 text-owner-text"
                                onClick={() => {
                                  if (!confirm(t("banConfirm", { email: u.email }))) return;
                                  const reason = (prompt(t("banReasonPrompt"), u.ban_reason || "") || "").trim();
                                  if (!reason) {
                                    toast.error(t("banReasonRequired"));
                                    return;
                                  }
                                  const untilStr = prompt(t("banUntilPrompt"), "") || "";
                                  let ban_until: string | null = null;
                                  if (untilStr.trim()) {
                                    const dt = new Date(untilStr.trim().replace(" ", "T"));
                                    if (Number.isNaN(dt.getTime())) {
                                      toast.error(t("banDateInvalid"));
                                      return;
                                    }
                                    ban_until = dt.toISOString();
                                  }
                                  banMutation.mutate({ userId: u.id, ban_until, ban_reason: reason });
                                }}
                                disabled={banMutation.isPending}
                              >
                                {t("banBtn")}
                              </Button>
                              <Button
                                size="sm"
                                variant="outline"
                                className="border-owner-border bg-owner-surface-2 hover:bg-owner-border/40 text-owner-text"
                                onClick={() => {
                                  if (!confirm(t("unbanConfirm", { email: u.email }))) return;
                                  unbanMutation.mutate(u.id);
                                }}
                                disabled={unbanMutation.isPending}
                              >
                                {t("unbanBtn")}
                              </Button>
                              <Button
                                size="sm"
                                variant="destructive"
                                className="bg-red-700 hover:bg-red-800 text-white border-0"
                                onClick={() => {
                                  if (!confirm(t("deactivateConfirm", { email: u.email }))) return;
                                  deactivateMutation.mutate(u.id);
                                }}
                                disabled={deactivateMutation.isPending}
                              >
                                {t("deactivateBtn")}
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
                {tc("back")}
              </Button>
              <span className="text-sm text-owner-muted">{tc("page", { n: usersPage })}</span>
              <Button
                variant="outline"
                size="sm"
                disabled={users.length < usersSize}
                onClick={() => setUsersPage(usersPage + 1)}
                className="border-owner-border bg-owner-surface-2"
              >
                {tc("next")}
              </Button>
            </div>
          </div>
        </OwnerCard>
      )}

      {tab === "analytics" && (
        <OwnerCard title={t("cardAnalyticsTitle")}>
          <div className="space-y-5">
            <div className="flex flex-wrap gap-4 items-end">
              <div>
                <label className="text-xs font-medium text-owner-muted block mb-1.5">{t("tenantId")}</label>
                <input
                  value={analyticsTenantId}
                  onChange={(e) => setAnalyticsTenantId(e.target.value)}
                  className={cn(fieldClass(), "w-44")}
                  placeholder={tc("optional")}
                />
              </div>
              <div>
                <label className="text-xs font-medium text-owner-muted block mb-1.5">{t("from")}</label>
                <input
                  type="date"
                  value={analyticsFromDate}
                  onChange={(e) => setAnalyticsFromDate(e.target.value)}
                  className={fieldClass()}
                />
              </div>
              <div>
                <label className="text-xs font-medium text-owner-muted block mb-1.5">{t("to")}</label>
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
                {tc("refresh")}
              </Button>
            </div>

            {analyticsLoading || !analytics ? (
              <p className="text-sm text-owner-muted">{t("usersLoading")}</p>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                {[
                  [t("metricLeads"), analytics.total_leads],
                  [t("metricAppointments"), analytics.total_appointments],
                  [t("metricConversion"), analytics.lead_to_appointment_conversion],
                  [t("metricConfirmations"), analytics.appointment_confirmation_rate],
                  [t("metricCompletedVisits"), analytics.appointments_completed],
                  [t("metricNoShowEvents"), analytics.appointments_no_show ?? tc("dash")],
                  [t("metricVisitOutcome"), analytics.visit_outcome_rate ?? tc("dash")],
                  [t("metricNoShow"), analytics.no_show_rate],
                  [t("metricLostLeads"), analytics.lost_lead_rate],
                  [t("metricSlotConfirm"), analytics.slot_offer_to_confirm_rate ?? tc("dash")],
                  [t("metricAiRetention"), analytics.ai_containment_rate ?? tc("dash")],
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
        <OwnerCard title={t("cardAuditTitle")}>
          <div className="space-y-5">
            <div className="flex flex-wrap items-end gap-4">
              <div>
                <label className="text-xs font-medium text-owner-muted block mb-1.5">{t("entityType")}</label>
                <input
                  type="text"
                  placeholder={t("entityTypePh")}
                  value={entityType}
                  onChange={(e) => {
                    setEntityType(e.target.value);
                    setAuditPage(1);
                  }}
                  className={cn(fieldClass(), "w-40")}
                />
              </div>
              <div>
                <label className="text-xs font-medium text-owner-muted block mb-1.5">{t("action")}</label>
                <input
                  type="text"
                  placeholder={t("actionPh")}
                  value={action}
                  onChange={(e) => {
                    setAction(e.target.value);
                    setAuditPage(1);
                  }}
                  className={cn(fieldClass(), "w-44")}
                />
              </div>
              <div>
                <label className="text-xs font-medium text-owner-muted block mb-1.5">{t("from")}</label>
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
                <label className="text-xs font-medium text-owner-muted block mb-1.5">{t("to")}</label>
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
              <p className="text-sm text-owner-muted">{t("usersLoading")}</p>
            ) : logs.length === 0 ? (
              <p className="text-sm text-owner-muted">{tc("noRecords")}</p>
            ) : (
              <div className="rounded-xl border border-owner-border overflow-x-auto bg-owner-surface/40">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-owner-border bg-owner-surface/80 text-left text-xs uppercase tracking-wide text-owner-muted">
                      <th className="px-4 py-3 font-medium">{t("thTime")}</th>
                      <th className="px-4 py-3 font-medium">{t("thAction")}</th>
                      <th className="px-4 py-3 font-medium">{t("thEntity")}</th>
                      <th className="px-4 py-3 font-medium">{t("thId")}</th>
                      <th className="px-4 py-3 font-medium">{t("thIp")}</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-owner-border/70">
                    {logs.map((l) => (
                      <tr key={l.id} className="hover:bg-owner-surface/50">
                        <td className="px-4 py-3 whitespace-nowrap text-owner-muted">
                          {new Date(l.created_at).toLocaleString(dateIntl)}
                        </td>
                        <td className="px-4 py-3 font-medium text-owner-text">{l.action}</td>
                        <td className="px-4 py-3 text-owner-muted">{l.entity_type || tc("dash")}</td>
                        <td className="px-4 py-3 font-mono text-xs text-owner-muted group">
                          <span title={l.entity_id || ""}>{l.entity_id ? `${l.entity_id.slice(0, 8)}…` : tc("dash")}</span>
                        </td>
                        <td className="px-4 py-3 text-owner-muted">{l.ip_address || tc("dash")}</td>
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
                {tc("back")}
              </Button>
              <span className="text-sm text-owner-muted">{tc("page", { n: auditPage })}</span>
              <Button
                variant="outline"
                size="sm"
                disabled={logs.length < 50}
                onClick={() => setAuditPage(auditPage + 1)}
                className="border-owner-border bg-owner-surface-2"
              >
                {tc("next")}
              </Button>
            </div>
          </div>
        </OwnerCard>
      )}
    </div>
  );
}
