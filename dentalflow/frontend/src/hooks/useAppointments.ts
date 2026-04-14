"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  appointmentsApi,
  type AppointmentResponse,
  type AppointmentCreate,
  type AppointmentReschedule,
  type SlotResponse,
} from "@/lib/api";

export function useAppointments(
  params?: {
    doctor_id?: string;
    branch_id?: string;
    client_id?: string;
    status?: string;
    from_date?: string;
    to_date?: string;
    page?: number;
    size?: number;
  },
  options?: { enabled?: boolean }
) {
  return useQuery<AppointmentResponse[]>({
    queryKey: ["appointments", params],
    queryFn: () => appointmentsApi.list("", params),
    enabled: options?.enabled ?? true,
  });
}

export function useAppointment(appointmentId: string | null) {
  return useQuery({
    queryKey: ["appointment", appointmentId],
    queryFn: () =>
      appointmentId ? appointmentsApi.get("", appointmentId) : Promise.reject(new Error("No id")),
    enabled: !!appointmentId,
  });
}

export function useSlots(params?: {
  doctor_id?: string;
  branch_id?: string;
  service_id?: string;
  from_date?: string;
  to_date?: string;
}) {
  return useQuery<SlotResponse[]>({
    queryKey: ["slots", params],
    queryFn: () => appointmentsApi.slots("", params),
    enabled: !!(params?.from_date && params?.to_date),
  });
}

export function useCreateAppointmentMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (data: AppointmentCreate) => appointmentsApi.create("", data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["appointments"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });
}

export function useCancelAppointmentMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ appointmentId, reason }: { appointmentId: string; reason: string }) =>
      appointmentsApi.cancel("", appointmentId, { reason }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["appointments"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });
}

export function useRescheduleAppointmentMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ appointmentId, data }: { appointmentId: string; data: AppointmentReschedule }) =>
      appointmentsApi.reschedule("", appointmentId, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["appointments"] });
    },
  });
}

export function useCompleteAppointmentMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (appointmentId: string) => appointmentsApi.complete("", appointmentId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["appointments"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });
}

export function useMarkNoShowAppointmentMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (appointmentId: string) => appointmentsApi.noShow("", appointmentId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["appointments"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });
}
