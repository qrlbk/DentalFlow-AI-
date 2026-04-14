"use client";

import { useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { Link } from "@/i18n/navigation";
import { useClients } from "@/hooks/useClients";
import { useDebounce } from "@/hooks/useDebounce";
import { useConversations } from "@/hooks/useConversations";
import { useAppointments } from "@/hooks/useAppointments";
import { useDoctors, useBranches } from "@/hooks/useTenantData";
import type { ClientResponse } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { PageHeader } from "@/components/layout/PageHeader";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { intlLocaleForAppLocale } from "@/lib/intl-locale";

const pageSize = 20;

export default function ClientsPage() {
  const t = useTranslations("clients");
  const ta = useTranslations("appointments");
  const locale = useLocale();
  const dateLocale = intlLocaleForAppLocale(locale);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const debouncedSearch = useDebounce(search, 300);
  const [selectedClient, setSelectedClient] = useState<ClientResponse | null>(null);

  const clientStatusLabel = (status: string) => {
    if (status === "lead") return t("lead");
    if (status === "patient") return t("patient");
    if (status === "inactive") return t("inactive");
    return status;
  };

  const apptStatusLabel = (status: string) => {
    if (status === "pending_confirmation") return ta("pending");
    if (status === "confirmed") return ta("confirmed");
    if (status === "cancelled") return ta("cancelled");
    if (status === "completed") return ta("completed");
    if (status === "no_show") return ta("noShow");
    return status;
  };

  const { data: clientsData, isLoading: loading } = useClients({
    search: debouncedSearch || undefined,
    page,
    size: pageSize,
  });
  const clients = clientsData?.items ?? [];
  const total = clientsData?.total ?? 0;
  const { data: doctors = [] } = useDoctors();
  const { data: branches = [] } = useBranches();
  const { data: clientConversations = [] } = useConversations(
    { client_id: selectedClient?.id, size: 50 },
    { enabled: !!selectedClient }
  );
  const { data: clientAppointments = [] } = useAppointments(
    { client_id: selectedClient?.id, size: 50 },
    { enabled: !!selectedClient }
  );

  const totalPages = Math.ceil(total / pageSize) || 1;

  return (
    <div className="space-y-6">
      <PageHeader title={t("title")} description={t("pageDescription")} />

      <Card>
        <CardHeader>
          <CardTitle>{t("listTitle")}</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex flex-col gap-1.5 mb-4 max-w-xl">
            <Label htmlFor="clients-search">{t("searchAria")}</Label>
            <Input
              id="clients-search"
              type="search"
              placeholder={t("searchPlaceholder")}
              value={search}
              onChange={(e) => { setSearch(e.target.value); setPage(1); }}
              aria-label={t("searchAria")}
            />
          </div>
          {loading ? (
            <p className="text-muted-foreground">{t("loading")}</p>
          ) : clients.length === 0 ? (
            <p className="text-muted-foreground">{t("noClients")}</p>
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b">
                      <th className="text-left py-2 px-2">{t("thName")}</th>
                      <th className="text-left py-2 px-2">{t("thPhone")}</th>
                      <th className="text-left py-2 px-2">{t("thEmail")}</th>
                      <th className="text-left py-2 px-2">{t("thStatus")}</th>
                      <th className="text-left py-2 px-2"></th>
                    </tr>
                  </thead>
                  <tbody>
                    {clients.map((c) => (
                      <tr key={c.id} className="border-b">
                        <td className="py-2 px-2">{c.full_name || "—"}</td>
                        <td className="py-2 px-2">{c.phone || "—"}</td>
                        <td className="py-2 px-2">{c.email || "—"}</td>
                        <td className="py-2 px-2">{clientStatusLabel(c.status)}</td>
                        <td className="py-2 px-2">
                          <Button variant="outline" size="sm" onClick={() => setSelectedClient(c)}>
                            {t("open")}
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="flex items-center justify-between mt-4">
                <p className="text-sm text-muted-foreground">
                  {t("pageOf", { page, totalPages, total })}
                </p>
                <div className="flex gap-2">
                  <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
                    {t("back")}
                  </Button>
                  <Button variant="outline" size="sm" disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)}>
                    {t("forward")}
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
            <CardTitle>
              {t("detailTitle", {
                name: selectedClient.full_name || selectedClient.email || selectedClient.phone || selectedClient.id.slice(0, 8),
              })}
            </CardTitle>
            <Button variant="ghost" size="sm" onClick={() => setSelectedClient(null)}>×</Button>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-2 gap-2 text-sm">
              <p><span className="text-muted-foreground">{t("phoneLabel")}</span> {selectedClient.phone || "—"}</p>
              <p><span className="text-muted-foreground">{t("thEmail")}</span> {selectedClient.email || "—"}</p>
              <p><span className="text-muted-foreground">{t("statusLabel")}</span> {selectedClient.status}</p>
            </div>
            <div>
              <h4 className="font-medium mb-2">{t("dialogs")}</h4>
              {clientConversations.length === 0 ? (
                <p className="text-muted-foreground text-sm">{t("noDialogs")}</p>
              ) : (
                <ul className="space-y-1 text-sm">
                  {clientConversations.map((conv) => (
                    <li key={conv.id}>
                      <Link href="/inbox" className="text-primary hover:underline">
                        {conv.channel} · {conv.status} · {conv.id.slice(0, 8)}
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </div>
            <div>
              <h4 className="font-medium mb-2">{t("appointments")}</h4>
              {clientAppointments.length === 0 ? (
                <p className="text-muted-foreground text-sm">{t("noAppointments")}</p>
              ) : (
                <ul className="space-y-1 text-sm">
                  {clientAppointments.map((a) => (
                    <li key={a.id}>
                      {new Date(a.start_at).toLocaleString(dateLocale)} · {apptStatusLabel(a.status)} · {doctors.find((d) => d.id === a.doctor_id)?.full_name ?? "—"} · {branches.find((b) => b.id === a.branch_id)?.name ?? "—"}
                    </li>
                  ))}
                </ul>
              )}
            </div>
            <Link href={`/appointments?new=1&client=${selectedClient.id}`}>
              <Button variant="outline" size="sm">{t("bookAppointment")}</Button>
            </Link>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
