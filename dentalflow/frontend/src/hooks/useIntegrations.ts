"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { integrationsApi } from "@/lib/api";
import { useAuthStore } from "@/stores/authStore";

export function useIntegrations() {
  const token = useAuthStore((s) => s.accessToken);
  return useQuery({
    queryKey: ["integrations"],
    queryFn: () => integrationsApi.list(token || ""),
    enabled: !!token,
  });
}

export function useUpdateIntegration(provider: string) {
  const token = useAuthStore((s) => s.accessToken);
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (config: Record<string, unknown>) => integrationsApi.update(token || "", provider, config),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["integrations"] });
    },
  });
}

export function useTestIntegration(provider: string) {
  const token = useAuthStore((s) => s.accessToken);
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => integrationsApi.test(token || "", provider),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["integrations"] });
    },
  });
}

export function useToggleIntegration(provider: string) {
  const token = useAuthStore((s) => s.accessToken);
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (enabled: boolean) =>
      enabled ? integrationsApi.enable(token || "", provider) : integrationsApi.disable(token || "", provider),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["integrations"] });
    },
  });
}

