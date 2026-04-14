"use client";

import { useQuery } from "@tanstack/react-query";
import { authApi, type AuthMeResponse } from "@/lib/api";

export function useMe() {
  return useQuery<AuthMeResponse>({
    queryKey: ["me"],
    queryFn: () => authApi.me(""),
    staleTime: 5 * 60 * 1000,
    retry: false,
  });
}
