"use client";

import { useEffect, useMemo, useState } from "react";
import { useTranslations } from "next-intl";
import { PageHeader } from "@/components/layout/PageHeader";
import { SimpleBreadcrumb } from "@/components/layout/SimpleBreadcrumb";
import { ClinicTab } from "@/components/settings/ClinicTab";
import { ScenariosTab } from "@/components/settings/ScenariosTab";
import { AITab } from "@/components/settings/AITab";
import { IntegrationsTab } from "@/components/settings/IntegrationsTab";
import { TeamTab } from "@/components/settings/TeamTab";
import { SettingsReadOnlyBanner } from "@/components/settings/SettingsReadOnlyBanner";
import { useRouter } from "@/i18n/navigation";
import { useMe } from "@/hooks/useMe";
import { canAccessSettings, canReadTeam, canWriteClinicSettings } from "@/lib/permissions";

type TabId = "clinic" | "team" | "scenarios" | "ai" | "integrations";

export default function SettingsPage() {
  const t = useTranslations("settingsPage");
  const tn = useTranslations("nav");
  const tc = useTranslations("common");
  const router = useRouter();
  const { data: me, isPending, isSuccess } = useMe();
  const role = me?.role ?? null;

  const settingsForbidden = isSuccess && !!me && !canAccessSettings(me.role);
  useEffect(() => {
    if (settingsForbidden) router.replace("/dashboard");
  }, [settingsForbidden, router]);

  const showTeamTab = isPending || canReadTeam(role);
  const readOnlyNonTeam = !isPending && !canWriteClinicSettings(role);

  const tabs = useMemo(
    () =>
      [
        { id: "clinic" as const, label: t("clinic") },
        { id: "team" as const, label: t("team") },
        { id: "scenarios" as const, label: t("scenarios") },
        { id: "ai" as const, label: t("ai") },
        { id: "integrations" as const, label: t("integrations") },
      ].filter((row) => row.id !== "team" || showTeamTab) satisfies { id: TabId; label: string }[],
    [t, showTeamTab]
  );

  const [tab, setTab] = useState<TabId>("clinic");

  useEffect(() => {
    if (isPending) return;
    if (tab === "team" && !canReadTeam(role)) setTab("clinic");
  }, [isPending, role, tab]);

  useEffect(() => {
    if (tabs.some((x) => x.id === tab)) return;
    setTab((tabs[0]?.id ?? "clinic") as TabId);
  }, [tabs, tab]);

  const showReadOnlyBanner = readOnlyNonTeam && tab !== "team";

  if (settingsForbidden) {
    return (
      <div className="flex min-h-[40vh] flex-col items-center justify-center gap-3 p-8 text-center text-sm text-muted-foreground">
        <p>{tc("loading")}</p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <SimpleBreadcrumb
        items={[
          { href: "/dashboard", label: tn("dashboard") },
          { label: t("pageTitle") },
        ]}
      />
      <PageHeader title={t("pageTitle")} description={t("pageDescription")} />

      <div
        role="tablist"
        aria-label={t("pageTitle")}
        className="flex gap-2 border-b overflow-x-auto"
      >
        {tabs.map((row) => (
          <button
            key={row.id}
            type="button"
            role="tab"
            id={`settings-tab-${row.id}`}
            aria-selected={tab === row.id}
            aria-controls={`settings-panel-${row.id}`}
            tabIndex={tab === row.id ? 0 : -1}
            onClick={() => setTab(row.id)}
            className={`px-4 py-2 text-sm font-medium border-b-2 -mb-px transition-colors whitespace-nowrap ${
              tab === row.id ? "border-primary text-primary" : "border-transparent text-muted-foreground hover:text-foreground"
            }`}
          >
            {row.label}
          </button>
        ))}
      </div>

      <div
        role="tabpanel"
        id={`settings-panel-${tab}`}
        aria-labelledby={`settings-tab-${tab}`}
        className="space-y-4"
      >
        {showReadOnlyBanner && <SettingsReadOnlyBanner show />}
        {tab === "clinic" && <ClinicTab />}
        {tab === "team" && <TeamTab />}
        {tab === "scenarios" && <ScenariosTab />}
        {tab === "ai" && <AITab />}
        {tab === "integrations" && <IntegrationsTab />}
      </div>
    </div>
  );
}
