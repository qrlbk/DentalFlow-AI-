"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useAuthStore } from "@/stores/authStore";
import { tenantApi, aiApi, type TenantMeResponse, type ClinicResponse, type BranchResponse, type DoctorResponse, type ServiceResponse } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

type TabId = "clinic" | "ai" | "integrations";

export default function SettingsPage() {
  const token = useAuthStore((s) => s.accessToken);
  const [tab, setTab] = useState<TabId>("clinic");
  const [tenant, setTenant] = useState<TenantMeResponse | null>(null);
  const [clinics, setClinics] = useState<ClinicResponse[]>([]);
  const [branches, setBranches] = useState<BranchResponse[]>([]);
  const [doctors, setDoctors] = useState<DoctorResponse[]>([]);
  const [services, setServices] = useState<ServiceResponse[]>([]);
  const [branchForm, setBranchForm] = useState({ name: "", address: "" });
  const [branchClinicId, setBranchClinicId] = useState("");
  const [doctorForm, setDoctorForm] = useState({ full_name: "", specialization: "" });
  const [doctorBranchIds, setDoctorBranchIds] = useState<string[]>([]);
  const [serviceForm, setServiceForm] = useState({ name: "", duration_minutes: 30, price: "" });
  const [clinicForm, setClinicForm] = useState({ name: "", address: "" });
  const [serviceAvailability, setServiceAvailability] = useState<{ service_id: string; doctor_id: string; branch_id: string }[]>([]);
  const [availForm, setAvailForm] = useState({ service_id: "", doctor_id: "", branch_id: "" });
  const [saving, setSaving] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);
  const [chatMessages, setChatMessages] = useState<{ role: "user" | "assistant"; content: string }[]>([]);
  const [chatInput, setChatInput] = useState("");
  const [chatLoading, setChatLoading] = useState(false);
  const chatEndRef = useRef<HTMLDivElement>(null);

  const loadClinicData = useCallback(() => {
    if (!token) return;
    tenantApi.me(token).then(setTenant).catch(() => {});
    tenantApi.clinics(token).then((list) => {
      setClinics(list);
      setBranchClinicId((prev) => (list.length > 0 && (!prev || !list.some((c) => c.id === prev)) ? list[0].id : prev));
    }).catch(() => {});
    tenantApi.branches(token).then(setBranches).catch(() => []);
    tenantApi.doctors(token).then(setDoctors).catch(() => []);
    tenantApi.services(token).then(setServices).catch(() => []);
    tenantApi.serviceAvailability(token).then(setServiceAvailability).catch(() => []);
  }, [token]);

  useEffect(() => {
    loadClinicData();
  }, [loadClinicData]);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [chatMessages]);

  const widgetUrl =
    typeof window !== "undefined" && tenant
      ? `${window.location.origin}/widget/${tenant.slug}`
      : "";
  const embedCode = tenant
    ? `<iframe src="${widgetUrl}" width="400" height="600" frameborder="0" title="Чат"></iframe>`
    : "";

  const copyEmbed = () => {
    if (!embedCode) return;
    navigator.clipboard.writeText(embedCode);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const sendTestChat = useCallback(async () => {
    if (!token || !chatInput.trim() || chatLoading) return;
    const userMsg = chatInput.trim();
    setChatInput("");
    setChatMessages((prev) => [...prev, { role: "user", content: userMsg }]);
    setChatLoading(true);
    try {
      const nextHistory = [...chatMessages, { role: "user" as const, content: userMsg }];
      const res = await aiApi.chat(
        token,
        nextHistory.map((m) => ({ role: m.role, content: m.content }))
      );
      setChatMessages((prev) =>
        res.reply != null ? [...prev, { role: "assistant", content: res.reply }] : prev
      );
      if (res.reply == null) {
        setChatMessages((prev) => [...prev, { role: "assistant", content: "Ошибка: ИИ не ответил. Проверьте OPENAI_API_KEY в настройках бэкенда." }]);
      }
    } catch (e) {
      setChatMessages((prev) => [
        ...prev,
        { role: "assistant", content: "Ошибка: " + (e instanceof Error ? e.message : "не удалось отправить") },
      ]);
    } finally {
      setChatLoading(false);
    }
  }, [token, chatInput, chatLoading, chatMessages]);

  if (!token) {
    return (
      <div className="p-6">
        <p className="text-muted-foreground">Войдите в аккаунт.</p>
        <Link href="/login" className="text-primary underline mt-2 inline-block">Войти</Link>
      </div>
    );
  }

  const tabs: { id: TabId; label: string }[] = [
    { id: "clinic", label: "Клиника" },
    { id: "ai", label: "ИИ" },
    { id: "integrations", label: "Интеграции" },
  ];

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">Настройки</h1>

      <div className="flex gap-2 border-b">
        {tabs.map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setTab(t.id)}
            className={`px-4 py-2 text-sm font-medium border-b-2 -mb-px transition-colors ${
              tab === t.id ? "border-primary text-primary" : "border-transparent text-muted-foreground hover:text-foreground"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === "clinic" && (
        <div className="space-y-4">
          {error && <p className="text-sm text-destructive">{error}</p>}
          <Card>
            <CardHeader>
              <CardTitle>Клиники</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              {clinics.length === 0 ? (
                <p className="text-muted-foreground text-sm">Нет клиник. Добавьте клинику — затем можно добавлять филиалы.</p>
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
                  if (!token) return;
                  setSaving("clinic"); setError("");
                  try {
                    await tenantApi.createClinic(token, { name: clinicForm.name.trim(), address: clinicForm.address.trim() || undefined });
                    setClinicForm({ name: "", address: "" }); loadClinicData();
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
                <p className="text-muted-foreground text-sm">Нет филиалов. Сначала добавьте клинику, затем филиал.</p>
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
                    <select value={branchClinicId} onChange={(e) => setBranchClinicId(e.target.value)} className="rounded border px-2 py-1.5 text-sm w-48">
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
                  <Button size="sm" disabled={!branchForm.name.trim() || !branchClinicId || saving === "branch"} onClick={async () => {
                    if (!token || !branchClinicId) return;
                    setSaving("branch"); setError("");
                    try {
                      await tenantApi.createBranch(token, { clinic_id: branchClinicId, name: branchForm.name.trim(), address: branchForm.address.trim() || undefined, timezone: "UTC" });
                      setBranchForm({ name: "", address: "" }); loadClinicData();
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
                <p className="text-muted-foreground text-sm">Нет врачей. Добавьте врача — выберите филиалы.</p>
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
                          <input
                            type="checkbox"
                            checked={doctorBranchIds.includes(b.id)}
                            onChange={(e) => setDoctorBranchIds((prev) => (e.target.checked ? [...prev, b.id] : prev.filter((id) => id !== b.id)))}
                            className="rounded"
                          />
                          {b.name}
                        </label>
                      ))}
                    </div>
                  </div>
                  <Button size="sm" disabled={!doctorForm.full_name.trim() || doctorBranchIds.length === 0 || saving === "doctor"} onClick={async () => {
                    if (!token) return;
                    if (doctorBranchIds.length === 0) { setError("Выберите хотя бы один филиал"); return; }
                    setSaving("doctor"); setError("");
                    try {
                      await tenantApi.createDoctor(token, { full_name: doctorForm.full_name.trim(), specialization: doctorForm.specialization.trim() || undefined, branch_ids: doctorBranchIds });
                      setDoctorForm({ full_name: "", specialization: "" }); setDoctorBranchIds([]); loadClinicData();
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
                <p className="text-muted-foreground text-sm">Нет услуг. Добавьте услугу (название, длительность, цена).</p>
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
                <Button size="sm" disabled={!serviceForm.name.trim() || saving === "service" || serviceForm.duration_minutes < 1 || serviceForm.duration_minutes > 480} onClick={async () => {
                  if (!token) return;
                  const priceNum = serviceForm.price.trim() ? Number(serviceForm.price) : undefined;
                  if (serviceForm.price.trim() && (Number.isNaN(priceNum) || (priceNum != null && priceNum < 0))) { setError("Цена должна быть числом ≥ 0"); return; }
                  setSaving("service"); setError("");
                  try {
                    await tenantApi.createService(token, {
                      name: serviceForm.name.trim(),
                      duration_minutes: Math.min(480, Math.max(1, serviceForm.duration_minutes)),
                      price: priceNum,
                    });
                    setServiceForm({ name: "", duration_minutes: 30, price: "" }); loadClinicData();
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
              <p className="text-muted-foreground text-sm">Укажите, какие услуги доступны у какого врача в каком филиале. Без назначения запись на эту комбинацию невозможна.</p>
              {serviceAvailability.length === 0 ? (
                <p className="text-muted-foreground text-sm">Нет назначений. Добавьте связь «услуга — врач — филиал».</p>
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
                        if (!token) return;
                        setSaving("avail-del"); setError("");
                        try {
                          await tenantApi.removeServiceAvailability(token, a.service_id, a.doctor_id, a.branch_id);
                          loadClinicData();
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
                    if (!token || !availForm.service_id || !availForm.doctor_id || !availForm.branch_id) return;
                    setSaving("avail"); setError("");
                    try {
                      await tenantApi.addServiceAvailability(token, { service_id: availForm.service_id, doctor_id: availForm.doctor_id, branch_id: availForm.branch_id });
                      setAvailForm({ service_id: "", doctor_id: "", branch_id: "" }); loadClinicData();
                    } catch (e: unknown) { setError((e as Error)?.message || "Ошибка"); }
                    finally { setSaving(null); }
                  }}>{saving === "avail" ? "…" : "Добавить"}</Button>
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      )}

      {tab === "ai" && (
        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Настройки ИИ</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex items-center gap-2">
                <input type="checkbox" id="auto-reply" defaultChecked className="rounded" />
                <label htmlFor="auto-reply" className="text-sm">Автоответ при высокой уверенности</label>
              </div>
              <div>
                <label className="block text-sm font-medium mb-1">Порог уверенности (0–1)</label>
                <input type="number" min="0" max="1" step="0.1" defaultValue={0.7} className="rounded border px-2 py-1.5 text-sm w-24" />
              </div>
              <div>
                <label className="block text-sm font-medium mb-1">Тон общения</label>
                <select className="rounded border px-2 py-1.5 text-sm">
                  <option value="professional">Профессиональный</option>
                  <option value="friendly">Дружелюбный</option>
                  <option value="formal">Официальный</option>
                </select>
              </div>
              <p className="text-muted-foreground text-xs">Настройки ИИ применяются на сервере. Здесь только отображение.</p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Тестовый чат</CardTitle>
              <p className="text-sm text-muted-foreground font-normal">
                Проверьте, как отвечает ИИ: задайте вопрос о записи, услугах или режиме работы.
              </p>
            </CardHeader>
            <CardContent className="space-y-3">
              <div
                className="rounded-lg border bg-muted/30 min-h-[200px] max-h-[320px] overflow-y-auto p-3 space-y-2"
                style={{ scrollBehavior: "smooth" }}
              >
                {chatMessages.length === 0 && (
                  <p className="text-muted-foreground text-sm">Напишите сообщение ниже — ИИ ответит в том же стиле, что и в виджете.</p>
                )}
                {chatMessages.map((m, i) => (
                  <div
                    key={i}
                    className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}
                  >
                    <div
                      className={`max-w-[85%] rounded-lg px-3 py-2 text-sm ${
                        m.role === "user"
                          ? "bg-primary text-primary-foreground"
                          : "bg-muted border"
                      }`}
                    >
                      {m.content}
                    </div>
                  </div>
                ))}
                <div ref={chatEndRef} />
              </div>
              <div className="flex gap-2">
                <input
                  type="text"
                  placeholder="Например: Хочу записаться на чистку завтра"
                  className="flex-1 rounded-md border px-3 py-2 text-sm"
                  value={chatInput}
                  onChange={(e) => setChatInput(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && !e.shiftKey && sendTestChat()}
                  disabled={chatLoading}
                />
                <Button onClick={sendTestChat} disabled={chatLoading || !chatInput.trim()}>
                  {chatLoading ? "…" : "Отправить"}
                </Button>
              </div>
            </CardContent>
          </Card>
        </div>
      )}

      {tab === "integrations" && (
        <Card>
          <CardHeader>
            <CardTitle>Виджет для сайта</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <p className="text-sm text-muted-foreground">
              Вставьте виджет чата на свой сайт. Слаг вашей клиники: <strong>{tenant?.slug ?? "—"}</strong>
            </p>
            <div className="rounded bg-muted p-4 font-mono text-xs overflow-x-auto">
              <pre className="whitespace-pre-wrap break-all">{embedCode || "Загрузка…"}</pre>
            </div>
            <Button onClick={copyEmbed} disabled={!embedCode}>
              {copied ? "Скопировано!" : "Копировать код"}
            </Button>
            <p className="text-sm text-muted-foreground">
              URL виджета: <a href={widgetUrl} target="_blank" rel="noopener noreferrer" className="text-primary underline">{widgetUrl}</a>
            </p>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
