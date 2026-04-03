"use client";

import { useState } from "react";
import { useUsers, useCreateUserMutation, useUpdateUserMutation } from "@/hooks/useUsers";
import { Button } from "@/components/ui/button";

const ROLE_LABELS: Record<string, string> = {
  owner: "Владелец",
  admin: "Админ",
  senior_admin: "Старший админ",
  doctor: "Врач",
};

const ASSIGNABLE_ROLES = ["admin", "senior_admin", "doctor"];

export function TeamTab() {
  const { data: users = [], isLoading } = useUsers();
  const createMutation = useCreateUserMutation();
  const updateMutation = useUpdateUserMutation();

  const [showForm, setShowForm] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState("admin");

  const handleInvite = async () => {
    if (!email.trim() || !password.trim()) return;
    try {
      await createMutation.mutateAsync({ email: email.trim(), password, role });
      setEmail("");
      setPassword("");
      setShowForm(false);
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : "Ошибка";
      alert(msg);
    }
  };

  const handleToggleActive = async (userId: string, currentActive: boolean) => {
    await updateMutation.mutateAsync({ userId, data: { is_active: !currentActive } });
  };

  const handleRoleChange = async (userId: string, newRole: string) => {
    await updateMutation.mutateAsync({ userId, data: { role: newRole } });
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-medium">Команда</h2>
        <Button size="sm" onClick={() => setShowForm(!showForm)}>
          {showForm ? "Отмена" : "Добавить пользователя"}
        </Button>
      </div>

      {showForm && (
        <div className="border rounded-lg p-4 space-y-3 bg-muted/30">
          <input
            type="email"
            placeholder="Email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="w-full rounded border border-input px-3 py-2 text-sm"
          />
          <input
            type="password"
            placeholder="Пароль"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full rounded border border-input px-3 py-2 text-sm"
          />
          <select
            value={role}
            onChange={(e) => setRole(e.target.value)}
            className="w-full rounded border border-input px-3 py-2 text-sm"
          >
            {ASSIGNABLE_ROLES.map((r) => (
              <option key={r} value={r}>{ROLE_LABELS[r] || r}</option>
            ))}
          </select>
          <Button onClick={handleInvite} disabled={createMutation.isPending}>
            {createMutation.isPending ? "Создание..." : "Создать"}
          </Button>
        </div>
      )}

      {isLoading ? (
        <p className="text-sm text-muted-foreground">Загрузка...</p>
      ) : users.length === 0 ? (
        <p className="text-sm text-muted-foreground">Нет пользователей</p>
      ) : (
        <div className="border rounded-lg overflow-hidden">
          <table className="w-full text-sm">
            <thead className="bg-muted/50">
              <tr>
                <th className="text-left px-4 py-2 font-medium">Email</th>
                <th className="text-left px-4 py-2 font-medium">Роль</th>
                <th className="text-left px-4 py-2 font-medium">Статус</th>
                <th className="text-right px-4 py-2 font-medium">Действия</th>
              </tr>
            </thead>
            <tbody>
              {users.map((u) => (
                <tr key={u.id} className="border-t">
                  <td className="px-4 py-2">{u.email}</td>
                  <td className="px-4 py-2">
                    {u.role === "owner" ? (
                      <span>{ROLE_LABELS[u.role]}</span>
                    ) : (
                      <select
                        value={u.role}
                        onChange={(e) => handleRoleChange(u.id, e.target.value)}
                        className="rounded border border-input px-2 py-1 text-xs"
                      >
                        {ASSIGNABLE_ROLES.map((r) => (
                          <option key={r} value={r}>{ROLE_LABELS[r] || r}</option>
                        ))}
                      </select>
                    )}
                  </td>
                  <td className="px-4 py-2">
                    <span className={`text-xs px-2 py-0.5 rounded ${u.is_active ? "bg-green-100 text-green-700" : "bg-red-100 text-red-700"}`}>
                      {u.is_active ? "Активен" : "Неактивен"}
                    </span>
                  </td>
                  <td className="px-4 py-2 text-right">
                    {u.role !== "owner" && (
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => handleToggleActive(u.id, u.is_active)}
                      >
                        {u.is_active ? "Деактивировать" : "Активировать"}
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
