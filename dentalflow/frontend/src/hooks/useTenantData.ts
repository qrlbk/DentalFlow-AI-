"use client";

import { useQuery } from "@tanstack/react-query";
import { useAuthStore } from "@/stores/authStore";
import {
  tenantApi,
  type ClinicResponse,
  type BranchResponse,
  type DoctorResponse,
  type ServiceResponse,
  type ScenarioResponse,
  type TenantMeResponse,
  type WorkingHoursResponse,
} from "@/lib/api";

export function useTenantMe() {
  const token = useAuthStore((s) => s.accessToken);
  return useQuery<TenantMeResponse>({
    queryKey: ["tenant", "me"],
    queryFn: () => tenantApi.me(token || ""),
    enabled: !!token,
  });
}

export function useClinics() {
  const token = useAuthStore((s) => s.accessToken);
  return useQuery<ClinicResponse[]>({
    queryKey: ["tenant", "clinics"],
    queryFn: () => tenantApi.clinics(token || ""),
    enabled: !!token,
  });
}

export function useBranches(clinicId?: string) {
  const token = useAuthStore((s) => s.accessToken);
  return useQuery<BranchResponse[]>({
    queryKey: ["tenant", "branches", clinicId],
    queryFn: () => tenantApi.branches(token || "", clinicId),
    enabled: !!token,
  });
}

export function useDoctors() {
  const token = useAuthStore((s) => s.accessToken);
  return useQuery<DoctorResponse[]>({
    queryKey: ["tenant", "doctors"],
    queryFn: () => tenantApi.doctors(token || ""),
    enabled: !!token,
  });
}

export function useServices() {
  const token = useAuthStore((s) => s.accessToken);
  return useQuery<ServiceResponse[]>({
    queryKey: ["tenant", "services"],
    queryFn: () => tenantApi.services(token || ""),
    enabled: !!token,
  });
}

export function useScenarios() {
  const token = useAuthStore((s) => s.accessToken);
  return useQuery<ScenarioResponse[]>({
    queryKey: ["tenant", "scenarios"],
    queryFn: () => tenantApi.scenarios(token || ""),
    enabled: !!token,
  });
}

export interface ServiceAvailabilityItem {
  service_id: string;
  doctor_id: string;
  branch_id: string;
}

export function useServiceAvailability(params?: {
  service_id?: string;
  doctor_id?: string;
  branch_id?: string;
}) {
  const token = useAuthStore((s) => s.accessToken);
  return useQuery<ServiceAvailabilityItem[]>({
    queryKey: ["tenant", "serviceAvailability", params],
    queryFn: () => tenantApi.serviceAvailability(token || "", params),
    enabled: !!token,
  });
}

export function useWorkingHours(params?: { doctor_id?: string; branch_id?: string }) {
  const token = useAuthStore((s) => s.accessToken);
  return useQuery<WorkingHoursResponse[]>({
    queryKey: ["tenant", "workingHours", params],
    queryFn: () => tenantApi.workingHours(token || "", params),
    enabled: !!token,
  });
}
