"use client";

import { useQuery } from "@tanstack/react-query";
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
  return useQuery<TenantMeResponse>({
    queryKey: ["tenant", "me"],
    queryFn: () => tenantApi.me(""),
  });
}

export function useClinics() {
  return useQuery<ClinicResponse[]>({
    queryKey: ["tenant", "clinics"],
    queryFn: () => tenantApi.clinics(""),
  });
}

export function useBranches(clinicId?: string) {
  return useQuery<BranchResponse[]>({
    queryKey: ["tenant", "branches", clinicId],
    queryFn: () => tenantApi.branches("", clinicId),
  });
}

export function useDoctors() {
  return useQuery<DoctorResponse[]>({
    queryKey: ["tenant", "doctors"],
    queryFn: () => tenantApi.doctors(""),
  });
}

export function useServices() {
  return useQuery<ServiceResponse[]>({
    queryKey: ["tenant", "services"],
    queryFn: () => tenantApi.services(""),
  });
}

export function useScenarios() {
  return useQuery<ScenarioResponse[]>({
    queryKey: ["tenant", "scenarios"],
    queryFn: () => tenantApi.scenarios(""),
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
  return useQuery<ServiceAvailabilityItem[]>({
    queryKey: ["tenant", "serviceAvailability", params],
    queryFn: () => tenantApi.serviceAvailability("", params),
  });
}

export function useWorkingHours(params?: { doctor_id?: string; branch_id?: string }) {
  return useQuery<WorkingHoursResponse[]>({
    queryKey: ["tenant", "workingHours", params],
    queryFn: () => tenantApi.workingHours("", params),
  });
}
