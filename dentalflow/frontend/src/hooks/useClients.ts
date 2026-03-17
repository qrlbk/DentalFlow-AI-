"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { clientsApi, type ClientResponse, type Paginated } from "@/lib/api";

export function useClients(params?: { search?: string; page?: number; size?: number }) {
  return useQuery<Paginated<ClientResponse>>({
    queryKey: ["clients", params],
    queryFn: () => clientsApi.list("", params),
  });
}

export function useClient(clientId: string | null) {
  return useQuery({
    queryKey: ["client", clientId],
    queryFn: () => (clientId ? clientsApi.get("", clientId) : Promise.reject(new Error("No id"))),
    enabled: !!clientId,
  });
}

export function useUpdateClientMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ clientId, data }: { clientId: string; data: Partial<ClientResponse> }) =>
      clientsApi.update("", clientId, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["clients"] });
    },
  });
}
