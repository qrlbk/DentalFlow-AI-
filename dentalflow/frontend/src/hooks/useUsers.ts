"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { usersApi, type UserResponse } from "@/lib/api";

export function useUsers(
  params?: { page?: number; size?: number },
  options?: { enabled?: boolean }
) {
  return useQuery<UserResponse[]>({
    queryKey: ["users", params],
    queryFn: () => usersApi.list("", params),
    enabled: options?.enabled ?? true,
    retry: false,
  });
}

export function useCreateUserMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (data: { email: string; password: string; role: string; branch_id?: string }) =>
      usersApi.create("", data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["users"] });
    },
  });
}

export function useUpdateUserMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      userId,
      data,
    }: {
      userId: string;
      data: { role?: string; branch_id?: string | null; is_active?: boolean };
    }) => usersApi.update("", userId, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["users"] });
    },
  });
}
