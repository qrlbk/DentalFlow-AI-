"use client";

import { useEffect, useState } from "react";
import { toast } from "sonner";
import { useTenantMe } from "@/hooks/useTenantData";
import { useIntegrations, useTestIntegration, useToggleIntegration, useUpdateIntegration } from "@/hooks/useIntegrations";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

export function IntegrationsTab() {
  const [copied, setCopied] = useState(false);
  const [waPhoneNumberId, setWaPhoneNumberId] = useState("");
  const [waAccessToken, setWaAccessToken] = useState("");
  const [tgBotToken, setTgBotToken] = useState("");
  const [tgBotUsername, setTgBotUsername] = useState("");
  const [tgAiMode, setTgAiMode] = useState<"agent_booking" | "classifier_memory">("agent_booking");
  const [tgMemoryTurns, setTgMemoryTurns] = useState<number>(24);
  const [waAiMode, setWaAiMode] = useState<"agent_booking" | "classifier_memory">("agent_booking");
  const [waMemoryTurns, setWaMemoryTurns] = useState<number>(24);
  const { data: tenant } = useTenantMe();
  const { data: integrations } = useIntegrations();
  const wa = integrations?.find((i) => i.provider === "whatsapp");
  const tg = integrations?.find((i) => i.provider === "telegram");

  const saveWa = useUpdateIntegration("whatsapp");
  const testWa = useTestIntegration("whatsapp");
  const toggleWa = useToggleIntegration("whatsapp");
  const saveTg = useUpdateIntegration("telegram");
  const testTg = useTestIntegration("telegram");
  const toggleTg = useToggleIntegration("telegram");
  const widgetUrl =
    typeof window !== "undefined" && tenant
      ? `${window.location.origin}/widget/${encodeURIComponent(String(tenant.slug))}`
      : "";
  const embedCode = tenant ? `<iframe src="${widgetUrl}" width="400" height="600" frameborder="0" title="Чат"></iframe>` : "";
  const isWaPhoneValid = /^\d{5,64}$/.test(waPhoneNumberId.trim());
  const isWaTokenValid = waAccessToken.trim().length >= 10;
  const isTgTokenValid = /^\d+:[A-Za-z0-9_-]{20,}$/.test(tgBotToken.trim());

  useEffect(() => {
    const waPhone = typeof wa?.config?.phone_number_id === "string" ? wa.config.phone_number_id : "";
    const tgUser = typeof tg?.config?.bot_username === "string" ? tg.config.bot_username : "";
    const cfgMode = tg?.config?.ai_mode;
    const cfgMem = tg?.config?.memory_turns;
    const waCfgMode = wa?.config?.ai_mode;
    const waCfgMem = wa?.config?.memory_turns;
    if (waPhone && !waPhoneNumberId) setWaPhoneNumberId(waPhone);
    if (tgUser && !tgBotUsername) setTgBotUsername(tgUser);
    if ((cfgMode === "agent_booking" || cfgMode === "classifier_memory") && cfgMode !== tgAiMode) {
      setTgAiMode(cfgMode);
    }
    if (typeof cfgMem === "number" && Number.isFinite(cfgMem) && cfgMem >= 6 && cfgMem <= 60 && cfgMem !== tgMemoryTurns) {
      setTgMemoryTurns(cfgMem);
    }
    if (
      (waCfgMode === "agent_booking" || waCfgMode === "classifier_memory") &&
      waCfgMode !== waAiMode
    ) {
      setWaAiMode(waCfgMode);
    }
    if (
      typeof waCfgMem === "number" &&
      Number.isFinite(waCfgMem) &&
      waCfgMem >= 6 &&
      waCfgMem <= 60 &&
      waCfgMem !== waMemoryTurns
    ) {
      setWaMemoryTurns(waCfgMem);
    }
  }, [wa?.config, tg?.config, waPhoneNumberId, tgBotUsername, tgAiMode, tgMemoryTurns, waAiMode, waMemoryTurns]);

  const copyEmbed = () => {
    if (!embedCode) return;
    navigator.clipboard
      .writeText(embedCode)
      .then(() => {
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
      })
      .catch(() => {
        toast.error("Не удалось скопировать код");
      });
  };

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>WhatsApp (Meta Cloud API)</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <Input
            placeholder="phone_number_id"
            value={waPhoneNumberId}
            onChange={(e) => setWaPhoneNumberId(e.target.value)}
          />
          <Input
            placeholder={String(wa?.config?.access_token_masked || "access_token")}
            value={waAccessToken}
            onChange={(e) => setWaAccessToken(e.target.value)}
          />
          <div className="grid grid-cols-2 gap-2">
            <select
              value={waAiMode}
              onChange={(e) => setWaAiMode(e.target.value as "agent_booking" | "classifier_memory")}
              className="h-9 rounded-md border border-input bg-background px-3 text-sm"
            >
              <option value="agent_booking">Режим ИИ: Агент (рекомендуется)</option>
              <option value="classifier_memory">Режим ИИ: Классификатор + память</option>
            </select>
            <Input
              type="number"
              min={6}
              max={60}
              value={String(waMemoryTurns)}
              onChange={(e) =>
                setWaMemoryTurns(Math.max(6, Math.min(60, Number(e.target.value || 24))))
              }
              placeholder="Память (сообщ.)"
            />
          </div>
          <div className="text-xs text-muted-foreground">
            status: <b>{wa?.status || "not_configured"}</b>
            {wa?.last_error ? `, error: ${wa.last_error}` : ""}
          </div>
          <div className="flex gap-2 flex-wrap">
            <Button
              onClick={() =>
                saveWa.mutate(
                  {
                    phone_number_id: waPhoneNumberId.trim(),
                    access_token: waAccessToken.trim(),
                    ai_mode: waAiMode,
                    memory_turns: waMemoryTurns,
                    booking_confirm_mode: "always_confirm",
                  },
                  {
                    onSuccess: () => {
                      setWaAccessToken("");
                      toast.success("WhatsApp интеграция сохранена");
                    },
                    onError: (error) => {
                      toast.error(error.message || "Не удалось сохранить WhatsApp интеграцию");
                    },
                  }
                )
              }
              disabled={
                !isWaPhoneValid ||
                saveWa.isPending ||
                (!wa && !isWaTokenValid) ||
                (Boolean(wa) && waAccessToken.trim() !== "" && !isWaTokenValid)
              }
            >
              Сохранить
            </Button>
            <Button
              onClick={() =>
                testWa.mutate(undefined, {
                  onSuccess: (result) => {
                    if (result.ok) toast.success("Проверка WhatsApp прошла успешно");
                    else toast.error(result.error || "Проверка WhatsApp не прошла");
                  },
                  onError: (error) => {
                    toast.error(error.message || "Не удалось проверить WhatsApp");
                  },
                })
              }
              variant="secondary"
              disabled={testWa.isPending || !wa}
            >
              Проверить
            </Button>
            <Button
              onClick={() =>
                toggleWa.mutate(true, {
                  onSuccess: () => toast.success("WhatsApp включен"),
                  onError: (error) => toast.error(error.message || "Не удалось включить WhatsApp"),
                })
              }
              variant="outline"
              disabled={toggleWa.isPending || !wa}
            >
              Включить
            </Button>
            <Button
              onClick={() =>
                toggleWa.mutate(false, {
                  onSuccess: () => toast.success("WhatsApp отключен"),
                  onError: (error) => toast.error(error.message || "Не удалось отключить WhatsApp"),
                })
              }
              variant="outline"
              disabled={toggleWa.isPending || !wa}
            >
              Отключить
            </Button>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Telegram Bot API</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <Input
            placeholder={String(tg?.config?.bot_token_masked || "bot_token")}
            value={tgBotToken}
            onChange={(e) => setTgBotToken(e.target.value)}
          />
          <Input
            placeholder="@bot_username (optional)"
            value={tgBotUsername}
            onChange={(e) => setTgBotUsername(e.target.value)}
          />
          <div className="grid grid-cols-2 gap-2">
            <select
              value={tgAiMode}
              onChange={(e) => setTgAiMode(e.target.value as "agent_booking" | "classifier_memory")}
              className="h-9 rounded-md border border-input bg-background px-3 text-sm"
            >
              <option value="agent_booking">Режим ИИ: Агент (рекомендуется)</option>
              <option value="classifier_memory">Режим ИИ: Классификатор + память</option>
            </select>
            <Input
              type="number"
              min={6}
              max={60}
              value={String(tgMemoryTurns)}
              onChange={(e) => setTgMemoryTurns(Math.max(6, Math.min(60, Number(e.target.value || 24))))}
              placeholder="Память (сообщ.)"
            />
          </div>
          <div className="text-xs text-muted-foreground">
            webhook id: <b>{String(tg?.config?.public_webhook_id || "—")}</b>
          </div>
          <div className="text-xs text-muted-foreground">
            status: <b>{tg?.status || "not_configured"}</b>
            {tg?.last_error ? `, error: ${tg.last_error}` : ""}
          </div>
          <div className="flex gap-2 flex-wrap">
            <Button
              onClick={() =>
                saveTg.mutate(
                  {
                    bot_token: tgBotToken.trim(),
                    bot_username: tgBotUsername.trim(),
                    ai_mode: tgAiMode,
                    memory_turns: tgMemoryTurns,
                    booking_confirm_mode: "always_confirm",
                  },
                  {
                    onSuccess: () => {
                      setTgBotToken("");
                      toast.success("Telegram интеграция сохранена");
                    },
                    onError: (error) => {
                      toast.error(error.message || "Не удалось сохранить Telegram интеграцию");
                    },
                  }
                )
              }
              disabled={saveTg.isPending || !isTgTokenValid}
            >
              Сохранить
            </Button>
            <Button
              onClick={() =>
                testTg.mutate(undefined, {
                  onSuccess: (result) => {
                    if (result.ok) toast.success("Проверка Telegram прошла успешно");
                    else toast.error(result.error || "Проверка Telegram не прошла");
                  },
                  onError: (error) => {
                    toast.error(error.message || "Не удалось проверить Telegram");
                  },
                })
              }
              variant="secondary"
              disabled={testTg.isPending || !tg}
            >
              Проверить
            </Button>
            <Button
              onClick={() =>
                toggleTg.mutate(true, {
                  onSuccess: () => toast.success("Telegram включен"),
                  onError: (error) => toast.error(error.message || "Не удалось включить Telegram"),
                })
              }
              variant="outline"
              disabled={toggleTg.isPending || !tg}
            >
              Включить
            </Button>
            <Button
              onClick={() =>
                toggleTg.mutate(false, {
                  onSuccess: () => toast.success("Telegram отключен"),
                  onError: (error) => toast.error(error.message || "Не удалось отключить Telegram"),
                })
              }
              variant="outline"
              disabled={toggleTg.isPending || !tg}
            >
              Отключить
            </Button>
          </div>
        </CardContent>
      </Card>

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
    </div>
  );
}
