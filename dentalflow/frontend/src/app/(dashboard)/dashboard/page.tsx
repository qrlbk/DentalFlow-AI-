"use client";

import { useState } from "react";
import { useDashboard } from "@/hooks/useDashboard";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export default function DashboardPage() {
  const [fromDate, setFromDate] = useState("");
  const [toDate, setToDate] = useState("");
  const [branchId, setBranchId] = useState("");
  const from = fromDate ? `${fromDate}T00:00:00` : undefined;
  const to = toDate ? `${toDate}T23:59:59` : undefined;
  const { data, isLoading: loading } = useDashboard({
    from_date: from,
    to_date: to,
    branch_id: branchId || undefined,
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-2xl font-semibold">Дашборд</h1>
        <div className="flex items-center gap-2 flex-wrap">
          <label className="text-sm text-muted-foreground">С</label>
          <input
            type="date"
            value={fromDate}
            onChange={(e) => setFromDate(e.target.value)}
            className="rounded border px-2 py-1.5 text-sm"
          />
          <label className="text-sm text-muted-foreground">По</label>
          <input
            type="date"
            value={toDate}
            onChange={(e) => setToDate(e.target.value)}
            className="rounded border px-2 py-1.5 text-sm"
          />
          <input
            type="text"
            placeholder="ID филиала"
            value={branchId}
            onChange={(e) => setBranchId(e.target.value)}
            className="rounded border px-2 py-1.5 text-sm w-44"
          />
        </div>
      </div>

      {loading ? (
        <p className="text-muted-foreground">Загрузка метрик…</p>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">Всего лидов</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-2xl font-bold">{data?.total_leads ?? "—"}</p>
            </CardContent>
          </Card>
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">Всего записей</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-2xl font-bold">{data?.total_appointments ?? "—"}</p>
            </CardContent>
          </Card>
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">Конверсия лид → запись</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-2xl font-bold">
                {data ? `${(data.lead_to_appointment_conversion * 100).toFixed(1)}%` : "—"}
              </p>
            </CardContent>
          </Card>
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">Доля подтверждений</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-2xl font-bold">
                {data ? `${(data.appointment_confirmation_rate * 100).toFixed(1)}%` : "—"}
              </p>
            </CardContent>
          </Card>
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">Доля неявок</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-2xl font-bold">
                {data ? `${(data.no_show_rate * 100).toFixed(1)}%` : "—"}
              </p>
            </CardContent>
          </Card>
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">Доля потерянных лидов</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-2xl font-bold">
                {data ? `${(data.lost_lead_rate * 100).toFixed(1)}%` : "—"}
              </p>
            </CardContent>
          </Card>
          {data?.slot_offer_to_confirm_rate != null && (
            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="text-sm font-medium text-muted-foreground">Слот → подтверждение</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-2xl font-bold">
                  {`${(data.slot_offer_to_confirm_rate * 100).toFixed(1)}%`}
                </p>
              </CardContent>
            </Card>
          )}
          {data?.ai_containment_rate != null && (
            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="text-sm font-medium text-muted-foreground">AI containment</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-2xl font-bold">
                  {`${(data.ai_containment_rate * 100).toFixed(1)}%`}
                </p>
              </CardContent>
            </Card>
          )}
        </div>
      )}
    </div>
  );
}
