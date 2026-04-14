"use client";

import { useMemo, useState } from "react";
import type { LucideIcon } from "lucide-react";
import { useTranslations } from "next-intl";
import {
  Ban,
  CalendarCheck2,
  CalendarDays,
  MessageCircle,
  Percent,
  Sparkles,
  Stethoscope,
  UserMinus,
  Users,
} from "lucide-react";

import { useDashboard } from "@/hooks/useDashboard";
import { useBranches } from "@/hooks/useTenantData";
import type { DashboardResponse } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { PageHeader } from "@/components/layout/PageHeader";
import { useRouter } from "@/i18n/navigation";
import { cn } from "@/lib/utils";

function localDateString(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

function presetRange(days: number): { from: string; to: string } {
  const to = new Date();
  const from = new Date();
  from.setDate(from.getDate() - (days - 1));
  return { from: localDateString(from), to: localDateString(to) };
}

type StatTone = "default" | "risk" | "warning" | "positive";

const toneBorder: Record<StatTone, string> = {
  default: "border-l-primary/70",
  risk: "border-l-danger",
  warning: "border-l-warning",
  positive: "border-l-success",
};

function StatCard({
  title,
  value,
  hint,
  tone,
  icon: Icon,
}: {
  title: string;
  value: React.ReactNode;
  hint?: string;
  tone?: StatTone;
  icon: LucideIcon;
}) {
  const toneKey = tone ?? "default";
  return (
    <Card
      className={cn(
        "overflow-hidden border border-border bg-card shadow-sm border-l-4",
        toneBorder[toneKey]
      )}
    >
      <CardHeader className="flex flex-row items-start justify-between space-y-0 pb-2">
        <CardTitle className="text-sm font-medium text-muted-foreground">{title}</CardTitle>
        <Icon className="h-4 w-4 shrink-0 text-muted-foreground opacity-90" aria-hidden />
      </CardHeader>
      <CardContent>
        <div className="text-2xl font-bold tabular-nums tracking-tight text-foreground">{value}</div>
        {hint ? <p className="mt-1.5 text-xs leading-snug text-muted-foreground">{hint}</p> : null}
      </CardContent>
    </Card>
  );
}

type HeroTone = "primary" | "positive" | "info";

const heroTop: Record<HeroTone, string> = {
  primary: "border-t-primary",
  positive: "border-t-success",
  info: "border-t-info",
};

const heroIcon: Record<HeroTone, string> = {
  primary: "text-primary",
  positive: "text-success",
  info: "text-info",
};

function HeroStat({
  title,
  value,
  hint,
  tone,
  icon: Icon,
}: {
  title: string;
  value: React.ReactNode;
  hint?: string;
  tone: HeroTone;
  icon: LucideIcon;
}) {
  return (
    <Card
      className={cn(
        "overflow-hidden border border-border bg-card shadow-md border-t-4",
        heroTop[tone]
      )}
    >
      <CardHeader className="flex flex-row items-start justify-between space-y-0 pb-2">
        <CardTitle className="text-base font-semibold text-foreground">{title}</CardTitle>
        <Icon className={cn("h-5 w-5 shrink-0", heroIcon[tone])} aria-hidden />
      </CardHeader>
      <CardContent>
        <p className="text-3xl font-bold tabular-nums tracking-tight text-foreground">{value}</p>
        {hint ? <p className="mt-2 text-sm leading-snug text-muted-foreground">{hint}</p> : null}
      </CardContent>
    </Card>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="space-y-4">
      <h2 className="text-base font-semibold uppercase tracking-wide text-muted-foreground">{title}</h2>
      {children}
    </section>
  );
}

function DashboardSkeleton() {
  return (
    <div className="space-y-8 animate-pulse" aria-busy="true">
      <div className="grid gap-4 md:grid-cols-3">
        {[1, 2, 3].map((i) => (
          <div key={i} className="h-36 rounded-xl bg-muted" />
        ))}
      </div>
      <div className="h-8 w-48 rounded bg-muted" />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {[1, 2, 3].map((i) => (
          <div key={i} className="h-28 rounded-xl bg-muted" />
        ))}
      </div>
      <div className="h-8 w-56 rounded bg-muted" />
      <div className="grid gap-4 sm:grid-cols-2">
        {[1, 2].map((i) => (
          <div key={i} className="h-28 rounded-xl bg-muted" />
        ))}
      </div>
    </div>
  );
}

export default function DashboardPage() {
  const t = useTranslations("dashboardPage");
  const initialRange = useMemo(() => presetRange(30), []);
  const [fromDate, setFromDate] = useState(initialRange.from);
  const [toDate, setToDate] = useState(initialRange.to);
  const [branchId, setBranchId] = useState("");
  const from = fromDate ? `${fromDate}T00:00:00` : undefined;
  const to = toDate ? `${toDate}T23:59:59` : undefined;
  const { data, isLoading: loading, isError, error, refetch } = useDashboard({
    from_date: from,
    to_date: to,
    branch_id: branchId || undefined,
  });
  const { data: branches = [] } = useBranches();

  const applyPreset = (days: number) => {
    const r = presetRange(days);
    setFromDate(r.from);
    setToDate(r.to);
  };

  const visitOutcomeDisplay = (d: DashboardResponse) => {
    if (d.visit_outcome_rate == null) return "—";
    return `${(d.visit_outcome_rate * 100).toFixed(1)}%`;
  };

  const periodLabel =
    fromDate && toDate ? t("subtitlePeriod", { from: fromDate, to: toDate }) : "";

  return (
    <div className="space-y-8">
      <PageHeader title={t("title")} description={periodLabel || t("subtitleDefault")} />

      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">{t("filtersTitle")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-sm text-muted-foreground">{t("presetsLabel")}</span>
            <Button type="button" variant="outline" size="sm" onClick={() => applyPreset(7)}>
              {t("preset7")}
            </Button>
            <Button type="button" variant="outline" size="sm" onClick={() => applyPreset(30)}>
              {t("preset30")}
            </Button>
            <Button type="button" variant="outline" size="sm" onClick={() => applyPreset(90)}>
              {t("preset90")}
            </Button>
          </div>
          <div className="flex flex-wrap items-end gap-4">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="dash-from">{t("from")}</Label>
              <Input
                id="dash-from"
                type="date"
                value={fromDate}
                onChange={(e) => setFromDate(e.target.value)}
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="dash-to">{t("to")}</Label>
              <Input id="dash-to" type="date" value={toDate} onChange={(e) => setToDate(e.target.value)} />
            </div>
            <div className="flex min-w-[12rem] flex-col gap-1.5">
              <Label htmlFor="dash-branch">{t("branch")}</Label>
              <Select
                id="dash-branch"
                value={branchId}
                onChange={(e) => setBranchId(e.target.value)}
              >
                <option value="">{t("branchAll")}</option>
                {branches.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name}
                  </option>
                ))}
              </Select>
            </div>
          </div>
        </CardContent>
      </Card>

      {isError ? (
        <div className="rounded-lg border border-destructive/50 bg-destructive/10 p-4 text-sm">
          <p className="font-medium text-foreground">{error instanceof Error ? error.message : t("errorLoad")}</p>
          <button type="button" onClick={() => refetch()} className="mt-2 text-primary underline">
            {t("retry")}
          </button>
        </div>
      ) : loading ? (
        <DashboardSkeleton />
      ) : data ? (
        <div className="space-y-12">
          <div className="grid gap-4 md:grid-cols-3">
            <HeroStat
              title={t("totalAppointments")}
              value={data.total_appointments}
              hint={t("totalAppointmentsHint")}
              tone="primary"
              icon={CalendarDays}
            />
            <HeroStat
              title={t("appointmentsCompleted")}
              value={data.appointments_completed}
              hint={t("appointmentsCompletedHint")}
              tone="positive"
              icon={CalendarCheck2}
            />
            <HeroStat
              title={t("visitOutcomeRate")}
              value={visitOutcomeDisplay(data)}
              hint={t("visitOutcomeSummary", {
                completed: data.appointments_completed,
                noShow: data.appointments_no_show ?? 0,
              })}
              tone="info"
              icon={Percent}
            />
          </div>

          <Section title={t("sectionVisits")}>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              <StatCard
                title={t("noShow")}
                value={data ? `${(data.no_show_rate * 100).toFixed(1)}%` : "—"}
                hint={t("noShowHint")}
                tone="risk"
                icon={UserMinus}
              />
              <StatCard
                title={t("appointmentsNoShowCount")}
                value={data.appointments_no_show ?? 0}
                hint={t("appointmentsNoShowHint")}
                tone="warning"
                icon={Ban}
              />
            </div>
          </Section>

          <Section title={t("sectionFunnel")}>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              <StatCard
                title={t("totalLeads")}
                value={data.total_leads}
                hint={t("totalLeadsHint")}
                icon={Users}
              />
              <StatCard
                title={t("totalAppointments")}
                value={data.total_appointments}
                hint={t("totalAppointmentsHint")}
                icon={Stethoscope}
              />
              <StatCard
                title={t("conversion")}
                value={`${(data.lead_to_appointment_conversion * 100).toFixed(1)}%`}
                hint={t("conversionHint")}
                tone="positive"
                icon={Percent}
              />
            </div>
          </Section>

          <Section title={t("sectionLeads")}>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              <StatCard
                title={t("lostLeads")}
                value={`${(data.lost_lead_rate * 100).toFixed(1)}%`}
                hint={t("lostLeadsHint")}
                icon={Users}
              />
            </div>
          </Section>

          {(data.slot_offer_to_confirm_rate != null || data.ai_containment_rate != null) && (
            <Section title={t("sectionDialogs")}>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {data.slot_offer_to_confirm_rate != null && (
                  <StatCard
                    title={t("slotConfirm")}
                    value={`${(data.slot_offer_to_confirm_rate * 100).toFixed(1)}%`}
                    hint={t("slotConfirmHint")}
                    icon={MessageCircle}
                  />
                )}
                {data.ai_containment_rate != null && (
                  <StatCard
                    title={t("aiContainment")}
                    value={`${(data.ai_containment_rate * 100).toFixed(1)}%`}
                    hint={t("aiContainmentHint")}
                    icon={Sparkles}
                  />
                )}
              </div>
            </Section>
          )}

          <details className="rounded-xl border border-border bg-card shadow-sm">
            <summary className="cursor-pointer list-none px-4 py-3 text-sm font-medium text-foreground [&::-webkit-details-marker]:hidden">
              <span className="text-muted-foreground">{t("advancedToggle")}</span>
            </summary>
            <div className="border-t border-border px-4 pb-4 pt-4">
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                <StatCard
                  title={t("bookingConfirmationRate")}
                  value={`${(data.appointment_confirmation_rate * 100).toFixed(1)}%`}
                  hint={t("bookingConfirmationHint")}
                  icon={Percent}
                />
              </div>
            </div>
          </details>
        </div>
      ) : (
        <EmptyDashboard />
      )}
    </div>
  );
}

function EmptyDashboard() {
  const t = useTranslations("dashboardPage");
  const router = useRouter();
  return (
    <div className="rounded-xl border border-dashed border-border bg-muted/20 px-6 py-10 text-center">
      <p className="text-sm text-muted-foreground mb-4">{t("emptyMetrics")}</p>
      <Button type="button" variant="outline" size="sm" onClick={() => router.push("/settings")}>
        {t("emptyCtaSettings")}
      </Button>
    </div>
  );
}
