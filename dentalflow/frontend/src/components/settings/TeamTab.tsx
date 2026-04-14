"use client";

import { useMemo, useState } from "react";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import { useUsers, useCreateUserMutation, useUpdateUserMutation } from "@/hooks/useUsers";
import { useBranches } from "@/hooks/useTenantData";
import { useMe } from "@/hooks/useMe";
import { canMutateTeam } from "@/lib/permissions";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";

const ASSIGNABLE_ROLES = ["admin", "senior_admin", "doctor"] as const;
const MIN_PASSWORD_LEN = 6;
const MAX_PASSWORD_BYTES = 72;

function passwordByteLengthOk(value: string): boolean {
  return new TextEncoder().encode(value).length <= MAX_PASSWORD_BYTES;
}

export function TeamTab() {
  const t = useTranslations("team");
  const tc = useTranslations("common");
  const { data: me } = useMe();
  const role = me?.role ?? null;
  const canMutate = canMutateTeam(role);

  const { data: users = [], isLoading, isError, error } = useUsers();
  const { data: branches = [] } = useBranches();
  const createMutation = useCreateUserMutation();
  const updateMutation = useUpdateUserMutation();

  const branchById = useMemo(() => {
    const m = new Map<string, string>();
    for (const b of branches) m.set(b.id, b.name);
    return m;
  }, [branches]);

  const roleLabels = useMemo(
    () => ({
      owner: t("owner"),
      admin: t("admin"),
      senior_admin: t("senior_admin"),
      doctor: t("doctor"),
    }),
    [t]
  );

  const [showForm, setShowForm] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [rolePick, setRolePick] = useState("admin");
  const [branchId, setBranchId] = useState("");

  const handleInvite = async () => {
    if (!email.trim() || !password.trim()) return;
    if (password.length < MIN_PASSWORD_LEN) {
      toast.error(t("passwordTooShort", { min: MIN_PASSWORD_LEN }));
      return;
    }
    if (!passwordByteLengthOk(password)) {
      toast.error(t("passwordTooLongBytes"));
      return;
    }
    try {
      await createMutation.mutateAsync({
        email: email.trim(),
        password,
        role: rolePick,
        ...(branchId ? { branch_id: branchId } : {}),
      });
      toast.success(t("toastCreated"));
      setEmail("");
      setPassword("");
      setBranchId("");
      setShowForm(false);
    } catch (e: unknown) {
      toast.error(e instanceof Error ? e.message : t("error"));
    }
  };

  const handleToggleActive = async (userId: string, currentActive: boolean) => {
    try {
      await updateMutation.mutateAsync({ userId, data: { is_active: !currentActive } });
      toast.success(t("toastUpdated"));
    } catch (e: unknown) {
      toast.error(e instanceof Error ? e.message : t("error"));
    }
  };

  const handleRoleChange = async (userId: string, newRole: string) => {
    try {
      await updateMutation.mutateAsync({ userId, data: { role: newRole } });
      toast.success(t("toastRoleUpdated"));
    } catch (e: unknown) {
      toast.error(e instanceof Error ? e.message : t("error"));
    }
  };

  const handleBranchChange = async (userId: string, value: string) => {
    try {
      await updateMutation.mutateAsync({
        userId,
        data: { branch_id: value === "" ? null : value },
      });
      toast.success(t("toastBranchUpdated"));
    } catch (e: unknown) {
      toast.error(e instanceof Error ? e.message : t("error"));
    }
  };

  return (
    <div className="space-y-4">
      {!canMutate && (
        <p className="text-sm text-muted-foreground rounded-md border bg-muted/30 px-3 py-2">{t("readOnlyHint")}</p>
      )}

      <Card>
        <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
          <CardTitle className="text-lg font-medium">{t("sectionTitle")}</CardTitle>
          {canMutate && (
            <Button size="sm" type="button" onClick={() => setShowForm(!showForm)}>
              {showForm ? t("cancel") : t("addUser")}
            </Button>
          )}
        </CardHeader>
        <CardContent className="space-y-4">
          {canMutate && showForm && (
            <div className="rounded-lg border bg-muted/30 p-4 space-y-4">
              <p className="text-xs text-muted-foreground">{t("emailGlobalHint")}</p>
              <div className="space-y-1.5">
                <Label htmlFor="team-email">{t("thEmail")}</Label>
                <Input
                  id="team-email"
                  type="email"
                  autoComplete="off"
                  placeholder={t("thEmail")}
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="team-password">{t("password")}</Label>
                <Input
                  id="team-password"
                  type="password"
                  autoComplete="new-password"
                  placeholder={t("password")}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
                <p className="text-xs text-muted-foreground">{t("passwordHelp", { min: MIN_PASSWORD_LEN })}</p>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="team-role">{t("thRole")}</Label>
                <Select id="team-role" value={rolePick} onChange={(e) => setRolePick(e.target.value)}>
                  {ASSIGNABLE_ROLES.map((r) => (
                    <option key={r} value={r}>
                      {roleLabels[r] || r}
                    </option>
                  ))}
                </Select>
              </div>
              {branches.length > 0 && (
                <div className="space-y-1.5">
                  <Label htmlFor="team-branch">{t("thBranch")}</Label>
                  <Select id="team-branch" value={branchId} onChange={(e) => setBranchId(e.target.value)}>
                    <option value="">{t("branchNone")}</option>
                    {branches.map((b) => (
                      <option key={b.id} value={b.id}>
                        {b.name}
                      </option>
                    ))}
                  </Select>
                </div>
              )}
              <Button type="button" onClick={handleInvite} disabled={createMutation.isPending}>
                {createMutation.isPending ? t("creating") : t("create")}
              </Button>
            </div>
          )}

          {isLoading ? (
            <p className="text-sm text-muted-foreground">{t("loading")}</p>
          ) : isError ? (
            <p className="text-sm text-destructive">{error instanceof Error ? error.message : t("listLoadError")}</p>
          ) : users.length === 0 ? (
            <p className="text-sm text-muted-foreground">{t("noUsers")}</p>
          ) : (
            <div className="border rounded-lg overflow-hidden">
              <table className="w-full text-sm">
                <thead className="bg-muted/50">
                  <tr>
                    <th className="text-left px-4 py-2 font-medium">{t("thEmail")}</th>
                    <th className="text-left px-4 py-2 font-medium">{t("thRole")}</th>
                    <th className="text-left px-4 py-2 font-medium">{t("thBranch")}</th>
                    <th className="text-left px-4 py-2 font-medium">{t("thStatus")}</th>
                    <th className="text-right px-4 py-2 font-medium">{t("thActions")}</th>
                  </tr>
                </thead>
                <tbody>
                  {users.map((u) => (
                    <tr key={u.id} className="border-t">
                      <td className="px-4 py-2">{u.email}</td>
                      <td className="px-4 py-2">
                        {u.role === "owner" ? (
                          <span>{roleLabels[u.role as keyof typeof roleLabels] ?? u.role}</span>
                        ) : canMutate ? (
                          <Select
                            aria-label={t("thRole")}
                            value={u.role}
                            onChange={(e) => handleRoleChange(u.id, e.target.value)}
                            disabled={updateMutation.isPending}
                          >
                            {ASSIGNABLE_ROLES.map((r) => (
                              <option key={r} value={r}>
                                {roleLabels[r] || r}
                              </option>
                            ))}
                          </Select>
                        ) : (
                          <span>{roleLabels[u.role as keyof typeof roleLabels] ?? u.role}</span>
                        )}
                      </td>
                      <td className="px-4 py-2">
                        {u.role === "owner" ? (
                          <span className="text-muted-foreground">{tc("dash")}</span>
                        ) : canMutate && branches.length > 0 ? (
                          <Select
                            aria-label={t("thBranch")}
                            value={u.branch_id ?? ""}
                            onChange={(e) => handleBranchChange(u.id, e.target.value)}
                            disabled={updateMutation.isPending}
                          >
                            <option value="">{t("branchNone")}</option>
                            {branches.map((b) => (
                              <option key={b.id} value={b.id}>
                                {b.name}
                              </option>
                            ))}
                          </Select>
                        ) : (
                          <span className="text-muted-foreground">
                            {u.branch_id ? branchById.get(u.branch_id) ?? u.branch_id : tc("dash")}
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-2">
                        <span
                          className={`text-xs px-2 py-0.5 rounded ${
                            u.is_active ? "bg-green-100 text-green-700 dark:bg-green-900/40 dark:text-green-300" : "bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300"
                          }`}
                        >
                          {u.is_active ? t("active") : t("inactive")}
                        </span>
                      </td>
                      <td className="px-4 py-2 text-right">
                        {canMutate && u.role !== "owner" && (
                          <Button
                            variant="ghost"
                            size="sm"
                            type="button"
                            onClick={() => handleToggleActive(u.id, u.is_active)}
                            disabled={updateMutation.isPending}
                          >
                            {u.is_active ? t("deactivate") : t("activate")}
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
    </div>
  );
}
