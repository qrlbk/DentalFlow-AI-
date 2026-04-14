"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { useQueryClient } from "@tanstack/react-query";
import { tenantApi, type ScenarioStepCreate } from "@/lib/api";
import { useScenarios, useServices } from "@/hooks/useTenantData";
import { useMe } from "@/hooks/useMe";
import { canWriteClinicSettings } from "@/lib/permissions";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

export function ScenariosTab() {
  const t = useTranslations("scenarios");
  const queryClient = useQueryClient();
  const [error, setError] = useState("");
  const [saving, setSaving] = useState<string | null>(null);
  const [scenarioForm, setScenarioForm] = useState({ name: "", sort_order: 0 });
  const [scenarioSteps, setScenarioSteps] = useState<ScenarioStepCreate[]>([]);
  const [editingScenarioId, setEditingScenarioId] = useState<string | null>(null);

  const { data: scenarios = [] } = useScenarios();
  const { data: services = [] } = useServices();
  const { data: me } = useMe();
  const canMutate = canWriteClinicSettings(me?.role);

  const invalidate = () => queryClient.invalidateQueries({ queryKey: ["tenant"] });

  return (
    <div className="space-y-4">
      {error && <p className="text-sm text-destructive">{error}</p>}
      <Card>
        <CardHeader>
          <CardTitle>{t("cardTitle")}</CardTitle>
          <p className="text-sm text-muted-foreground font-normal">{t("subtitle")}</p>
        </CardHeader>
        <CardContent className="space-y-4">
          {scenarios.length === 0 && !editingScenarioId ? (
            <p className="text-muted-foreground text-sm">{t("empty")}</p>
          ) : (
            <ul className="space-y-2 text-sm">
              {scenarios.map((sc) => (
                <li key={sc.id} className="flex items-center gap-2 flex-wrap">
                  <span className="font-medium">{sc.name}</span>
                  <span className="text-muted-foreground">
                    (
                    {sc.steps
                      .map((st) => services.find((s) => s.id === st.service_id)?.name ?? st.service_id.slice(0, 8))
                      .join(" → ")}
                    )
                  </span>
                  <Button
                    variant="ghost"
                    size="sm"
                    disabled={!canMutate || saving === "scenario"}
                    onClick={() => {
                      setEditingScenarioId(sc.id);
                      setScenarioForm({ name: sc.name, sort_order: sc.sort_order });
                      setScenarioSteps(sc.steps.map((st) => ({ service_id: st.service_id, step_order: st.step_order })));
                    }}
                  >
                    {t("edit")}
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    className="text-destructive"
                    disabled={!canMutate || saving === "scenario-del"}
                    onClick={async () => {
                      setSaving("scenario-del");
                      setError("");
                      try {
                        await tenantApi.deleteScenario("", sc.id);
                        invalidate();
                      } catch (e: unknown) {
                        setError((e as Error)?.message || t("error"));
                      } finally {
                        setSaving(null);
                      }
                    }}
                  >
                    {t("remove")}
                  </Button>
                </li>
              ))}
            </ul>
          )}
          <div className="border-t pt-4 space-y-3">
            <div className="flex flex-wrap gap-2 items-end">
              <div>
                <label className="block text-xs text-muted-foreground mb-1">{t("scenarioName")}</label>
                <input
                  value={scenarioForm.name}
                  onChange={(e) => setScenarioForm((f) => ({ ...f, name: e.target.value }))}
                  className="rounded border px-2 py-1.5 text-sm w-48"
                  placeholder={t("namePh")}
                  disabled={!canMutate}
                />
              </div>
              <div>
                <label className="block text-xs text-muted-foreground mb-1">{t("order")}</label>
                <input
                  type="number"
                  min={0}
                  value={scenarioForm.sort_order}
                  onChange={(e) => setScenarioForm((f) => ({ ...f, sort_order: Number(e.target.value) || 0 }))}
                  className="rounded border px-2 py-1.5 text-sm w-20"
                  disabled={!canMutate}
                />
              </div>
            </div>
            <div>
              <label className="block text-xs text-muted-foreground mb-1">{t("steps")}</label>
              <div className="space-y-2">
                {scenarioSteps.map((st, idx) => (
                  <div key={idx} className="flex gap-2 items-center">
                    <span className="text-sm text-muted-foreground w-6">{idx + 1}.</span>
                    <select
                      value={st.service_id}
                      onChange={(e) =>
                        setScenarioSteps((prev) => prev.map((s, i) => (i === idx ? { ...s, service_id: e.target.value } : s)))
                      }
                      className="rounded border px-2 py-1.5 text-sm w-48"
                      disabled={!canMutate}
                    >
                      <option value="">—</option>
                      {services.map((s) => (
                        <option key={s.id} value={s.id}>
                          {s.name}
                        </option>
                      ))}
                    </select>
                    <input
                      type="number"
                      min={1}
                      value={st.step_order}
                      onChange={(e) =>
                        setScenarioSteps((prev) =>
                          prev.map((s, i) => (i === idx ? { ...s, step_order: Number(e.target.value) || 1 } : s))
                        )
                      }
                      className="rounded border px-2 py-1.5 text-sm w-16"
                      disabled={!canMutate}
                    />
                    <Button
                      variant="ghost"
                      size="sm"
                      className="text-destructive"
                      disabled={!canMutate}
                      onClick={() => setScenarioSteps((prev) => prev.filter((_, i) => i !== idx))}
                    >
                      {t("removeStep")}
                    </Button>
                  </div>
                ))}
              </div>
              <Button
                variant="outline"
                size="sm"
                className="mt-2"
                onClick={() => setScenarioSteps((prev) => [...prev, { service_id: services[0]?.id ?? "", step_order: prev.length + 1 }])}
                disabled={!canMutate || services.length === 0}
              >
                {t("addStepBtn")}
              </Button>
            </div>
            <div className="flex gap-2">
              <Button
                size="sm"
                disabled={
                  !canMutate ||
                  !scenarioForm.name.trim() ||
                  scenarioSteps.some((st) => !st.service_id) ||
                  scenarioSteps.length === 0 ||
                  saving === "scenario"
                }
                onClick={async () => {
                  setSaving("scenario");
                  setError("");
                  const steps = scenarioSteps
                    .filter((st) => st.service_id)
                    .map((st, i) => ({ service_id: st.service_id, step_order: st.step_order || i + 1 }));
                  if (steps.length === 0) {
                    setError(t("addStepError"));
                    setSaving(null);
                    return;
                  }
                  try {
                    if (editingScenarioId) {
                      await tenantApi.updateScenario("", editingScenarioId, {
                        name: scenarioForm.name,
                        sort_order: scenarioForm.sort_order,
                        steps,
                      });
                      setEditingScenarioId(null);
                    } else {
                      await tenantApi.createScenario("", { name: scenarioForm.name, sort_order: scenarioForm.sort_order, steps });
                    }
                    setScenarioForm({ name: "", sort_order: 0 });
                    setScenarioSteps([]);
                    invalidate();
                  } catch (e: unknown) {
                    setError((e as Error)?.message || t("error"));
                  } finally {
                    setSaving(null);
                  }
                }}
              >
                {saving === "scenario" ? "…" : editingScenarioId ? t("save") : t("add")}
              </Button>
              {editingScenarioId && (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => {
                    setEditingScenarioId(null);
                    setScenarioForm({ name: "", sort_order: 0 });
                    setScenarioSteps([]);
                  }}
                >
                  {t("cancel")}
                </Button>
              )}
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
