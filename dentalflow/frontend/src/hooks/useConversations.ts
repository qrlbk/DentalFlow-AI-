"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  conversationsApi,
  type ConversationResponse,
  type ConversationStatusUpdate,
} from "@/lib/api";

export function useConversations(
  params?: {
    status?: string;
    channel?: string;
    client_id?: string;
    branch_id?: string;
    page?: number;
    size?: number;
  },
  options?: { enabled?: boolean }
) {
  return useQuery({
    queryKey: ["conversations", params],
    queryFn: () => conversationsApi.list("", params),
    enabled: options?.enabled ?? true,
  });
}

export function useConversation(conversationId: string | null) {
  return useQuery({
    queryKey: ["conversation", conversationId],
    queryFn: () => (conversationId ? conversationsApi.get("", conversationId) : Promise.reject(new Error("No id"))),
    enabled: !!conversationId,
  });
}

export function useConversationMessages(conversationId: string | null) {
  return useQuery({
    queryKey: ["conversation-messages", conversationId],
    queryFn: () =>
      conversationId
        ? conversationsApi.getMessages("", conversationId)
        : Promise.reject(new Error("No id")),
    enabled: !!conversationId,
  });
}

export function useReplyMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ conversationId, text }: { conversationId: string; text: string }) =>
      conversationsApi.reply("", conversationId, text),
    onSuccess: (_, { conversationId }) => {
      queryClient.invalidateQueries({ queryKey: ["conversation-messages", conversationId] });
      queryClient.invalidateQueries({ queryKey: ["conversations"] });
    },
  });
}

export function useUpdateConversationStatusMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      conversationId,
      data,
    }: {
      conversationId: string;
      data: ConversationStatusUpdate;
    }) => conversationsApi.updateStatus("", conversationId, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["conversations"] });
    },
  });
}
