"use client";

import { useQuery } from "@tanstack/react-query";
import { analyticsApi, type DashboardResponse } from "@/lib/api";

export function useDashboard(params?: {
  from_date?: string;
  to_date?: string;
  branch_id?: string;
}) {
  return useQuery<DashboardResponse>({
    queryKey: ["dashboard", params],
    queryFn: () => analyticsApi.dashboard("", params),
  });
}
