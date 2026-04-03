"use client";

import { useState } from "react";
import { ClinicTab } from "@/components/settings/ClinicTab";
import { ScenariosTab } from "@/components/settings/ScenariosTab";
import { AITab } from "@/components/settings/AITab";
import { IntegrationsTab } from "@/components/settings/IntegrationsTab";
import { TeamTab } from "@/components/settings/TeamTab";

type TabId = "clinic" | "team" | "scenarios" | "ai" | "integrations";

const tabs: { id: TabId; label: string }[] = [
  { id: "clinic", label: "Клиника" },
  { id: "team", label: "Команда" },
  { id: "scenarios", label: "Сценарии записи" },
  { id: "ai", label: "ИИ" },
  { id: "integrations", label: "Интеграции" },
];

export default function SettingsPage() {
  const [tab, setTab] = useState<TabId>("clinic");

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">Настройки</h1>

      <div className="flex gap-2 border-b overflow-x-auto">
        {tabs.map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setTab(t.id)}
            className={`px-4 py-2 text-sm font-medium border-b-2 -mb-px transition-colors whitespace-nowrap ${
              tab === t.id ? "border-primary text-primary" : "border-transparent text-muted-foreground hover:text-foreground"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === "clinic" && <ClinicTab />}
      {tab === "team" && <TeamTab />}
      {tab === "scenarios" && <ScenariosTab />}
      {tab === "ai" && <AITab />}
      {tab === "integrations" && <IntegrationsTab />}
    </div>
  );
}
