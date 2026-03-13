import { create } from "zustand";
import type { SlotResponse, AppointmentResponse, AppointmentCreate } from "@/lib/api";

interface AppointmentState {
  slots: SlotResponse[];
  appointments: AppointmentResponse[];
  selectedSlot: SlotResponse | null;
  bookingFlow: Partial<AppointmentCreate> | null;
  setSlots: (list: SlotResponse[]) => void;
  setAppointments: (list: AppointmentResponse[]) => void;
  setSelectedSlot: (s: SlotResponse | null) => void;
  setBookingFlow: (data: Partial<AppointmentCreate> | null) => void;
  reset: () => void;
}

const initialState = {
  slots: [],
  appointments: [],
  selectedSlot: null,
  bookingFlow: null,
};

export const useAppointmentStore = create<AppointmentState>((set) => ({
  ...initialState,
  setSlots: (list) => set({ slots: list }),
  setAppointments: (list) => set({ appointments: list }),
  setSelectedSlot: (s) => set({ selectedSlot: s }),
  setBookingFlow: (data) => set({ bookingFlow: data }),
  reset: () => set(initialState),
}));
