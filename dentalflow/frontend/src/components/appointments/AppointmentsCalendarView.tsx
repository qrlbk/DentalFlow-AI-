"use client";

import { useMemo } from "react";
import { useTranslations } from "next-intl";
import type { AppointmentResponse } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import {
  addDays,
  addMonths,
  addWeeks,
  calendarRangeISO,
  fromDateInputValue,
  isSameLocalDay,
  isSameMonth,
  monthGridCells,
  startOfLocalDay,
  startOfWeekMonday,
  toDateInputValue,
  type CalendarGranularity,
} from "@/lib/appointment-calendar";

export type { CalendarGranularity };

type Props = {
  appointments: AppointmentResponse[];
  loading: boolean;
  mode: CalendarGranularity;
  anchorDate: Date;
  onAnchorChange: (d: Date) => void;
  onModeChange: (m: CalendarGranularity) => void;
  dateLocale: string;
  apptStatusLabel: (status: string) => string;
  appointmentStatusBadgeClass: (status: string) => string;
  clientDisplayName: (clientId: string) => string;
  doctors: { id: string; full_name: string }[];
  branches: { id: string; name: string }[];
  services: { id: string; name: string }[];
  canMarkVisitOutcome: (status: string) => boolean;
  onCancel: (id: string) => void;
  onComplete: (id: string) => void;
  onNoShow: (id: string) => void;
  completePending: boolean;
  noShowPending: boolean;
  cancelPending: boolean;
  /** Click a day in month/week to open day view for that date */
  onSelectDay?: (day: Date) => void;
};

const DAY_START_HOUR = 6;
const DAY_END_HOUR = 22;

export function AppointmentsCalendarView({
  appointments,
  loading,
  mode,
  anchorDate,
  onAnchorChange,
  onModeChange,
  dateLocale,
  apptStatusLabel,
  appointmentStatusBadgeClass,
  clientDisplayName,
  doctors,
  branches,
  services,
  canMarkVisitOutcome,
  onCancel,
  onComplete,
  onNoShow,
  completePending,
  noShowPending,
  cancelPending,
  onSelectDay,
}: Props) {
  const t = useTranslations("appointments");

  const sorted = useMemo(
    () => [...appointments].sort((a, b) => new Date(a.start_at).getTime() - new Date(b.start_at).getTime()),
    [appointments]
  );

  const byDay = useMemo(() => {
    const m = new Map<string, AppointmentResponse[]>();
    for (const a of sorted) {
      const d = new Date(a.start_at);
      const key = `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`;
      const arr = m.get(key) ?? [];
      arr.push(a);
      m.set(key, arr);
    }
    return m;
  }, [sorted]);

  const rangeLabel = useMemo(() => {
    const { from, to } = calendarRangeISO(anchorDate, mode);
    const a = new Date(from);
    const b = new Date(to);
    if (mode === "week") {
      return `${a.toLocaleDateString(dateLocale, { day: "numeric", month: "short" })} — ${b.toLocaleDateString(dateLocale, { day: "numeric", month: "short", year: "numeric" })}`;
    }
    if (mode === "month") {
      return a.toLocaleDateString(dateLocale, { month: "long", year: "numeric" });
    }
    return a.toLocaleDateString(dateLocale, { weekday: "long", day: "numeric", month: "long", year: "numeric" });
  }, [anchorDate, mode, dateLocale]);

  function navigatePrev() {
    if (mode === "month") onAnchorChange(addMonths(anchorDate, -1));
    else if (mode === "week") onAnchorChange(addWeeks(anchorDate, -1));
    else onAnchorChange(addDays(anchorDate, -1));
  }

  function navigateNext() {
    if (mode === "month") onAnchorChange(addMonths(anchorDate, 1));
    else if (mode === "week") onAnchorChange(addWeeks(anchorDate, 1));
    else onAnchorChange(addDays(anchorDate, 1));
  }

  function goToday() {
    onAnchorChange(new Date());
  }

  const weekdayLabels = useMemo(() => {
    const base = startOfWeekMonday(new Date(2024, 0, 3)); // Wed Jan 3 2024; week has Mon Jan 1
    const labels: string[] = [];
    for (let i = 0; i < 7; i++) {
      const d = new Date(base);
      d.setDate(base.getDate() + i);
      labels.push(d.toLocaleDateString(dateLocale, { weekday: "short" }));
    }
    return labels;
  }, [dateLocale]);

  function appointmentsForDay(day: Date): AppointmentResponse[] {
    const key = `${day.getFullYear()}-${day.getMonth()}-${day.getDate()}`;
    return byDay.get(key) ?? [];
  }

  function doctorName(id: string) {
    return doctors.find((d) => d.id === id)?.full_name ?? id.slice(0, 8);
  }

  function branchName(id: string) {
    return branches.find((b) => b.id === id)?.name ?? id.slice(0, 8);
  }

  function serviceName(id: string) {
    return services.find((s) => s.id === id)?.name ?? "";
  }

  function AppointmentCard({ a }: { a: AppointmentResponse }) {
    const start = new Date(a.start_at);
    const timeStr = start.toLocaleTimeString(dateLocale, { hour: "2-digit", minute: "2-digit" });
    const terminal = a.status === "cancelled" || a.status === "completed" || a.status === "no_show";
    return (
      <div
        className={cn(
          "rounded-md border px-2 py-1.5 text-xs shadow-sm bg-card",
          "border-border/80 hover:border-primary/40 transition-colors"
        )}
      >
        <div className="font-medium text-foreground truncate" title={clientDisplayName(a.client_id)}>
          {timeStr} · {clientDisplayName(a.client_id)}
        </div>
        <div className="text-muted-foreground truncate text-[11px]">
          {doctorName(a.doctor_id)} · {branchName(a.branch_id)}
          {serviceName(a.service_id) ? ` · ${serviceName(a.service_id)}` : ""}
        </div>
        <span
          className={cn(
            "mt-1 inline-flex max-w-full items-center rounded-full border px-1.5 py-0.5 text-[10px] font-medium",
            appointmentStatusBadgeClass(a.status)
          )}
        >
          {apptStatusLabel(a.status)}
        </span>
        <div className="mt-1.5 flex flex-wrap gap-1">
          {canMarkVisitOutcome(a.status) && (
            <>
              <Button
                type="button"
                size="sm"
                className="h-7 text-[10px] px-2"
                onClick={() => onComplete(a.id)}
                disabled={completePending || noShowPending}
              >
                {t("markArrived")}
              </Button>
              <Button
                type="button"
                size="sm"
                variant="outline"
                className="h-7 text-[10px] px-2 border-amber-300/90 bg-amber-50 text-amber-950"
                onClick={() => onNoShow(a.id)}
                disabled={completePending || noShowPending}
              >
                {t("markNoShow")}
              </Button>
            </>
          )}
          {!terminal && (
            <Button
              type="button"
              size="sm"
              variant="outline"
              className="h-7 text-[10px] px-2 text-destructive border-destructive/30"
              onClick={() => onCancel(a.id)}
              disabled={cancelPending}
            >
              {t("cancel")}
            </Button>
          )}
        </div>
      </div>
    );
  }

  const monthCells = mode === "month" ? monthGridCells(anchorDate) : [];

  const weekDays =
    mode === "week"
      ? Array.from({ length: 7 }, (_, i) => {
          const s = startOfWeekMonday(anchorDate);
          const d = new Date(s);
          d.setDate(s.getDate() + i);
          return d;
        })
      : [];

  const hours = Array.from({ length: DAY_END_HOUR - DAY_START_HOUR }, (_, i) => DAY_START_HOUR + i);

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-center sm:justify-between">
        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-lg border bg-muted/30 p-0.5" role="group" aria-label={t("calendarModeGroup")}>
            {(["month", "week", "day"] as const).map((m) => (
              <Button
                key={m}
                type="button"
                size="sm"
                variant={mode === m ? "default" : "ghost"}
                className="rounded-md px-3"
                onClick={() => onModeChange(m)}
              >
                {m === "month" ? t("calMonth") : m === "week" ? t("calWeek") : t("calDay")}
              </Button>
            ))}
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <label className="flex items-center gap-2 text-sm">
            <span className="text-muted-foreground whitespace-nowrap">{t("calJumpToDate")}</span>
            <input
              type="date"
              value={toDateInputValue(anchorDate)}
              onChange={(e) => {
                const parsed = fromDateInputValue(e.target.value);
                if (parsed) onAnchorChange(startOfLocalDay(parsed));
              }}
              className="rounded-md border border-input bg-background px-2 py-1.5 text-sm tabular-nums"
              aria-label={t("calJumpToDate")}
            />
          </label>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button type="button" variant="outline" size="sm" onClick={navigatePrev} aria-label={t("calPrev")}>
            {t("calPrev")}
          </Button>
          <Button type="button" variant="secondary" size="sm" onClick={goToday}>
            {t("calToday")}
          </Button>
          <Button type="button" variant="outline" size="sm" onClick={navigateNext} aria-label={t("calNext")}>
            {t("calNext")}
          </Button>
          <span className="text-sm font-medium text-foreground min-w-[10rem] sm:text-right">{rangeLabel}</span>
        </div>
      </div>

      <p className="text-xs text-muted-foreground">{t("calendarFetchHint")}</p>
      {onSelectDay && (
        <p className="text-xs text-muted-foreground">{t("calClickDayHint")}</p>
      )}

      {loading ? (
        <p className="text-muted-foreground text-sm py-8 text-center">{t("loading")}</p>
      ) : mode === "month" ? (
        <div className="overflow-x-auto rounded-xl border border-border/80 bg-card shadow-sm">
          <div className="grid grid-cols-7 min-w-[640px]">
            {weekdayLabels.map((w) => (
              <div key={w} className="border-b bg-muted/40 px-1 py-2 text-center text-xs font-medium text-muted-foreground">
                {w}
              </div>
            ))}
            {monthCells.map((day) => {
              const inMonth = isSameMonth(day, anchorDate);
              const list = appointmentsForDay(day);
              const maxShow = 3;
              const shown = list.slice(0, maxShow);
              const more = list.length - shown.length;
              const dayStart = startOfLocalDay(day);
              const dayLabel = day.toLocaleDateString(dateLocale, {
                weekday: "short",
                day: "numeric",
                month: "short",
              });
              return (
                <div
                  key={day.toISOString()}
                  className={cn(
                    "min-h-[5.5rem] border-b border-r p-0 align-top",
                    !inMonth && "bg-muted/20 text-muted-foreground"
                  )}
                >
                  <button
                    type="button"
                    onClick={() => onSelectDay?.(dayStart)}
                    disabled={!onSelectDay}
                    className={cn(
                      "flex min-h-[5.5rem] w-full flex-col p-1 text-left transition-colors",
                      onSelectDay && "cursor-pointer hover:bg-primary/5 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-ring",
                      !onSelectDay && "cursor-default"
                    )}
                    aria-label={onSelectDay ? t("calOpenDayAria", { date: dayLabel }) : undefined}
                  >
                    <div className={cn("text-xs font-semibold tabular-nums", inMonth ? "text-foreground" : "text-muted-foreground")}>
                      {day.getDate()}
                    </div>
                    <div className="mt-1 space-y-0.5">
                      {shown.map((a) => (
                        <div
                          key={a.id}
                          className={cn(
                            "truncate rounded border px-1 py-0.5 text-[10px] leading-tight",
                            appointmentStatusBadgeClass(a.status)
                          )}
                          title={`${clientDisplayName(a.client_id)} · ${new Date(a.start_at).toLocaleTimeString(dateLocale, { hour: "2-digit", minute: "2-digit" })}`}
                        >
                          {new Date(a.start_at).toLocaleTimeString(dateLocale, { hour: "2-digit", minute: "2-digit" })}{" "}
                          {clientDisplayName(a.client_id)}
                        </div>
                      ))}
                      {more > 0 && <div className="text-[10px] text-muted-foreground">+{more}</div>}
                    </div>
                  </button>
                </div>
              );
            })}
          </div>
        </div>
      ) : mode === "week" ? (
        <div className="overflow-x-auto rounded-xl border border-border/80 bg-card shadow-sm">
          <div className="grid grid-cols-7 min-w-[720px] divide-x">
            {weekDays.map((day) => {
              const list = appointmentsForDay(day);
              const today = isSameLocalDay(day, new Date());
              const dayStart = startOfLocalDay(day);
              const headerLabel = day.toLocaleDateString(dateLocale, {
                weekday: "short",
                day: "numeric",
                month: "short",
              });
              return (
                <div key={day.toISOString()} className={cn("flex min-h-[14rem] flex-col p-2", today && "bg-primary/5")}>
                  {onSelectDay ? (
                    <button
                      type="button"
                      onClick={() => onSelectDay(dayStart)}
                      className="mb-2 w-full rounded-md border border-transparent pb-2 text-center text-xs font-semibold transition-colors hover:border-primary/30 hover:bg-primary/5 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
                      aria-label={t("calOpenDayAria", { date: headerLabel })}
                    >
                      <div className="text-muted-foreground">{day.toLocaleDateString(dateLocale, { weekday: "short" })}</div>
                      <div className="text-base text-foreground tabular-nums">{day.getDate()}</div>
                      <span className="mt-0.5 block text-[10px] font-normal text-primary">{t("calOpenThisDay")}</span>
                    </button>
                  ) : (
                    <div className="text-center text-xs font-semibold border-b pb-2 mb-2">
                      <div className="text-muted-foreground">{day.toLocaleDateString(dateLocale, { weekday: "short" })}</div>
                      <div className="text-base text-foreground tabular-nums">{day.getDate()}</div>
                    </div>
                  )}
                  <div className="min-h-0 flex-1 space-y-2 overflow-y-auto">
                    {list.length === 0 ? (
                      <p className="text-[11px] text-muted-foreground text-center py-2">{t("calNoAppointments")}</p>
                    ) : (
                      list.map((a) => <AppointmentCard key={a.id} a={a} />)
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      ) : (
        <div className="rounded-xl border border-border/80 bg-card shadow-sm overflow-hidden">
          <div className="border-b bg-muted/40 px-4 py-2 text-sm font-medium">
            {startOfLocalDay(anchorDate).toLocaleDateString(dateLocale, {
              weekday: "long",
              day: "numeric",
              month: "long",
              year: "numeric",
            })}
          </div>
          <div className="max-h-[min(70vh,720px)] overflow-y-auto">
            <div className="grid grid-cols-[3rem_1fr]">
              {hours.map((h) => {
                const slotStart = new Date(anchorDate.getFullYear(), anchorDate.getMonth(), anchorDate.getDate(), h, 0, 0, 0);
                const slotEnd = new Date(anchorDate.getFullYear(), anchorDate.getMonth(), anchorDate.getDate(), h + 1, 0, 0, 0);
                const inHour = sorted.filter((a) => {
                  const t0 = new Date(a.start_at).getTime();
                  return t0 >= slotStart.getTime() && t0 < slotEnd.getTime();
                });
                return (
                  <div key={h} className="contents">
                    <div className="border-b border-r bg-muted/20 px-1 py-2 text-right text-[11px] text-muted-foreground tabular-nums">
                      {String(h).padStart(2, "0")}:00
                    </div>
                    <div className="border-b p-2 min-h-[3.5rem]">
                      <div className="space-y-2">
                        {inHour.map((a) => (
                          <AppointmentCard key={a.id} a={a} />
                        ))}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
            {sorted.filter((a) => {
              const hr = new Date(a.start_at).getHours();
              return hr < DAY_START_HOUR || hr >= DAY_END_HOUR;
            }).length > 0 && (
              <div className="border-t p-3 space-y-2 bg-muted/15">
                <p className="text-xs font-medium text-muted-foreground">{t("calOutsideHours")}</p>
                {sorted
                  .filter((a) => {
                    const hr = new Date(a.start_at).getHours();
                    return hr < DAY_START_HOUR || hr >= DAY_END_HOUR;
                  })
                  .map((a) => (
                    <AppointmentCard key={a.id} a={a} />
                  ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
