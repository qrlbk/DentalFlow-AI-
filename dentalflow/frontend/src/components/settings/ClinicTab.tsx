"use client";

import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { tenantApi, type WorkingHoursCreatePayload } from "@/lib/api";
import { useClinics, useBranches, useDoctors, useServices, useServiceAvailability, useWorkingHours } from "@/hooks/useTenantData";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

export function ClinicTab() {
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

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ["tenant"] });
  };

  return (
    <div className="space-y-4">
      {error && <p className="text-sm text-destructive">{error}</p>}
      <Card>
        <CardHeader>
          <CardTitle>Клиники</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {clinics.length === 0 ? (
            <p className="text-muted-foreground text-sm">Нет клиник. Добавьте клинику.</p>
          ) : (
            <ul className="space-y-2 text-sm">
              {clinics.map((c) => (
                <li key={c.id}>{c.name} · {c.address || "—"}</li>
              ))}
            </ul>
          )}
          <div className="flex flex-wrap gap-2 items-end border-t pt-4">
            <div>
              <label className="block text-xs text-muted-foreground mb-1">Название</label>
              <input value={clinicForm.name} onChange={(e) => setClinicForm((f) => ({ ...f, name: e.target.value }))} className="rounded border px-2 py-1.5 text-sm w-48" placeholder="Клиника" />
            </div>
            <div>
              <label className="block text-xs text-muted-foreground mb-1">Адрес</label>
              <input value={clinicForm.address} onChange={(e) => setClinicForm((f) => ({ ...f, address: e.target.value }))} className="rounded border px-2 py-1.5 text-sm w-56" placeholder="Адрес" />
            </div>
            <Button size="sm" disabled={!clinicForm.name.trim() || saving === "clinic"} onClick={async () => {
              setSaving("clinic"); setError("");
              try {
                await tenantApi.createClinic("", { name: clinicForm.name.trim(), address: clinicForm.address.trim() || undefined });
                setClinicForm({ name: "", address: "" }); invalidate();
              } catch (e: unknown) { setError((e as Error)?.message || "Ошибка"); }
              finally { setSaving(null); }
            }}>{saving === "clinic" ? "…" : "Добавить клинику"}</Button>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Филиалы</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {branches.length === 0 ? (
            <p className="text-muted-foreground text-sm">Нет филиалов.</p>
          ) : (
            <ul className="space-y-2 text-sm">
              {branches.map((b) => (
                <li key={b.id}>{b.name} · {b.address || "—"}</li>
              ))}
            </ul>
          )}
          {clinics.length > 0 && (
            <div className="flex flex-wrap gap-2 items-end border-t pt-4">
              <div>
                <label className="block text-xs text-muted-foreground mb-1">Клиника</label>
                <select value={branchClinicId || clinics[0]?.id} onChange={(e) => setBranchClinicId(e.target.value)} className="rounded border px-2 py-1.5 text-sm w-48">
                  {clinics.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs text-muted-foreground mb-1">Название филиала</label>
                <input value={branchForm.name} onChange={(e) => setBranchForm((f) => ({ ...f, name: e.target.value }))} className="rounded border px-2 py-1.5 text-sm w-40" placeholder="Филиал" />
              </div>
              <div>
                <label className="block text-xs text-muted-foreground mb-1">Адрес</label>
                <input value={branchForm.address} onChange={(e) => setBranchForm((f) => ({ ...f, address: e.target.value }))} className="rounded border px-2 py-1.5 text-sm w-56" placeholder="Адрес" />
              </div>
              <Button size="sm" disabled={!branchForm.name.trim() || saving === "branch"} onClick={async () => {
                const cid = branchClinicId || clinics[0]?.id;
                if (!cid) return;
                setSaving("branch"); setError("");
                try {
                  await tenantApi.createBranch("", { clinic_id: cid, name: branchForm.name.trim(), address: branchForm.address.trim() || undefined, timezone: "UTC" });
                  setBranchForm({ name: "", address: "" }); invalidate();
                } catch (e: unknown) { setError((e as Error)?.message || "Ошибка"); }
                finally { setSaving(null); }
              }}>{saving === "branch" ? "…" : "Добавить филиал"}</Button>
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Врачи</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {doctors.length === 0 ? (
            <p className="text-muted-foreground text-sm">Нет врачей.</p>
          ) : (
            <ul className="space-y-2 text-sm">
              {doctors.map((d) => (
                <li key={d.id}>{d.full_name} · {d.specialization || "—"}</li>
              ))}
            </ul>
          )}
          {branches.length > 0 && (
            <div className="flex flex-wrap gap-2 items-end border-t pt-4">
              <div>
                <label className="block text-xs text-muted-foreground mb-1">ФИО</label>
                <input value={doctorForm.full_name} onChange={(e) => setDoctorForm((f) => ({ ...f, full_name: e.target.value }))} className="rounded border px-2 py-1.5 text-sm w-48" placeholder="Иванов И. И." />
              </div>
              <div>
                <label className="block text-xs text-muted-foreground mb-1">Специализация</label>
                <input value={doctorForm.specialization} onChange={(e) => setDoctorForm((f) => ({ ...f, specialization: e.target.value }))} className="rounded border px-2 py-1.5 text-sm w-40" placeholder="Терапевт" />
              </div>
              <div>
                <label className="block text-xs text-muted-foreground mb-1">Филиалы</label>
                <div className="flex flex-wrap gap-2 max-w-xs">
                  {branches.map((b) => (
                    <label key={b.id} className="flex items-center gap-1 text-sm">
                      <input type="checkbox" checked={doctorBranchIds.includes(b.id)} onChange={(e) => setDoctorBranchIds((prev) => (e.target.checked ? [...prev, b.id] : prev.filter((id) => id !== b.id)))} className="rounded" />
                      {b.name}
                    </label>
                  ))}
                </div>
              </div>
              <Button size="sm" disabled={!doctorForm.full_name.trim() || doctorBranchIds.length === 0 || saving === "doctor"} onClick={async () => {
                if (doctorBranchIds.length === 0) { setError("Выберите хотя бы один филиал"); return; }
                setSaving("doctor"); setError("");
                try {
                  await tenantApi.createDoctor("", { full_name: doctorForm.full_name.trim(), specialization: doctorForm.specialization.trim() || undefined, branch_ids: doctorBranchIds });
                  setDoctorForm({ full_name: "", specialization: "" }); setDoctorBranchIds([]); invalidate();
                } catch (e: unknown) { setError((e as Error)?.message || "Ошибка"); }
                finally { setSaving(null); }
              }}>{saving === "doctor" ? "…" : "Добавить врача"}</Button>
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Услуги</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {services.length === 0 ? (
            <p className="text-muted-foreground text-sm">Нет услуг.</p>
          ) : (
            <ul className="space-y-2 text-sm">
              {services.map((s) => (
                <li key={s.id}>{s.name} · {s.duration_minutes} мин{s.price != null ? ` · ${s.price} ₸` : ""}</li>
              ))}
            </ul>
          )}
          <div className="flex flex-wrap gap-2 items-end border-t pt-4">
            <div>
              <label className="block text-xs text-muted-foreground mb-1">Название</label>
              <input value={serviceForm.name} onChange={(e) => setServiceForm((f) => ({ ...f, name: e.target.value }))} className="rounded border px-2 py-1.5 text-sm w-48" placeholder="Консультация" />
            </div>
            <div>
              <label className="block text-xs text-muted-foreground mb-1">Длительность (мин)</label>
              <input type="number" min={5} value={serviceForm.duration_minutes} onChange={(e) => setServiceForm((f) => ({ ...f, duration_minutes: Number(e.target.value) || 30 }))} className="rounded border px-2 py-1.5 text-sm w-24" />
            </div>
            <div>
              <label className="block text-xs text-muted-foreground mb-1">Цена (₸)</label>
              <input value={serviceForm.price} onChange={(e) => setServiceForm((f) => ({ ...f, price: e.target.value }))} className="rounded border px-2 py-1.5 text-sm w-28" placeholder="0" />
            </div>
            <Button size="sm" disabled={!serviceForm.name.trim() || saving === "service" || serviceForm.duration_minutes < 1} onClick={async () => {
              const priceNum = serviceForm.price.trim() ? Number(serviceForm.price) : undefined;
              if (serviceForm.price.trim() && (Number.isNaN(priceNum) || (priceNum != null && priceNum < 0))) { setError("Цена ≥ 0"); return; }
              setSaving("service"); setError("");
              try {
                await tenantApi.createService("", {
                  name: serviceForm.name.trim(),
                  duration_minutes: Math.min(480, Math.max(1, serviceForm.duration_minutes)),
                  price: priceNum,
                });
                setServiceForm({ name: "", duration_minutes: 30, price: "" }); invalidate();
              } catch (e: unknown) { setError((e as Error)?.message || "Ошибка"); }
              finally { setSaving(null); }
            }}>{saving === "service" ? "…" : "Добавить услугу"}</Button>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Назначение услуг (врач + филиал)</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {serviceAvailability.length === 0 ? (
            <p className="text-muted-foreground text-sm">Нет назначений.</p>
          ) : (
            <ul className="space-y-2 text-sm">
              {serviceAvailability.map((a) => (
                <li key={`${a.service_id}-${a.doctor_id}-${a.branch_id}`} className="flex items-center gap-2">
                  <span>{services.find((s) => s.id === a.service_id)?.name ?? a.service_id.slice(0, 8)}</span>
                  <span>·</span>
                  <span>{doctors.find((d) => d.id === a.doctor_id)?.full_name ?? a.doctor_id.slice(0, 8)}</span>
                  <span>·</span>
                  <span>{branches.find((b) => b.id === a.branch_id)?.name ?? a.branch_id.slice(0, 8)}</span>
                  <Button variant="ghost" size="sm" className="text-destructive" disabled={saving === "avail-del"} onClick={async () => {
                    setSaving("avail-del"); setError("");
                    try {
                      await tenantApi.removeServiceAvailability("", a.service_id, a.doctor_id, a.branch_id);
                      invalidate();
                    } catch (e: unknown) { setError((e as Error)?.message || "Ошибка"); }
                    finally { setSaving(null); }
                  }}>Удалить</Button>
                </li>
              ))}
            </ul>
          )}
          {services.length > 0 && doctors.length > 0 && branches.length > 0 && (
            <div className="flex flex-wrap gap-2 items-end border-t pt-4">
              <div>
                <label className="block text-xs text-muted-foreground mb-1">Услуга</label>
                <select value={availForm.service_id} onChange={(e) => setAvailForm((f) => ({ ...f, service_id: e.target.value }))} className="rounded border px-2 py-1.5 text-sm w-40">
                  <option value="">—</option>
                  {services.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs text-muted-foreground mb-1">Врач</label>
                <select value={availForm.doctor_id} onChange={(e) => setAvailForm((f) => ({ ...f, doctor_id: e.target.value }))} className="rounded border px-2 py-1.5 text-sm w-44">
                  <option value="">—</option>
                  {doctors.map((d) => <option key={d.id} value={d.id}>{d.full_name}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs text-muted-foreground mb-1">Филиал</label>
                <select value={availForm.branch_id} onChange={(e) => setAvailForm((f) => ({ ...f, branch_id: e.target.value }))} className="rounded border px-2 py-1.5 text-sm w-40">
                  <option value="">—</option>
                  {branches.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
                </select>
              </div>
              <Button size="sm" disabled={!availForm.service_id || !availForm.doctor_id || !availForm.branch_id || saving === "avail"} onClick={async () => {
                if (!availForm.service_id || !availForm.doctor_id || !availForm.branch_id) return;
                setSaving("avail"); setError("");
                try {
                  await tenantApi.addServiceAvailability("", { service_id: availForm.service_id, doctor_id: availForm.doctor_id, branch_id: availForm.branch_id });
                  setAvailForm({ service_id: "", doctor_id: "", branch_id: "" }); invalidate();
                } catch (e: unknown) { setError((e as Error)?.message || "Ошибка"); }
                finally { setSaving(null); }
              }}>{saving === "avail" ? "…" : "Добавить"}</Button>
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Расписание работы (слоты для записи)</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="text-sm text-muted-foreground">
            Укажите часы работы по дням недели для врача и филиала. По этому расписанию система будет показывать доступные слоты при создании записи и в виджете.
          </p>
          {workingHours.length === 0 ? (
            <p className="text-muted-foreground text-sm">Нет расписания. Добавьте часы работы.</p>
          ) : (
            <ul className="space-y-2 text-sm">
              {workingHours.map((wh) => (
                <li key={wh.id} className="flex items-center gap-2 flex-wrap">
                  <span>{wh.doctor_id ? doctors.find((d) => d.id === wh.doctor_id)?.full_name ?? "Все врачи" : "Все врачи"}</span>
                  <span>·</span>
                  <span>{wh.branch_id ? branches.find((b) => b.id === wh.branch_id)?.name ?? "Все филиалы" : "Все филиалы"}</span>
                  <span>·</span>
                  <span>{["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"][wh.day_of_week]}</span>
                  <span>·</span>
                  <span>{wh.start_time.slice(0, 5)}–{wh.end_time.slice(0, 5)}</span>
                  <Button variant="ghost" size="sm" className="text-destructive" disabled={saving === "wh-del"} onClick={async () => {
                    setSaving("wh-del"); setError("");
                    try {
                      await tenantApi.deleteWorkingHours("", wh.id);
                      invalidate();
                    } catch (e: unknown) { setError((e as Error)?.message || "Ошибка"); }
                    finally { setSaving(null); }
                  }}>Удалить</Button>
                </li>
              ))}
            </ul>
          )}
          {doctors.length > 0 && branches.length > 0 && (
            <div className="flex flex-wrap gap-2 items-end border-t pt-4">
              <div>
                <label className="block text-xs text-muted-foreground mb-1">Врач (пусто = все)</label>
                <select value={whForm.doctor_id ?? ""} onChange={(e) => setWhForm((f) => ({ ...f, doctor_id: e.target.value || undefined }))} className="rounded border px-2 py-1.5 text-sm w-44">
                  <option value="">Все врачи</option>
                  {doctors.map((d) => <option key={d.id} value={d.id}>{d.full_name}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs text-muted-foreground mb-1">Филиал (пусто = все)</label>
                <select value={whForm.branch_id ?? ""} onChange={(e) => setWhForm((f) => ({ ...f, branch_id: e.target.value || undefined }))} className="rounded border px-2 py-1.5 text-sm w-40">
                  <option value="">Все филиалы</option>
                  {branches.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs text-muted-foreground mb-1">День</label>
                <select value={whForm.day_of_week} onChange={(e) => setWhForm((f) => ({ ...f, day_of_week: Number(e.target.value) }))} className="rounded border px-2 py-1.5 text-sm w-28">
                  {["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"].map((label, i) => (
                    <option key={i} value={i}>{label}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs text-muted-foreground mb-1">С</label>
                <input type="time" value={whForm.start_time.slice(0, 5)} onChange={(e) => setWhForm((f) => ({ ...f, start_time: e.target.value + ":00" }))} className="rounded border px-2 py-1.5 text-sm w-28" />
              </div>
              <div>
                <label className="block text-xs text-muted-foreground mb-1">До</label>
                <input type="time" value={whForm.end_time.slice(0, 5)} onChange={(e) => setWhForm((f) => ({ ...f, end_time: e.target.value + ":00" }))} className="rounded border px-2 py-1.5 text-sm w-28" />
              </div>
              <Button size="sm" disabled={saving === "wh"} onClick={async () => {
                setSaving("wh"); setError("");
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
                } catch (e: unknown) { setError((e as Error)?.message || "Ошибка"); }
                finally { setSaving(null); }
              }}>{saving === "wh" ? "…" : "Добавить"}</Button>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
