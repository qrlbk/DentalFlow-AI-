"use client";

import { useEffect, useState, useCallback } from "react";
import Link from "next/link";
import { useAuthStore } from "@/stores/authStore";
import {
  clientsApi,
  conversationsApi,
  appointmentsApi,
  tenantApi,
  type ClientResponse,
  type ConversationResponse,
  type AppointmentResponse,
} from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

export default function ClientsPage() {
  const token = useAuthStore((s) => s.accessToken);
  const [clients, setClients] = useState<ClientResponse[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [selectedClient, setSelectedClient] = useState<ClientResponse | null>(null);
  const [clientConversations, setClientConversations] = useState<ConversationResponse[]>([]);
  const [clientAppointments, setClientAppointments] = useState<AppointmentResponse[]>([]);
  const [doctors, setDoctors] = useState<{ id: string; full_name: string }[]>([]);
  const [branches, setBranches] = useState<{ id: string; name: string }[]>([]);

  const pageSize = 20;

  const loadClients = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    try {
      const res = await clientsApi.list(token, { search: search || undefined, page, size: pageSize });
      setClients(res.items);
      setTotal(res.total);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  }, [token, search, page]);

  useEffect(() => {
    loadClients();
  }, [loadClients]);

  useEffect(() => {
    if (!token) return;
    tenantApi.doctors(token).then((d) => setDoctors(d)).catch(() => {});
    tenantApi.branches(token).then((b) => setBranches(b)).catch(() => {});
  }, [token]);

  useEffect(() => {
    if (!token || !selectedClient) {
      setClientConversations([]);
      setClientAppointments([]);
      return;
    }
    conversationsApi.list(token, { client_id: selectedClient.id, size: 50 }).then(setClientConversations).catch(() => []);
    appointmentsApi.list(token, { client_id: selectedClient.id, size: 50 }).then(setClientAppointments).catch(() => []);
  }, [token, selectedClient?.id]);

  if (!token) {
    return (
      <div className="p-6">
        <p className="text-muted-foreground">Войдите в аккаунт.</p>
        <Link href="/login" className="text-primary underline mt-2 inline-block">Войти</Link>
      </div>
    );
  }

  const totalPages = Math.ceil(total / pageSize) || 1;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">Клиенты</h1>

      <Card>
        <CardHeader>
          <CardTitle>Список клиентов</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex gap-4 mb-4">
            <input
              type="text"
              placeholder="Поиск по имени, телефону, email..."
              value={search}
              onChange={(e) => { setSearch(e.target.value); setPage(1); }}
              className="flex-1 rounded border border-input px-3 py-2 text-sm"
            />
          </div>
          {loading ? (
            <p className="text-muted-foreground">Загрузка…</p>
          ) : clients.length === 0 ? (
            <p className="text-muted-foreground">Нет клиентов</p>
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b">
                      <th className="text-left py-2 px-2">Имя</th>
                      <th className="text-left py-2 px-2">Телефон</th>
                      <th className="text-left py-2 px-2">Email</th>
                      <th className="text-left py-2 px-2">Статус</th>
                      <th className="text-left py-2 px-2"></th>
                    </tr>
                  </thead>
                  <tbody>
                    {clients.map((c) => (
                      <tr key={c.id} className="border-b">
                        <td className="py-2 px-2">{c.full_name || "—"}</td>
                        <td className="py-2 px-2">{c.phone || "—"}</td>
                        <td className="py-2 px-2">{c.email || "—"}</td>
                        <td className="py-2 px-2">{c.status === "lead" ? "Лид" : c.status === "patient" ? "Пациент" : c.status === "inactive" ? "Неактивен" : c.status}</td>
                        <td className="py-2 px-2">
                          <Button variant="outline" size="sm" onClick={() => setSelectedClient(c)}>
                            Открыть
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="flex items-center justify-between mt-4">
                <p className="text-sm text-muted-foreground">
                  Стр. {page} из {totalPages} (всего {total})
                </p>
                <div className="flex gap-2">
                  <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
                    Назад
                  </Button>
                  <Button variant="outline" size="sm" disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)}>
                    Вперёд
                  </Button>
                </div>
              </div>
            </>
          )}
        </CardContent>
      </Card>

      {selectedClient && (
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>Клиент: {selectedClient.full_name || selectedClient.email || selectedClient.phone || selectedClient.id.slice(0, 8)}</CardTitle>
            <Button variant="ghost" size="sm" onClick={() => setSelectedClient(null)}>×</Button>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-2 gap-2 text-sm">
              <p><span className="text-muted-foreground">Телефон:</span> {selectedClient.phone || "—"}</p>
              <p><span className="text-muted-foreground">Email:</span> {selectedClient.email || "—"}</p>
              <p><span className="text-muted-foreground">Статус:</span> {selectedClient.status}</p>
            </div>
            <div>
              <h4 className="font-medium mb-2">Диалоги</h4>
              {clientConversations.length === 0 ? (
                <p className="text-muted-foreground text-sm">Нет диалогов</p>
              ) : (
                <ul className="space-y-1 text-sm">
                  {clientConversations.map((conv) => (
                    <li key={conv.id}>
                      <Link href={`/inbox`} className="text-primary hover:underline">
                        {conv.channel} · {conv.status} · {conv.id.slice(0, 8)}
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </div>
            <div>
              <h4 className="font-medium mb-2">Записи</h4>
              {clientAppointments.length === 0 ? (
                <p className="text-muted-foreground text-sm">Нет записей</p>
              ) : (
                <ul className="space-y-1 text-sm">
                  {clientAppointments.map((a) => (
                    <li key={a.id}>
                      {new Date(a.start_at).toLocaleString("ru-RU")} · {a.status === "pending_confirmation" ? "Ожидает" : a.status === "confirmed" ? "Подтверждена" : a.status === "cancelled" ? "Отменена" : a.status === "completed" ? "Выполнена" : a.status === "no_show" ? "Неявка" : a.status} · {doctors.find((d) => d.id === a.doctor_id)?.full_name ?? "—"} · {branches.find((b) => b.id === a.branch_id)?.name ?? "—"}
                    </li>
                  ))}
                </ul>
              )}
            </div>
            <Link href={`/appointments?new=1&client=${selectedClient.id}`}>
              <Button variant="outline" size="sm">Записать на приём</Button>
            </Link>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
