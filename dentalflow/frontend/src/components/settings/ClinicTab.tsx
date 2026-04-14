"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { tenantApi, type WorkingHoursCreatePayload } from "@/lib/api";
import { useClinics, useBranches, useDoctors, useServices, useServiceAvailability, useWorkingHours } from "@/hooks/useTenantData";
import { useMe } from "@/hooks/useMe";
import { canWriteClinicSettings } from "@/lib/permissions";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

export function ClinicTab() {
  const t = useTranslations("clinic");
  const tc = useTranslations("common");
  const weekdays = tc.raw("weekdaysShort") as string[];
  const queryClient = useQueryClient();
  const [error, setError] = useState("");
  const [saving, setSaving] = useState<string | null>(null);
  const [clinicForm, setClinicForm] = useState({ name: "", address: "" });
  const [branchForm, setBranchForm] = useState({ name: "", address: "" });
  const [branchClinicId, setBranchClinicId] = useState("");
  const [doctorForm, setDoctorForm] = useState({ full_name: "", specialization: "" });
  const [doctorBranchIds, setDoctorBranchIds] = useState<string[]>([]);
  const [serviceForm, setServiceForm] = useState({ name: "", duration_minutes: 30, price: "" });
  const [availForm, setAvailForm] = useState({ service_id: "", doctor_id: "", branch_id: "" });
  const [whForm, setWhForm] = useState<WorkingHoursCreatePayload>({
    doctor_id: "",
    branch_id: "",
    day_of_week: 0,
    start_time: "09:00",
    end_time: "18:00",
  });

  const { data: clinics = [] } = useClinics();
  const { data: branches = [] } = useBranches();
  const { data: doctors = [] } = useDoctors();
  const { data: services = [] } = useServices();
  const { data: serviceAvailability = [] } = useServiceAvailability();
  const { data: workingHours = [] } = useWorkingHours();
  const { data: me } = useMe();
  const canMutate = canWriteClinicSettings(me?.role);

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ["tenant"] });
  };

  return (
    <div className="space-y-4">
      {error && <p className="text-sm text-destructive">{error}</p>}
      <Card>
        <CardHeader>
          <CardTitle>{t("titleClinics")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {clinics.length === 0 ? (
            <p className="text-muted-foreground text-sm">{t("emptyClinics")}</p>
          ) : (
            <ul className="space-y-2 text-sm">
              {clinics.map((c) => (
                <li key={c.id} className="flex flex-wrap items-center justify-between gap-2">
                  <span>
                    {c.name} · {c.address || tc("dash")}
                  </span>
                  {canMutate && (
                    <Button
                      variant="ghost"
                      size="sm"
                      className="text-destructive shrink-0"
                      disabled={saving === `del-clinic:${c.id}`}
                      onClick={async () => {
                        if (!window.confirm(t("confirmDeleteClinic", { name: c.name }))) return;
                        setSaving(`del-clinic:${c.id}`);
                        setError("");
                        try {
                          await tenantApi.deleteClinic("", c.id);
                          toast.success(t("toastRemoved"));
                          invalidate();
                        } catch (e: unknown) {
                          setError((e as Error)?.message || t("error"));
                        } finally {
                          setSaving(null);
                        }
                      }}
                    >
                      {saving === `del-clinic:${c.id}` ? t("saving") : t("delete")}
                    </Button>
                  )}
                </li>
              ))}
            </ul>
          )}
          <div className="flex flex-wrap gap-2 items-end border-t pt-4">
            <div>
              <label className="block text-xs text-muted-foreground mb-1">{t("labelName")}</label>
              <input
                value={clinicForm.name}
                onChange={(e) => setClinicForm((f) => ({ ...f, name: e.target.value }))}
                className="rounded border px-2 py-1.5 text-sm w-48"
                placeholder={t("clinicNamePh")}
              />
            </div>
            <div>
              <label className="block text-xs text-muted-foreground mb-1">{t("labelAddress")}</label>
              <input
                value={clinicForm.address}
                onChange={(e) => setClinicForm((f) => ({ ...f, address: e.target.value }))}
                className="rounded border px-2 py-1.5 text-sm w-56"
                placeholder={t("addressPh")}
              />
            </div>
            <Button
              size="sm"
              disabled={!clinicForm.name.trim() || saving === "clinic" || !canMutate}
              onClick={async () => {
                setSaving("clinic");
                setError("");
                try {
                  await tenantApi.createClinic("", { name: clinicForm.name.trim(), address: clinicForm.address.trim() || undefined });
                  setClinicForm({ name: "", address: "" });
                  invalidate();
                } catch (e: unknown) {
                  setError((e as Error)?.message || t("error"));
                } finally {
                  setSaving(null);
                }
              }}
            >
              {saving === "clinic" ? t("saving") : t("addClinic")}
            </Button>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("titleBranches")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {branches.length === 0 ? (
            <p className="text-muted-foreground text-sm">{t("emptyBranches")}</p>
          ) : (
            <ul className="space-y-2 text-sm">
              {branches.map((b) => (
                <li key={b.id} className="flex flex-wrap items-center justify-between gap-2">
                  <span>
                    {b.name} · {b.address || tc("dash")}
                  </span>
                  {canMutate && (
                    <Button
                      variant="ghost"
                      size="sm"
                      className="text-destructive shrink-0"
                      disabled={saving === `del-branch:${b.id}`}
                      onClick={async () => {
                        if (!window.confirm(t("confirmDeleteBranch", { name: b.name }))) return;
                        setSaving(`del-branch:${b.id}`);
                        setError("");
                        try {
                          await tenantApi.deleteBranch("", b.id);
                          toast.success(t("toastRemoved"));
                          invalidate();
                        } catch (e: unknown) {
                          setError((e as Error)?.message || t("error"));
                        } finally {
                          setSaving(null);
                        }
                      }}
                    >
                      {saving === `del-branch:${b.id}` ? t("saving") : t("delete")}
                    </Button>
                  )}
                </li>
              ))}
            </ul>
          )}
          {clinics.length > 0 && (
            <div className="flex flex-wrap gap-2 items-end border-t pt-4">
              <div>
                <label className="block text-xs text-muted-foreground mb-1">{t("labelClinic")}</label>
                <select
                  value={branchClinicId || clinics[0]?.id}
                  onChange={(e) => setBranchClinicId(e.target.value)}
                  className="rounded border px-2 py-1.5 text-sm w-48"
                >
                  {clinics.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs text-muted-foreground mb-1">{t("labelBranchName")}</label>
                <input
                  value={branchForm.name}
                  onChange={(e) => setBranchForm((f) => ({ ...f, name: e.target.value }))}
                  className="rounded border px-2 py-1.5 text-sm w-40"
                  placeholder={t("branchPh")}
                />
              </div>
              <div>
                <label className="block text-xs text-muted-foreground mb-1">{t("labelAddress")}</label>
                <input
                  value={branchForm.address}
                  onChange={(e) => setBranchForm((f) => ({ ...f, address: e.target.value }))}
                  className="rounded border px-2 py-1.5 text-sm w-56"
                  placeholder={t("addressPh")}
                />
              </div>
              <Button
                size="sm"
                disabled={!branchForm.name.trim() || saving === "branch" || !canMutate}
                onClick={async () => {
                  const cid = branchClinicId || clinics[0]?.id;
                  if (!cid) return;
                  setSaving("branch");
                  setError("");
                  try {
                    await tenantApi.createBranch("", {
                      clinic_id: cid,
                      name: branchForm.name.trim(),
                      address: branchForm.address.trim() || undefined,
                      timezone: "UTC",
                    });
                    setBranchForm({ name: "", address: "" });
                    invalidate();
                  } catch (e: unknown) {
                    setError((e as Error)?.message || t("error"));
                  } finally {
                    setSaving(null);
                  }
                }}
              >
                {saving === "branch" ? t("saving") : t("addBranch")}
              </Button>
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("titleDoctors")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {doctors.length === 0 ? (
            <p className="text-muted-foreground text-sm">{t("emptyDoctors")}</p>
          ) : (
            <ul className="space-y-2 text-sm">
              {doctors.map((d) => (
                <li key={d.id} className="flex flex-wrap items-center justify-between gap-2">
                  <span>
                    {d.full_name} · {d.specialization || tc("dash")}
                  </span>
                  {canMutate && (
                    <Button
                      variant="ghost"
                      size="sm"
                      className="text-destructive shrink-0"
                      disabled={saving === `del-doctor:${d.id}`}
                      onClick={async () => {
                        if (!window.confirm(t("confirmDeleteDoctor", { name: d.full_name }))) return;
                        setSaving(`del-doctor:${d.id}`);
                        setError("");
                        try {
                          await tenantApi.deleteDoctor("", d.id);
                          toast.success(t("toastRemoved"));
                          invalidate();
                        } catch (e: unknown) {
                          setError((e as Error)?.message || t("error"));
                        } finally {
                          setSaving(null);
                        }
                      }}
                    >
                      {saving === `del-doctor:${d.id}` ? t("saving") : t("delete")}
                    </Button>
                  )}
                </li>
              ))}
            </ul>
          )}
          {branches.length > 0 && (
            <div className="flex flex-wrap gap-2 items-end border-t pt-4">
              <div>
                <label className="block text-xs text-muted-foreground mb-1">{t("labelFullName")}</label>
                <input
                  value={doctorForm.full_name}
                  onChange={(e) => setDoctorForm((f) => ({ ...f, full_name: e.target.value }))}
                  className="rounded border px-2 py-1.5 text-sm w-48"
                  placeholder={t("doctorNamePh")}
                />
              </div>
              <div>
                <label className="block text-xs text-muted-foreground mb-1">{t("labelSpecialization")}</label>
                <input
                  value={doctorForm.specialization}
                  onChange={(e) => setDoctorForm((f) => ({ ...f, specialization: e.target.value }))}
                  className="rounded border px-2 py-1.5 text-sm w-40"
                  placeholder={t("specializationPh")}
                />
              </div>
              <div>
                <label className="block text-xs text-muted-foreground mb-1">{t("labelBranches")}</label>
                <div className="flex flex-wrap gap-2 max-w-xs">
                  {branches.map((b) => (
                    <label key={b.id} className="flex items-center gap-1 text-sm">
                      <input
                        type="checkbox"
                        checked={doctorBranchIds.includes(b.id)}
                        onChange={(e) =>
                          setDoctorBranchIds((prev) => (e.target.checked ? [...prev, b.id] : prev.filter((id) => id !== b.id)))
                        }
                        className="rounded"
                      />
                      {b.name}
                    </label>
                  ))}
                </div>
              </div>
              <Button
                size="sm"
                disabled={
                  !doctorForm.full_name.trim() || doctorBranchIds.length === 0 || saving === "doctor" || !canMutate
                }
                onClick={async () => {
                  if (doctorBranchIds.length === 0) {
                    setError(t("selectBranch"));
                    return;
                  }
                  setSaving("doctor");
                  setError("");
                  try {
                    await tenantApi.createDoctor("", {
                      full_name: doctorForm.full_name.trim(),
                      specialization: doctorForm.specialization.trim() || undefined,
                      branch_ids: doctorBranchIds,
                    });
                    setDoctorForm({ full_name: "", specialization: "" });
                    setDoctorBranchIds([]);
                    invalidate();
                  } catch (e: unknown) {
                    setError((e as Error)?.message || t("error"));
                  } finally {
                    setSaving(null);
                  }
                }}
              >
                {saving === "doctor" ? t("saving") : t("addDoctor")}
              </Button>
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("titleServices")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {services.length === 0 ? (
            <p className="text-muted-foreground text-sm">{t("emptyServices")}</p>
          ) : (
            <ul className="space-y-2 text-sm">
              {services.map((s) => (
                <li key={s.id} className="flex flex-wrap items-center justify-between gap-2">
                  <span>
                    {s.name} · {s.duration_minutes} {t("minShort")}
                    {s.price != null ? ` · ${s.price} ₸` : ""}
                  </span>
                  {canMutate && (
                    <Button
                      variant="ghost"
                      size="sm"
                      className="text-destructive shrink-0"
                      disabled={saving === `del-service:${s.id}`}
                      onClick={async () => {
                        if (!window.confirm(t("confirmDeleteService", { name: s.name }))) return;
                        setSaving(`del-service:${s.id}`);
                        setError("");
                        try {
                          await tenantApi.deleteService("", s.id);
                          toast.success(t("toastRemoved"));
                          invalidate();
                        } catch (e: unknown) {
                          setError((e as Error)?.message || t("error"));
                        } finally {
                          setSaving(null);
                        }
                      }}
                    >
                      {saving === `del-service:${s.id}` ? t("saving") : t("delete")}
                    </Button>
                  )}
                </li>
              ))}
            </ul>
          )}
          <div className="flex flex-wrap gap-2 items-end border-t pt-4">
            <div>
              <label className="block text-xs text-muted-foreground mb-1">{t("labelName")}</label>
              <input
                value={serviceForm.name}
                onChange={(e) => setServiceForm((f) => ({ ...f, name: e.target.value }))}
                className="rounded border px-2 py-1.5 text-sm w-48"
                placeholder={t("servicePh")}
              />
            </div>
            <div>
              <label className="block text-xs text-muted-foreground mb-1">{t("labelDuration")}</label>
              <input
                type="number"
                min={5}
                value={serviceForm.duration_minutes}
                onChange={(e) => setServiceForm((f) => ({ ...f, duration_minutes: Number(e.target.value) || 30 }))}
                className="rounded border px-2 py-1.5 text-sm w-24"
              />
            </div>
            <div>
              <label className="block text-xs text-muted-foreground mb-1">{t("labelPrice")}</label>
              <input
                value={serviceForm.price}
                onChange={(e) => setServiceForm((f) => ({ ...f, price: e.target.value }))}
                className="rounded border px-2 py-1.5 text-sm w-28"
                placeholder="0"
              />
            </div>
            <Button
              size="sm"
              disabled={
                !serviceForm.name.trim() || saving === "service" || serviceForm.duration_minutes < 1 || !canMutate
              }
              onClick={async () => {
                const priceNum = serviceForm.price.trim() ? Number(serviceForm.price) : undefined;
                if (serviceForm.price.trim() && (Number.isNaN(priceNum) || (priceNum != null && priceNum < 0))) {
                  setError(t("priceInvalid"));
                  return;
                }
                setSaving("service");
                setError("");
                try {
                  await tenantApi.createService("", {
                    name: serviceForm.name.trim(),
                    duration_minutes: Math.min(480, Math.max(1, serviceForm.duration_minutes)),
                    price: priceNum,
                  });
                  setServiceForm({ name: "", duration_minutes: 30, price: "" });
                  invalidate();
                } catch (e: unknown) {
                  setError((e as Error)?.message || t("error"));
                } finally {
                  setSaving(null);
                }
              }}
            >
              {saving === "service" ? t("saving") : t("addService")}
            </Button>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("titleAssignments")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {serviceAvailability.length === 0 ? (
            <p className="text-muted-foreground text-sm">{t("emptyAssignments")}</p>
          ) : (
            <ul className="space-y-2 text-sm">
              {serviceAvailability.map((a) => (
                <li key={`${a.service_id}-${a.doctor_id}-${a.branch_id}`} className="flex items-center gap-2">
                  <span>{services.find((s) => s.id === a.service_id)?.name ?? a.service_id.slice(0, 8)}</span>
                  <span>·</span>
                  <span>{doctors.find((d) => d.id === a.doctor_id)?.full_name ?? a.doctor_id.slice(0, 8)}</span>
                  <span>·</span>
                  <span>{branches.find((b) => b.id === a.branch_id)?.name ?? a.branch_id.slice(0, 8)}</span>
                  <Button
                    variant="ghost"
                    size="sm"
                    className="text-destructive"
                    disabled={saving === "avail-del" || !canMutate}
                    onClick={async () => {
                      setSaving("avail-del");
                      setError("");
                      try {
                        await tenantApi.removeServiceAvailability("", a.service_id, a.doctor_id, a.branch_id);
                        invalidate();
                      } catch (e: unknown) {
                        setError((e as Error)?.message || t("error"));
                      } finally {
                        setSaving(null);
                      }
                    }}
                  >
                    {t("delete")}
                  </Button>
                </li>
              ))}
            </ul>
          )}
          {services.length > 0 && doctors.length > 0 && branches.length > 0 && (
            <div className="flex flex-wrap gap-2 items-end border-t pt-4">
              <div>
                <label className="block text-xs text-muted-foreground mb-1">{t("labelServicePick")}</label>
                <select
                  value={availForm.service_id}
                  onChange={(e) => setAvailForm((f) => ({ ...f, service_id: e.target.value }))}
                  className="rounded border px-2 py-1.5 text-sm w-40"
                >
                  <option value="">—</option>
                  {services.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs text-muted-foreground mb-1">{t("labelDoctorPick")}</label>
                <select
                  value={availForm.doctor_id}
                  onChange={(e) => setAvailForm((f) => ({ ...f, doctor_id: e.target.value }))}
                  className="rounded border px-2 py-1.5 text-sm w-44"
                >
                  <option value="">—</option>
                  {doctors.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.full_name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs text-muted-foreground mb-1">{t("labelBranchPick")}</label>
                <select
                  value={availForm.branch_id}
                  onChange={(e) => setAvailForm((f) => ({ ...f, branch_id: e.target.value }))}
                  className="rounded border px-2 py-1.5 text-sm w-40"
                >
                  <option value="">—</option>
                  {branches.map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.name}
                    </option>
                  ))}
                </select>
              </div>
              <Button
                size="sm"
                disabled={
                  !availForm.service_id ||
                  !availForm.doctor_id ||
                  !availForm.branch_id ||
                  saving === "avail" ||
                  !canMutate
                }
                onClick={async () => {
                  if (!availForm.service_id || !availForm.doctor_id || !availForm.branch_id) return;
                  setSaving("avail");
                  setError("");
                  try {
                    await tenantApi.addServiceAvailability("", {
                      service_id: availForm.service_id,
                      doctor_id: availForm.doctor_id,
                      branch_id: availForm.branch_id,
                    });
                    setAvailForm({ service_id: "", doctor_id: "", branch_id: "" });
                    invalidate();
                  } catch (e: unknown) {
                    setError((e as Error)?.message || t("error"));
                  } finally {
                    setSaving(null);
                  }
                }}
              >
                {saving === "avail" ? t("saving") : tc("add")}
              </Button>
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("titleSchedule")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="text-sm text-muted-foreground">{t("scheduleHint")}</p>
          {workingHours.length === 0 ? (
            <p className="text-muted-foreground text-sm">{t("emptySchedule")}</p>
          ) : (
            <ul className="space-y-2 text-sm">
              {workingHours.map((wh) => (
                <li key={wh.id} className="flex items-center gap-2 flex-wrap">
                  <span>
                    {wh.doctor_id ? doctors.find((d) => d.id === wh.doctor_id)?.full_name ?? t("allDoctors") : t("allDoctors")}
                  </span>
                  <span>·</span>
                  <span>
                    {wh.branch_id ? branches.find((b) => b.id === wh.branch_id)?.name ?? t("allBranches") : t("allBranches")}
                  </span>
                  <span>·</span>
                  <span>{weekdays[wh.day_of_week]}</span>
                  <span>·</span>
                  <span>
                    {wh.start_time.slice(0, 5)}–{wh.end_time.slice(0, 5)}
                  </span>
                  <Button
                    variant="ghost"
                    size="sm"
                    className="text-destructive"
                    disabled={saving === "wh-del" || !canMutate}
                    onClick={async () => {
                      setSaving("wh-del");
                      setError("");
                      try {
                        await tenantApi.deleteWorkingHours("", wh.id);
                        invalidate();
                      } catch (e: unknown) {
                        setError((e as Error)?.message || t("error"));
                      } finally {
                        setSaving(null);
                      }
                    }}
                  >
                    {t("delete")}
                  </Button>
                </li>
              ))}
            </ul>
          )}
          {doctors.length > 0 && branches.length > 0 && (
            <div className="flex flex-wrap gap-2 items-end border-t pt-4">
              <div>
                <label className="block text-xs text-muted-foreground mb-1">{t("labelDoctorOptional")}</label>
                <select
                  value={whForm.doctor_id ?? ""}
                  onChange={(e) => setWhForm((f) => ({ ...f, doctor_id: e.target.value || undefined }))}
                  className="rounded border px-2 py-1.5 text-sm w-44"
                >
                  <option value="">{t("allDoctors")}</option>
                  {doctors.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.full_name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs text-muted-foreground mb-1">{t("labelBranchOptional")}</label>
                <select
                  value={whForm.branch_id ?? ""}
                  onChange={(e) => setWhForm((f) => ({ ...f, branch_id: e.target.value || undefined }))}
                  className="rounded border px-2 py-1.5 text-sm w-40"
                >
                  <option value="">{t("allBranches")}</option>
                  {branches.map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs text-muted-foreground mb-1">{t("labelDay")}</label>
                <select
                  value={whForm.day_of_week}
                  onChange={(e) => setWhForm((f) => ({ ...f, day_of_week: Number(e.target.value) }))}
                  className="rounded border px-2 py-1.5 text-sm w-28"
                >
                  {weekdays.map((label, i) => (
                    <option key={i} value={i}>
                      {label}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs text-muted-foreground mb-1">{t("labelFrom")}</label>
                <input
                  type="time"
                  value={whForm.start_time.slice(0, 5)}
                  onChange={(e) => setWhForm((f) => ({ ...f, start_time: e.target.value + ":00" }))}
                  className="rounded border px-2 py-1.5 text-sm w-28"
                />
              </div>
              <div>
                <label className="block text-xs text-muted-foreground mb-1">{t("labelTo")}</label>
                <input
                  type="time"
                  value={whForm.end_time.slice(0, 5)}
                  onChange={(e) => setWhForm((f) => ({ ...f, end_time: e.target.value + ":00" }))}
                  className="rounded border px-2 py-1.5 text-sm w-28"
                />
              </div>
              <Button
                size="sm"
                disabled={saving === "wh" || !canMutate}
                onClick={async () => {
                  setSaving("wh");
                  setError("");
                  try {
                    await tenantApi.createWorkingHours("", {
                      doctor_id: whForm.doctor_id || null,
                      branch_id: whForm.branch_id || null,
                      day_of_week: whForm.day_of_week,
                      start_time: whForm.start_time.length === 5 ? whForm.start_time + ":00" : whForm.start_time,
                      end_time: whForm.end_time.length === 5 ? whForm.end_time + ":00" : whForm.end_time,
                    });
                    setWhForm({ doctor_id: "", branch_id: "", day_of_week: 0, start_time: "09:00", end_time: "18:00" });
                    invalidate();
                  } catch (e: unknown) {
                    setError((e as Error)?.message || t("error"));
                  } finally {
                    setSaving(null);
                  }
                }}
              >
                {saving === "wh" ? t("saving") : tc("add")}
              </Button>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
