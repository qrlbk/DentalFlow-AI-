"use client";

import { useEffect, useState, useCallback, useRef, useMemo } from "react";
import { useLocale, useTranslations } from "next-intl";
import {
  useAppointments,
  useSlots,
  useCreateAppointmentMutation,
  useCancelAppointmentMutation,
  useCompleteAppointmentMutation,
  useMarkNoShowAppointmentMutation,
} from "@/hooks/useAppointments";
import { useClients } from "@/hooks/useClients";
import { useBranches, useDoctors, useServices, useServiceAvailability } from "@/hooks/useTenantData";
import type { SlotResponse } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { PageHeader } from "@/components/layout/PageHeader";
import { intlLocaleForAppLocale } from "@/lib/intl-locale";
import { cn } from "@/lib/utils";
import { calendarRangeISO, startOfLocalDay } from "@/lib/appointment-calendar";
import { AppointmentsCalendarView, type CalendarGranularity } from "@/components/appointments/AppointmentsCalendarView";

function appointmentStatusBadgeClass(status: string): string {
  switch (status) {
    case "cancelled":
      return "bg-slate-100 text-slate-800 border-slate-200";
    case "pending_confirmation":
      return "bg-amber-50 text-amber-950 border-amber-200";
    case "confirmed":
      return "bg-sky-50 text-sky-900 border-sky-200";
    case "completed":
      return "bg-emerald-50 text-emerald-900 border-emerald-200";
    case "no_show":
      return "bg-rose-50 text-rose-900 border-rose-200";
    case "rescheduled":
      return "bg-violet-50 text-violet-900 border-violet-200";
    default:
      return "bg-muted/80 text-muted-foreground border-border";
  }
}

export default function AppointmentsPage() {
  const t = useTranslations("appointments");
  const tc = useTranslations("common");
  const locale = useLocale();
  const dateLocale = intlLocaleForAppLocale(locale);
  const [filterDoctor, setFilterDoctor] = useState("");
  const [filterBranch, setFilterBranch] = useState("");
  const [filterStatus, setFilterStatus] = useState("");
  const [filterFrom, setFilterFrom] = useState("");
  const [filterTo, setFilterTo] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [newClientId, setNewClientId] = useState("");
  const [newDoctorId, setNewDoctorId] = useState("");
  const [newBranchId, setNewBranchId] = useState("");
  const [newServiceId, setNewServiceId] = useState("");
  const [selectedSlot, setSelectedSlot] = useState<SlotResponse | null>(null);
  const [slotFromDate, setSlotFromDate] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [pageView, setPageView] = useState<"list" | "calendar">("list");
  const [calendarMode, setCalendarMode] = useState<CalendarGranularity>("month");
  const [calendarAnchor, setCalendarAnchor] = useState<Date>(() => new Date());

  const apptStatusLabel = (status: string) => {
    if (status === "pending_confirmation") return t("pending");
    if (status === "confirmed") return t("confirmed");
    if (status === "cancelled") return t("cancelled");
    if (status === "completed") return t("completed");
    if (status === "no_show") return t("noShow");
    return status;
  };

  const appointmentQueryParams = useMemo(() => {
    const base = {
      doctor_id: filterDoctor || undefined,
      branch_id: filterBranch || undefined,
      status: filterStatus || undefined,
      size: 100 as const,
    };
    if (pageView === "list") {
      return {
        ...base,
        from_date: filterFrom ? `${filterFrom}T00:00:00` : undefined,
        to_date: filterTo ? `${filterTo}T23:59:59` : undefined,
      };
    }
    const { from, to } = calendarRangeISO(calendarAnchor, calendarMode);
    return { ...base, from_date: from, to_date: to };
  }, [pageView, filterDoctor, filterBranch, filterStatus, filterFrom, filterTo, calendarAnchor, calendarMode]);

  const { data: appointments = [], isLoading: loading, refetch: refetchAppointments } = useAppointments(appointmentQueryParams);
  // Backend GET /clients caps size at 100 (le=100); larger values return 422.
  const { data: clientsData } = useClients({ size: 100 });
  const clients = clientsData?.items ?? [];
  const { data: branches = [] } = useBranches();
  const { data: doctors = [] } = useDoctors();
  const { data: services = [] } = useServices();
  const { data: serviceAvailability = [] } = useServiceAvailability();
  const slotFrom = slotFromDate ? `${slotFromDate}T00:00:00` : undefined;
  const slotTo = slotFromDate ? `${slotFromDate}T23:59:59` : undefined;
  const { data: slots = [] } = useSlots({
    doctor_id: newDoctorId || undefined,
    branch_id: newBranchId || undefined,
    service_id: newServiceId || undefined,
    from_date: slotFrom,
    to_date: slotTo,
  });
  const createMutation = useCreateAppointmentMutation();
  const cancelMutation = useCancelAppointmentMutation();
  const completeMutation = useCompleteAppointmentMutation();
  const noShowMutation = useMarkNoShowAppointmentMutation();
  const modalRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    setSelectedSlot(null);
  }, [newDoctorId, newBranchId, newServiceId]);

  useEffect(() => {
    if (!modalOpen || !modalRef.current) return;
    const el = modalRef.current;
    const focusable = el.querySelectorAll<HTMLElement>(
      'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'
    );
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    first?.focus();
    function onKeyDown(e: KeyboardEvent) {
      if (e.key !== "Tab") return;
      if (e.shiftKey) {
        if (document.activeElement === first) {
          e.preventDefault();
          last?.focus();
        }
      } else {
        if (document.activeElement === last) {
          e.preventDefault();
          first?.focus();
        }
      }
    }
    el.addEventListener("keydown", onKeyDown);
    return () => el.removeEventListener("keydown", onKeyDown);
  }, [modalOpen]);

  const availableServiceIds = useMemo(() => {
    if (!newDoctorId || !newBranchId) return null;
    return new Set(
      serviceAvailability
        .filter((a) => a.doctor_id === newDoctorId && a.branch_id === newBranchId)
        .map((a) => a.service_id)
    );
  }, [newDoctorId, newBranchId, serviceAvailability]);
  useEffect(() => {
    if (availableServiceIds != null && newServiceId && !availableServiceIds.has(newServiceId)) setNewServiceId("");
  }, [availableServiceIds, newServiceId]);

  const openModal = useCallback(() => {
    setModalOpen(true);
    setError(null);
    setSelectedSlot(null);
  }, []);

  const handleCalendarSelectDay = useCallback((day: Date) => {
    setCalendarAnchor(startOfLocalDay(day));
    setCalendarMode("day");
  }, []);

  const closeModal = useCallback(() => {
    setModalOpen(false);
    triggerRef.current?.focus();
  }, []);

  const handleCreate = async () => {
    if (!selectedSlot || !newClientId || !newDoctorId || !newBranchId || !newServiceId) {
      setError(t("errorFields"));
      return;
    }
    setError(null);
    try {
      await createMutation.mutateAsync({
        client_id: newClientId,
        doctor_id: newDoctorId,
        branch_id: newBranchId,
        service_id: newServiceId,
        start_at: selectedSlot.start_at,
      });
      closeModal();
      refetchAppointments();
    } catch (e) {
      setError(e instanceof Error ? e.message : t("errorCreate"));
    }
  };

  const handleCancel = async (id: string) => {
    if (!confirm(t("cancelConfirm"))) return;
    const reason = (window.prompt(t("cancelReasonPrompt"), "") || "").trim();
    if (!reason) {
      setError(t("cancelReasonRequired"));
      return;
    }
    try {
      await cancelMutation.mutateAsync({ appointmentId: id, reason });
      refetchAppointments();
    } catch (e) {
      setError(e instanceof Error ? e.message : t("errorCancel"));
    }
  };

  const handleComplete = async (id: string) => {
    if (!confirm(t("completeConfirm"))) return;
    setError(null);
    try {
      await completeMutation.mutateAsync(id);
      refetchAppointments();
    } catch (e) {
      setError(e instanceof Error ? e.message : t("errorComplete"));
    }
  };

  const handleNoShow = async (id: string) => {
    if (!confirm(t("noShowConfirm"))) return;
    setError(null);
    try {
      await noShowMutation.mutateAsync(id);
      refetchAppointments();
    } catch (e) {
      setError(e instanceof Error ? e.message : t("errorNoShow"));
    }
  };

  const canMarkVisitOutcome = (status: string) =>
    status === "confirmed" || status === "pending_confirmation";

  const clientDisplayName = (clientId: string) => {
    const c = clients.find((x) => x.id === clientId);
    return c?.full_name?.trim() || c?.email?.trim() || c?.phone?.trim() || clientId.slice(0, 8);
  };

  return (
    <div className="space-y-6">
      <PageHeader title={t("title")} description={t("pageDescription")} />

      {/* Вынесено из шапки: заметнее на всех ширинах и не теряется при старых кэшах шапки */}
      <div className="flex flex-col gap-3 rounded-xl border border-border/80 bg-card p-4 shadow-sm sm:flex-row sm:flex-wrap sm:items-center sm:justify-between">
        <div
          className="inline-flex w-fit max-w-full rounded-lg border border-border/80 bg-muted/30 p-0.5"
          role="group"
          aria-label={t("viewModeGroup")}
        >
          <Button
            type="button"
            size="sm"
            variant={pageView === "list" ? "default" : "ghost"}
            className="rounded-md"
            onClick={() => setPageView("list")}
          >
            {t("viewList")}
          </Button>
          <Button
            type="button"
            size="sm"
            variant={pageView === "calendar" ? "default" : "ghost"}
            className="rounded-md"
            onClick={() => setPageView("calendar")}
          >
            {t("viewCalendar")}
          </Button>
        </div>
        <Button ref={triggerRef} className="w-full sm:w-auto shrink-0" onClick={openModal}>
          {t("newButton")}
        </Button>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>{t("filters")}</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex flex-wrap gap-4 items-end">
            <label htmlFor="filter-doctor" className="flex flex-col gap-1">
              <span className="text-sm text-muted-foreground">{t("doctor")}</span>
              <select
                id="filter-doctor"
                value={filterDoctor}
                onChange={(e) => setFilterDoctor(e.target.value)}
                className="rounded border px-2 py-1.5 text-sm min-w-[140px]"
              >
                <option value="">{tc("all")}</option>
                {doctors.map((d) => (
                  <option key={d.id} value={d.id}>{d.full_name}</option>
                ))}
              </select>
            </label>
            <label htmlFor="filter-branch" className="flex flex-col gap-1">
              <span className="text-sm text-muted-foreground">{t("branch")}</span>
              <select
                id="filter-branch"
                value={filterBranch}
                onChange={(e) => setFilterBranch(e.target.value)}
                className="rounded border px-2 py-1.5 text-sm min-w-[140px]"
              >
                <option value="">{tc("all")}</option>
                {branches.map((b) => (
                  <option key={b.id} value={b.id}>{b.name}</option>
                ))}
              </select>
            </label>
            <label htmlFor="filter-status" className="flex flex-col gap-1">
              <span className="text-sm text-muted-foreground">{t("status")}</span>
              <select
                id="filter-status"
                value={filterStatus}
                onChange={(e) => setFilterStatus(e.target.value)}
                className="rounded border px-2 py-1.5 text-sm min-w-[140px]"
              >
                <option value="">{tc("all")}</option>
                <option value="pending_confirmation">{t("pending")}</option>
                <option value="confirmed">{t("confirmed")}</option>
                <option value="cancelled">{t("cancelled")}</option>
                <option value="completed">{t("completed")}</option>
                <option value="no_show">{t("noShow")}</option>
              </select>
            </label>
            <label htmlFor="filter-from" className="flex flex-col gap-1">
              <span className="text-sm text-muted-foreground">{t("dateFrom")}</span>
              <input
                id="filter-from"
                type="date"
                value={filterFrom}
                onChange={(e) => setFilterFrom(e.target.value)}
                className="rounded border px-2 py-1.5 text-sm"
              />
            </label>
            <label htmlFor="filter-to" className="flex flex-col gap-1">
              <span className="text-sm text-muted-foreground">{t("dateTo")}</span>
              <input
                id="filter-to"
                type="date"
                value={filterTo}
                onChange={(e) => setFilterTo(e.target.value)}
                className="rounded border px-2 py-1.5 text-sm"
              />
            </label>
          </div>
        </CardContent>
      </Card>

      {error && !modalOpen && <p className="text-destructive text-sm">{error}</p>}

      {pageView === "calendar" && (
        <Card>
          <CardHeader>
            <CardTitle>{t("calendarTitle")}</CardTitle>
          </CardHeader>
          <CardContent>
            <AppointmentsCalendarView
              appointments={appointments}
              loading={loading}
              mode={calendarMode}
              anchorDate={calendarAnchor}
              onAnchorChange={setCalendarAnchor}
              onModeChange={setCalendarMode}
              dateLocale={dateLocale}
              apptStatusLabel={apptStatusLabel}
              appointmentStatusBadgeClass={appointmentStatusBadgeClass}
              clientDisplayName={clientDisplayName}
              doctors={doctors}
              branches={branches}
              services={services}
              canMarkVisitOutcome={canMarkVisitOutcome}
              onCancel={handleCancel}
              onComplete={handleComplete}
              onNoShow={handleNoShow}
              completePending={completeMutation.isPending}
              noShowPending={noShowMutation.isPending}
              cancelPending={cancelMutation.isPending}
              onSelectDay={handleCalendarSelectDay}
            />
          </CardContent>
        </Card>
      )}

      {pageView === "list" && (
      <Card>
        <CardHeader>
          <CardTitle>{t("list")}</CardTitle>
        </CardHeader>
        <CardContent>
          {loading ? (
            <p className="text-muted-foreground">{t("loading")}</p>
          ) : appointments.length === 0 ? (
            <p className="text-muted-foreground">{t("noRecords")}</p>
          ) : (
            <div className="overflow-x-auto rounded-xl border border-border/80 bg-card shadow-sm">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-border/80 bg-muted/50">
                    <th className="text-left py-3 px-3 font-semibold text-foreground/90 first:pl-4">{t("thStart")}</th>
                    <th className="text-left py-3 px-3 font-semibold text-foreground/90">{t("thEnd")}</th>
                    <th className="text-left py-3 px-3 font-semibold text-foreground/90">{t("thClient")}</th>
                    <th className="text-left py-3 px-3 font-semibold text-foreground/90">{t("thDoctor")}</th>
                    <th className="text-left py-3 px-3 font-semibold text-foreground/90">{t("thBranch")}</th>
                    <th className="text-left py-3 px-3 font-semibold text-foreground/90">{t("thStatus")}</th>
                    <th className="text-left py-3 px-3 font-semibold text-foreground/90 last:pr-4">{t("thActions")}</th>
                  </tr>
                </thead>
                <tbody>
                  {appointments.map((a) => (
                    <tr
                      key={a.id}
                      className="border-b border-border/50 transition-colors last:border-0 hover:bg-muted/35"
                    >
                      <td className="py-2.5 px-3 text-foreground/90 first:pl-4 tabular-nums">
                        {new Date(a.start_at).toLocaleString(dateLocale)}
                      </td>
                      <td className="py-2.5 px-3 text-muted-foreground tabular-nums">
                        {new Date(a.end_at).toLocaleString(dateLocale)}
                      </td>
                      <td className="py-2.5 px-3 max-w-[10rem] truncate font-medium text-foreground" title={clientDisplayName(a.client_id)}>
                        {clientDisplayName(a.client_id)}
                      </td>
                      <td className="py-2.5 px-3 max-w-[9rem] truncate" title={doctors.find((d) => d.id === a.doctor_id)?.full_name}>
                        {doctors.find((d) => d.id === a.doctor_id)?.full_name ?? a.doctor_id.slice(0, 8)}
                      </td>
                      <td className="py-2.5 px-3 max-w-[9rem] truncate" title={branches.find((b) => b.id === a.branch_id)?.name}>
                        {branches.find((b) => b.id === a.branch_id)?.name ?? a.branch_id.slice(0, 8)}
                      </td>
                      <td className="py-2.5 px-3 align-middle">
                        <span
                          className={cn(
                            "inline-flex max-w-full items-center rounded-full border px-2.5 py-0.5 text-xs font-medium leading-tight",
                            appointmentStatusBadgeClass(a.status)
                          )}
                        >
                          {apptStatusLabel(a.status)}
                        </span>
                      </td>
                      <td className="py-2.5 px-3 align-middle last:pr-4">
                        <div className="flex flex-wrap items-center gap-2">
                          {canMarkVisitOutcome(a.status) && (
                            <>
                              <Button
                                size="sm"
                                className="shadow-sm"
                                onClick={() => handleComplete(a.id)}
                                disabled={completeMutation.isPending || noShowMutation.isPending}
                              >
                                {t("markArrived")}
                              </Button>
                              <Button
                                variant="outline"
                                size="sm"
                                className="border-amber-300/90 bg-amber-50 text-amber-950 shadow-sm hover:bg-amber-100"
                                onClick={() => handleNoShow(a.id)}
                                disabled={completeMutation.isPending || noShowMutation.isPending}
                              >
                                {t("markNoShow")}
                              </Button>
                            </>
                          )}
                          {a.status !== "cancelled" && a.status !== "completed" && a.status !== "no_show" && (
                            <Button
                              variant="outline"
                              size="sm"
                              className="border-destructive/30 text-destructive hover:bg-destructive/10"
                              onClick={() => handleCancel(a.id)}
                              disabled={cancelMutation.isPending}
                            >
                              {t("cancel")}
                            </Button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
      )}

      {modalOpen && (
        <div
          className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby="appointment-dialog-title"
          ref={modalRef}
        >
          <Card className="w-full max-w-lg max-h-[90vh] overflow-y-auto">
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle id="appointment-dialog-title">{t("newTitle")}</CardTitle>
              <Button variant="ghost" size="sm" onClick={closeModal} aria-label={tc("close")}>×</Button>
            </CardHeader>
            <CardContent className="space-y-4">
              {error && <p className="text-destructive text-sm">{error}</p>}
              <div>
                <label htmlFor="modal-client" className="block text-sm font-medium mb-1">{t("client")}</label>
                <select
                  id="modal-client"
                  value={newClientId}
                  onChange={(e) => setNewClientId(e.target.value)}
                  className="w-full rounded border px-3 py-2 text-sm"
                >
                  <option value="">{t("pickClient")}</option>
                  {clients.map((c) => (
                    <option key={c.id} value={c.id}>{c.full_name || c.email || c.phone || c.id.slice(0, 8)}</option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="modal-service" className="block text-sm font-medium mb-1">{t("service")}</label>
                <select
                  id="modal-service"
                  value={newServiceId}
                  onChange={(e) => setNewServiceId(e.target.value)}
                  className="w-full rounded border px-3 py-2 text-sm"
                >
                  <option value="">{t("pickService")}</option>
                  {(availableServiceIds != null ? services.filter((s) => availableServiceIds.has(s.id)) : services).map((s) => (
                    <option key={s.id} value={s.id}>{s.name} ({s.duration_minutes} {t("minAbbr")})</option>
                  ))}
                </select>
                {availableServiceIds != null && availableServiceIds.size === 0 && (
                  <p className="text-muted-foreground text-xs mt-1">{t("noAssignmentsHint")}</p>
                )}
              </div>
              <div>
                <label htmlFor="modal-doctor" className="block text-sm font-medium mb-1">{t("doctor")}</label>
                <select
                  id="modal-doctor"
                  value={newDoctorId}
                  onChange={(e) => setNewDoctorId(e.target.value)}
                  className="w-full rounded border px-3 py-2 text-sm"
                >
                  <option value="">{t("pickDoctor")}</option>
                  {doctors.map((d) => (
                    <option key={d.id} value={d.id}>{d.full_name}</option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="modal-branch" className="block text-sm font-medium mb-1">{t("branch")}</label>
                <select
                  id="modal-branch"
                  value={newBranchId}
                  onChange={(e) => setNewBranchId(e.target.value)}
                  className="w-full rounded border px-3 py-2 text-sm"
                >
                  <option value="">{t("pickBranch")}</option>
                  {branches.map((b) => (
                    <option key={b.id} value={b.id}>{b.name}</option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="modal-date" className="block text-sm font-medium mb-1">{t("dateForSlots")}</label>
                <input
                  id="modal-date"
                  type="date"
                  value={slotFromDate}
                  onChange={(e) => setSlotFromDate(e.target.value)}
                  className="w-full rounded border px-3 py-2 text-sm"
                />
              </div>
              {newDoctorId && newBranchId && newServiceId && (
                <div role="group" aria-labelledby="modal-slots-label">
                  <p id="modal-slots-label" className="block text-sm font-medium mb-1">{t("availableSlots")}</p>
                  <div className="border rounded p-2 max-h-40 overflow-y-auto flex flex-wrap gap-2">
                    {slots.length === 0 ? (
                      <p className="text-muted-foreground text-sm">{t("slotsPlaceholder")}</p>
                    ) : (
                      slots.map((slot) => (
                        <button
                          key={slot.start_at}
                          type="button"
                          onClick={() => setSelectedSlot(slot)}
                          className={`rounded px-2 py-1 text-xs border ${
                            selectedSlot?.start_at === slot.start_at ? "bg-primary text-primary-foreground" : "bg-muted/50"
                          }`}
                        >
                          {new Date(slot.start_at).toLocaleString(dateLocale, { dateStyle: "short", timeStyle: "short" })}
                        </button>
                      ))
                    )}
                  </div>
                </div>
              )}
              <div className="flex gap-2 pt-2">
                <Button onClick={handleCreate} disabled={createMutation.isPending || !selectedSlot}>
                  {t("create")}
                </Button>
                <Button variant="outline" onClick={closeModal}>{t("close")}</Button>
              </div>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
