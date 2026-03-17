"use client";

import { useState } from "react";
import { useTenantMe } from "@/hooks/useTenantData";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

export function IntegrationsTab() {
  const [copied, setCopied] = useState(false);
  const { data: tenant } = useTenantMe();
  const widgetUrl = typeof window !== "undefined" && tenant ? `${window.location.origin}/widget/${tenant.slug}` : "";
  const embedCode = tenant ? `<iframe src="${widgetUrl}" width="400" height="600" frameborder="0" title="Чат"></iframe>` : "";

  const copyEmbed = () => {
    if (!embedCode) return;
    navigator.clipboard.writeText(embedCode);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Виджет для сайта</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <p className="text-sm text-muted-foreground">
          Слаг вашей клиники: <strong>{tenant?.slug ?? "—"}</strong>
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
  );
}
