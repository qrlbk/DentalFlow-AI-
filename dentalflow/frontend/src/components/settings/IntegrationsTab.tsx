"use client";

import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import { usePatchTenantSettings, useTenantMe } from "@/hooks/useTenantData";
import { useIntegrations, useTestIntegration, useToggleIntegration, useUpdateIntegration } from "@/hooks/useIntegrations";
import { useMe } from "@/hooks/useMe";
import { canWriteClinicSettings } from "@/lib/permissions";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

type AiMutationsPolicy = "off" | "propose_and_confirm" | "session_trusted";

export function IntegrationsTab() {
  const ti = useTranslations("integrations");
  const tc = useTranslations("common");
  const [copied, setCopied] = useState(false);
  const [waPhoneNumberId, setWaPhoneNumberId] = useState("");
  const [waAccessToken, setWaAccessToken] = useState("");
  const [tgBotToken, setTgBotToken] = useState("");
  const [tgBotUsername, setTgBotUsername] = useState("");
  const [tgAiMode, setTgAiMode] = useState<"agent_booking" | "classifier_memory">("agent_booking");
  const [tgMemoryTurns, setTgMemoryTurns] = useState<number>(24);
  const [waAiMode, setWaAiMode] = useState<"agent_booking" | "classifier_memory">("agent_booking");
  const [waMemoryTurns, setWaMemoryTurns] = useState<number>(24);
  const [waAiMutations, setWaAiMutations] = useState<AiMutationsPolicy>("off");
  const [tgAiMutations, setTgAiMutations] = useState<AiMutationsPolicy>("off");
  const [widgetAiMutations, setWidgetAiMutations] = useState<AiMutationsPolicy>("off");
  const { data: tenant } = useTenantMe();
  const { data: me } = useMe();
  const canMutate = canWriteClinicSettings(me?.role);
  const { data: integrations } = useIntegrations();
  const wa = integrations?.find((i) => i.provider === "whatsapp");
  const tg = integrations?.find((i) => i.provider === "telegram");

  const saveWa = useUpdateIntegration("whatsapp");
  const testWa = useTestIntegration("whatsapp");
  const toggleWa = useToggleIntegration("whatsapp");
  const saveTg = useUpdateIntegration("telegram");
  const testTg = useTestIntegration("telegram");
  const toggleTg = useToggleIntegration("telegram");
  const patchTenantSettings = usePatchTenantSettings();
  const widgetUrl =
    typeof window !== "undefined" && tenant ? `${window.location.origin}/widget/${encodeURIComponent(String(tenant.slug))}` : "";
  const embedCode = tenant
    ? `<iframe src="${widgetUrl}" width="400" height="600" frameborder="0" title="${ti("iframeTitle")}"></iframe>`
    : "";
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
    if ((waCfgMode === "agent_booking" || waCfgMode === "classifier_memory") && waCfgMode !== waAiMode) {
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
    const wam = wa?.config?.ai_appointments_mutations;
    if (wam === "off" || wam === "propose_and_confirm" || wam === "session_trusted") {
      setWaAiMutations(wam);
    }
    const tgm = tg?.config?.ai_appointments_mutations;
    if (tgm === "off" || tgm === "propose_and_confirm" || tgm === "session_trusted") {
      setTgAiMutations(tgm);
    }
  }, [wa?.config, tg?.config, waPhoneNumberId, tgBotUsername, tgAiMode, tgMemoryTurns, waAiMode, waMemoryTurns]);

  useEffect(() => {
    const w = tenant?.ai_appointments_mutations;
    if (w === "off" || w === "propose_and_confirm" || w === "session_trusted") {
      setWidgetAiMutations(w);
    }
  }, [tenant?.ai_appointments_mutations]);

  const copyEmbed = () => {
    if (!embedCode) return;
    navigator.clipboard
      .writeText(embedCode)
      .then(() => {
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
      })
      .catch(() => {
        toast.error(ti("copyFailed"));
      });
  };

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>{ti("cardWhatsApp")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <Input
            placeholder="phone_number_id"
            value={waPhoneNumberId}
            onChange={(e) => setWaPhoneNumberId(e.target.value)}
            disabled={!canMutate}
          />
          <Input
            placeholder={String(wa?.config?.access_token_masked || "access_token")}
            value={waAccessToken}
            onChange={(e) => setWaAccessToken(e.target.value)}
            disabled={!canMutate}
          />
          <div className="grid grid-cols-2 gap-2">
            <select
              value={waAiMode}
              onChange={(e) => setWaAiMode(e.target.value as "agent_booking" | "classifier_memory")}
              className="h-9 rounded-md border border-input bg-background px-3 text-sm"
              disabled={!canMutate}
            >
              <option value="agent_booking">{ti("modeAgent")}</option>
              <option value="classifier_memory">{ti("modeClassifier")}</option>
            </select>
            <Input
              type="number"
              min={6}
              max={60}
              value={String(waMemoryTurns)}
              onChange={(e) => setWaMemoryTurns(Math.max(6, Math.min(60, Number(e.target.value || 24))))}
              placeholder={tc("memoryMessages")}
              disabled={!canMutate}
            />
          </div>
          <div className="space-y-1">
            <label className="text-sm font-medium">{ti("aiMutationsLabel")}</label>
            <select
              value={waAiMutations}
              onChange={(e) => setWaAiMutations(e.target.value as AiMutationsPolicy)}
              className="h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
              disabled={!canMutate}
            >
              <option value="off">{ti("aiMutationsOff")}</option>
              <option value="propose_and_confirm">{ti("aiMutationsPropose")}</option>
              <option value="session_trusted">{ti("aiMutationsSession")}</option>
            </select>
            <p className="text-xs text-muted-foreground">{ti("aiMutationsHint")}</p>
          </div>
          <div className="text-xs text-muted-foreground">
            {ti("statusPrefix")} <b>{wa?.status || "not_configured"}</b>
            {wa?.last_error ? `${ti("errorPrefix")} ${wa.last_error}` : ""}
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
                    ai_appointments_mutations: waAiMutations,
                  },
                  {
                    onSuccess: () => {
                      setWaAccessToken("");
                      toast.success(ti("whSaved"));
                    },
                    onError: (error) => {
                      toast.error(error.message || ti("whSaveError"));
                    },
                  }
                )
              }
              disabled={
                !canMutate ||
                !isWaPhoneValid ||
                saveWa.isPending ||
                (!wa && !isWaTokenValid) ||
                (Boolean(wa) && waAccessToken.trim() !== "" && !isWaTokenValid)
              }
            >
              {ti("save")}
            </Button>
            <Button
              onClick={() =>
                testWa.mutate(undefined, {
                  onSuccess: (result) => {
                    if (result.ok) toast.success(ti("whVerifyOk"));
                    else toast.error(result.error || ti("whVerifyFail"));
                  },
                  onError: (error) => {
                    toast.error(error.message || ti("whVerifyError"));
                  },
                })
              }
              variant="secondary"
              disabled={!canMutate || testWa.isPending || !wa}
            >
              {ti("verify")}
            </Button>
            <Button
              onClick={() =>
                toggleWa.mutate(true, {
                  onSuccess: () => toast.success(ti("whEnabled")),
                  onError: (error) => toast.error(error.message || ti("whEnableError")),
                })
              }
              variant="outline"
              disabled={!canMutate || toggleWa.isPending || !wa}
            >
              {ti("enable")}
            </Button>
            <Button
              onClick={() =>
                toggleWa.mutate(false, {
                  onSuccess: () => toast.success(ti("whDisabled")),
                  onError: (error) => toast.error(error.message || ti("whDisableError")),
                })
              }
              variant="outline"
              disabled={!canMutate || toggleWa.isPending || !wa}
            >
              {ti("disable")}
            </Button>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{ti("cardTelegram")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <Input
            placeholder={String(tg?.config?.bot_token_masked || "bot_token")}
            value={tgBotToken}
            onChange={(e) => setTgBotToken(e.target.value)}
            disabled={!canMutate}
          />
          <Input
            placeholder={ti("tgUsernamePlaceholder")}
            value={tgBotUsername}
            onChange={(e) => setTgBotUsername(e.target.value)}
            disabled={!canMutate}
          />
          <div className="grid grid-cols-2 gap-2">
            <select
              value={tgAiMode}
              onChange={(e) => setTgAiMode(e.target.value as "agent_booking" | "classifier_memory")}
              className="h-9 rounded-md border border-input bg-background px-3 text-sm"
              disabled={!canMutate}
            >
              <option value="agent_booking">{ti("modeAgent")}</option>
              <option value="classifier_memory">{ti("modeClassifier")}</option>
            </select>
            <Input
              type="number"
              min={6}
              max={60}
              value={String(tgMemoryTurns)}
              onChange={(e) => setTgMemoryTurns(Math.max(6, Math.min(60, Number(e.target.value || 24))))}
              placeholder={tc("memoryMessages")}
              disabled={!canMutate}
            />
          </div>
          <div className="space-y-1">
            <label className="text-sm font-medium">{ti("aiMutationsLabel")}</label>
            <select
              value={tgAiMutations}
              onChange={(e) => setTgAiMutations(e.target.value as AiMutationsPolicy)}
              className="h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
              disabled={!canMutate}
            >
              <option value="off">{ti("aiMutationsOff")}</option>
              <option value="propose_and_confirm">{ti("aiMutationsPropose")}</option>
              <option value="session_trusted">{ti("aiMutationsSession")}</option>
            </select>
            <p className="text-xs text-muted-foreground">{ti("aiMutationsHint")}</p>
          </div>
          <div className="text-xs text-muted-foreground">
            {ti("webhookIdLabel")} <b>{String(tg?.config?.public_webhook_id || tc("dash"))}</b>
          </div>
          <div className="text-xs text-muted-foreground">
            {ti("statusPrefix")} <b>{tg?.status || "not_configured"}</b>
            {tg?.last_error ? `${ti("errorPrefix")} ${tg.last_error}` : ""}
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
                    ai_appointments_mutations: tgAiMutations,
                  },
                  {
                    onSuccess: () => {
                      setTgBotToken("");
                      toast.success(ti("tgSaved"));
                    },
                    onError: (error) => {
                      toast.error(error.message || ti("tgSaveError"));
                    },
                  }
                )
              }
              disabled={!canMutate || saveTg.isPending || !isTgTokenValid}
            >
              {ti("save")}
            </Button>
            <Button
              onClick={() =>
                testTg.mutate(undefined, {
                  onSuccess: (result) => {
                    if (result.ok) toast.success(ti("tgVerifyOk"));
                    else toast.error(result.error || ti("tgVerifyFail"));
                  },
                  onError: (error) => {
                    toast.error(error.message || ti("tgVerifyError"));
                  },
                })
              }
              variant="secondary"
              disabled={!canMutate || testTg.isPending || !tg}
            >
              {ti("verify")}
            </Button>
            <Button
              onClick={() =>
                toggleTg.mutate(true, {
                  onSuccess: () => toast.success(ti("tgEnabled")),
                  onError: (error) => toast.error(error.message || ti("tgEnableError")),
                })
              }
              variant="outline"
              disabled={!canMutate || toggleTg.isPending || !tg}
            >
              {ti("enable")}
            </Button>
            <Button
              onClick={() =>
                toggleTg.mutate(false, {
                  onSuccess: () => toast.success(ti("tgDisabled")),
                  onError: (error) => toast.error(error.message || ti("tgDisableError")),
                })
              }
              variant="outline"
              disabled={!canMutate || toggleTg.isPending || !tg}
            >
              {ti("disable")}
            </Button>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{ti("widgetTitle")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="text-sm text-muted-foreground">
            {ti("slugLabel")} <strong>{tenant?.slug ?? tc("dash")}</strong>
          </p>
          <div className="space-y-1">
            <label className="text-sm font-medium">{ti("aiMutationsLabel")}</label>
            <select
              value={widgetAiMutations}
              onChange={(e) => setWidgetAiMutations(e.target.value as AiMutationsPolicy)}
              className="h-9 w-full max-w-md rounded-md border border-input bg-background px-3 text-sm"
              disabled={!canMutate}
            >
              <option value="off">{ti("aiMutationsOff")}</option>
              <option value="propose_and_confirm">{ti("aiMutationsPropose")}</option>
              <option value="session_trusted">{ti("aiMutationsSession")}</option>
            </select>
            <p className="text-xs text-muted-foreground">{ti("widgetMutationsHint")}</p>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              disabled={!canMutate || patchTenantSettings.isPending}
              onClick={() =>
                patchTenantSettings.mutate(
                  { ai_appointments_mutations: widgetAiMutations },
                  {
                    onSuccess: () => toast.success(ti("widgetSettingsSaved")),
                    onError: (e) => toast.error(e instanceof Error ? e.message : ti("widgetSettingsError")),
                  }
                )
              }
            >
              {ti("widgetSaveSettings")}
            </Button>
          </div>
          <div className="rounded bg-muted p-4 font-mono text-xs overflow-x-auto">
            <pre className="whitespace-pre-wrap break-all">{embedCode || tc("loadingEmbed")}</pre>
          </div>
          <Button onClick={copyEmbed} disabled={!embedCode}>
            {copied ? tc("copied") : tc("copy")}
          </Button>
          <p className="text-sm text-muted-foreground">
            {ti("widgetUrlLabel")}{" "}
            <a href={widgetUrl} target="_blank" rel="noopener noreferrer" className="text-primary underline">
              {widgetUrl}
            </a>
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
