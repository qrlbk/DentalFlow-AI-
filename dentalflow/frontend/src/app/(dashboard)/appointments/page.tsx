"use client";

import { useEffect, useState, useCallback } from "react";
import Link from "next/link";
import { useAuthStore } from "@/stores/authStore";
import {
  appointmentsApi,
  clientsApi,
  tenantApi,
  type AppointmentResponse,
  type SlotResponse,
  type ClientResponse,
  type BranchResponse,
  type DoctorResponse,
  type ServiceResponse,
} from "@/lib/api";
type ServiceAvailabilityItem = { service_id: string; doctor_id: string; branch_id: string };
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export default function AppointmentsPage() {
  const token = useAuthStore((s) => s.accessToken);
  const [appointments, setAppointments] = useState<AppointmentResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [filterDoctor, setFilterDoctor] = useState("");
  const [filterBranch, setFilterBranch] = useState("");
  const [filterStatus, setFilterStatus] = useState("");
  const [filterFrom, setFilterFrom] = useState("");
  const [filterTo, setFilterTo] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [clients, setClients] = useState<ClientResponse[]>([]);
  const [branches, setBranches] = useState<BranchResponse[]>([]);
  const [doctors, setDoctors] = useState<DoctorResponse[]>([]);
  const [services, setServices] = useState<ServiceResponse[]>([]);
  const [newClientId, setNewClientId] = useState("");
  const [newDoctorId, setNewDoctorId] = useState("");
  const [newBranchId, setNewBranchId] = useState("");
  const [newServiceId, setNewServiceId] = useState("");
  const [slots, setSlots] = useState<SlotResponse[]>([]);
  const [selectedSlot, setSelectedSlot] = useState<SlotResponse | null>(null);
  const [slotFromDate, setSlotFromDate] = useState("");
  const [serviceAvailability, setServiceAvailability] = useState<ServiceAvailabilityItem[]>([]);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadAppointments = useCallback(async () => {
    if (!token) return;
    try {
      const list = await appointmentsApi.list(token, {
        doctor_id: filterDoctor || undefined,
        branch_id: filterBranch || undefined,
        status: filterStatus || undefined,
        from_date: filterFrom || undefined,
        to_date: filterTo || undefined,
        size: 100,
      });
      setAppointments(list);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка загрузки");
    } finally {
      setLoading(false);
    }
  }, [token, filterDoctor, filterBranch, filterStatus, filterFrom, filterTo]);

  useEffect(() => {
    loadAppointments();
  }, [loadAppointments]);

  useEffect(() => {
    if (!token) return;
    tenantApi.branches(token).then(setBranches).catch(() => {});
    tenantApi.doctors(token).then(setDoctors).catch(() => {});
    tenantApi.services(token).then(setServices).catch(() => {});
    tenantApi.serviceAvailability(token).then(setServiceAvailability).catch(() => []);
  }, [token]);

  useEffect(() => {
    setSelectedSlot(null);
  }, [newDoctorId, newBranchId, newServiceId]);

  const availableServiceIds = newDoctorId && newBranchId
    ? new Set(serviceAvailability.filter((a) => a.doctor_id === newDoctorId && a.branch_id === newBranchId).map((a) => a.service_id))
    : null;
  useEffect(() => {
    if (availableServiceIds != null && newServiceId && !availableServiceIds.has(newServiceId)) setNewServiceId("");
  }, [availableServiceIds, newServiceId]);

  const openModal = useCallback(() => {
    setModalOpen(true);
    setError(null);
    setSelectedSlot(null);
    setSlots([]);
    if (token) {
      clientsApi.list(token, { size: 200 }).then((r) => setClients(r.items)).catch(() => {});
    }
  }, [token]);

  const loadSlots = useCallback(() => {
    if (!token || !newDoctorId || !newBranchId || !newServiceId) return;
    const from = slotFromDate ? `${slotFromDate}T00:00:00` : undefined;
    const to = slotFromDate
      ? new Date(new Date(slotFromDate).getTime() + 7 * 24 * 60 * 60 * 1000).toISOString().slice(0, 10) + "T23:59:59"
      : undefined;
    appointmentsApi
      .slots(token, { doctor_id: newDoctorId, branch_id: newBranchId, service_id: newServiceId, from_date: from, to_date: to })
      .then(setSlots)
      .catch(() => setSlots([]));
  }, [token, newDoctorId, newBranchId, newServiceId, slotFromDate]);

  useEffect(() => {
    loadSlots();
  }, [loadSlots]);

  const handleCreate = async () => {
    if (!token || !selectedSlot || !newClientId || !newDoctorId || !newBranchId || !newServiceId) {
      setError("Укажите клиента, врача, филиал, услугу и выберите слот.");
      return;
    }
    setCreating(true);
    setError(null);
    try {
      await appointmentsApi.create(token, {
        client_id: newClientId,
        doctor_id: newDoctorId,
        branch_id: newBranchId,
        service_id: newServiceId,
        start_at: selectedSlot.start_at,
      });
      setModalOpen(false);
      loadAppointments();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка создания");
    } finally {
      setCreating(false);
    }
  };

  const handleCancel = async (id: string) => {
    if (!token) return;
    if (!confirm("Отменить эту запись?")) return;
    try {
      await appointmentsApi.cancel(token, id);
      loadAppointments();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка отмены");
    }
  };

  if (!token) {
    return (
      <div className="p-6">
        <p className="text-muted-foreground">Войдите в аккаунт.</p>
        <Link href="/login" className="text-primary underline mt-2 inline-block">Войти</Link>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Записи</h1>
        <Button onClick={openModal}>Новая запись</Button>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Фильтры</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex flex-wrap gap-4 items-end">
            <label className="flex flex-col gap-1">
              <span className="text-sm text-muted-foreground">Врач</span>
              <select
                value={filterDoctor}
                onChange={(e) => setFilterDoctor(e.target.value)}
                className="rounded border px-2 py-1.5 text-sm min-w-[140px]"
              >
                <option value="">Все</option>
                {doctors.map((d) => (
                  <option key={d.id} value={d.id}>{d.full_name}</option>
                ))}
              </select>
            </label>
            <label className="flex flex-col gap-1">
              <span className="text-sm text-muted-foreground">Филиал</span>
              <select
                value={filterBranch}
                onChange={(e) => setFilterBranch(e.target.value)}
                className="rounded border px-2 py-1.5 text-sm min-w-[140px]"
              >
                <option value="">All</option>
                {branches.map((b) => (
                  <option key={b.id} value={b.id}>{b.name}</option>
                ))}
              </select>
            </label>
            <label className="flex flex-col gap-1">
              <span className="text-sm text-muted-foreground">Статус</span>
              <select
                value={filterStatus}
                onChange={(e) => setFilterStatus(e.target.value)}
                className="rounded border px-2 py-1.5 text-sm min-w-[140px]"
              >
                <option value="">All</option>
                <option value="pending_confirmation">Ожидает</option>
                <option value="confirmed">Подтверждена</option>
                <option value="cancelled">Отменена</option>
                <option value="completed">Выполнена</option>
              </select>
            </label>
            <label className="flex flex-col gap-1">
              <span className="text-sm text-muted-foreground">Дата с</span>
              <input
                type="date"
                value={filterFrom}
                onChange={(e) => setFilterFrom(e.target.value)}
                className="rounded border px-2 py-1.5 text-sm"
              />
            </label>
            <label className="flex flex-col gap-1">
              <span className="text-sm text-muted-foreground">Дата по</span>
              <input
                type="date"
                value={filterTo}
                onChange={(e) => setFilterTo(e.target.value)}
                className="rounded border px-2 py-1.5 text-sm"
              />
            </label>
          </div>
        </CardContent>
      </Card>

      {error && <p className="text-destructive text-sm">{error}</p>}

      <Card>
        <CardHeader>
          <CardTitle>Список</CardTitle>
        </CardHeader>
        <CardContent>
          {loading ? (
            <p className="text-muted-foreground">Загрузка…</p>
          ) : appointments.length === 0 ? (
            <p className="text-muted-foreground">Нет записей</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b">
                    <th className="text-left py-2 px-2">Начало</th>
                    <th className="text-left py-2 px-2">Конец</th>
                    <th className="text-left py-2 px-2">Клиент</th>
                    <th className="text-left py-2 px-2">Врач</th>
                    <th className="text-left py-2 px-2">Филиал</th>
                    <th className="text-left py-2 px-2">Статус</th>
                    <th className="text-left py-2 px-2">Действия</th>
                  </tr>
                </thead>
                <tbody>
                  {appointments.map((a) => (
                    <tr key={a.id} className="border-b">
                      <td className="py-2 px-2">{new Date(a.start_at).toLocaleString("ru-RU")}</td>
                      <td className="py-2 px-2">{new Date(a.end_at).toLocaleString("ru-RU")}</td>
                      <td className="py-2 px-2">{a.client_id.slice(0, 8)}</td>
                      <td className="py-2 px-2">{doctors.find((d) => d.id === a.doctor_id)?.full_name ?? a.doctor_id.slice(0, 8)}</td>
                      <td className="py-2 px-2">{branches.find((b) => b.id === a.branch_id)?.name ?? a.branch_id.slice(0, 8)}</td>
                      <td className="py-2 px-2">{a.status === "pending_confirmation" ? "Ожидает" : a.status === "confirmed" ? "Подтверждена" : a.status === "cancelled" ? "Отменена" : a.status === "completed" ? "Выполнена" : a.status === "no_show" ? "Неявка" : a.status}</td>
                      <td className="py-2 px-2">
                        {a.status !== "cancelled" && (
                          <Button variant="outline" size="sm" onClick={() => handleCancel(a.id)}>
                            Отменить
                          </Button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>

      {modalOpen && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <Card className="w-full max-w-lg max-h-[90vh] overflow-y-auto">
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle>Новая запись</CardTitle>
              <Button variant="ghost" size="sm" onClick={() => setModalOpen(false)}>×</Button>
            </CardHeader>
            <CardContent className="space-y-4">
              {error && <p className="text-destructive text-sm">{error}</p>}
              <div>
                <label className="block text-sm font-medium mb-1">Клиент</label>
                <select
                  value={newClientId}
                  onChange={(e) => setNewClientId(e.target.value)}
                  className="w-full rounded border px-3 py-2 text-sm"
                >
                  <option value="">Выберите клиента</option>
                  {clients.map((c) => (
                    <option key={c.id} value={c.id}>{c.full_name || c.email || c.phone || c.id.slice(0, 8)}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium mb-1">Услуга</label>
                <select
                  value={newServiceId}
                  onChange={(e) => setNewServiceId(e.target.value)}
                  className="w-full rounded border px-3 py-2 text-sm"
                >
                  <option value="">Выберите услугу</option>
                  {(availableServiceIds != null ? services.filter((s) => availableServiceIds.has(s.id)) : services).map((s) => (
                    <option key={s.id} value={s.id}>{s.name} ({s.duration_minutes} мин)</option>
                  ))}
                </select>
                {availableServiceIds != null && availableServiceIds.size === 0 && (
                  <p className="text-muted-foreground text-xs mt-1">Нет назначенных услуг для этого врача и филиала. Добавьте в Настройки → Клиника → Назначение услуг.</p>
                )}
              </div>
              <div>
                <label className="block text-sm font-medium mb-1">Врач</label>
                <select
                  value={newDoctorId}
                  onChange={(e) => setNewDoctorId(e.target.value)}
                  className="w-full rounded border px-3 py-2 text-sm"
                >
                  <option value="">Выберите врача</option>
                  {doctors.map((d) => (
                    <option key={d.id} value={d.id}>{d.full_name}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium mb-1">Филиал</label>
                <select
                  value={newBranchId}
                  onChange={(e) => setNewBranchId(e.target.value)}
                  className="w-full rounded border px-3 py-2 text-sm"
                >
                  <option value="">Выберите филиал</option>
                  {branches.map((b) => (
                    <option key={b.id} value={b.id}>{b.name}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium mb-1">Дата (для слотов)</label>
                <input
                  type="date"
                  value={slotFromDate}
                  onChange={(e) => setSlotFromDate(e.target.value)}
                  className="w-full rounded border px-3 py-2 text-sm"
                />
              </div>
              {newDoctorId && newBranchId && newServiceId && (
                <div>
                  <label className="block text-sm font-medium mb-1">Доступные слоты</label>
                  <div className="border rounded p-2 max-h-40 overflow-y-auto flex flex-wrap gap-2">
                    {slots.length === 0 ? (
                      <p className="text-muted-foreground text-sm">Выберите врача, филиал, услугу и дату — слоты подгрузятся здесь.</p>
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
                          {new Date(slot.start_at).toLocaleString("ru-RU", { dateStyle: "short", timeStyle: "short" })}
                        </button>
                      ))
                    )}
                  </div>
                </div>
              )}
              <div className="flex gap-2 pt-2">
                <Button onClick={handleCreate} disabled={creating || !selectedSlot}>
                  Создать
                </Button>
                <Button variant="outline" onClick={() => setModalOpen(false)}>Закрыть</Button>
              </div>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
