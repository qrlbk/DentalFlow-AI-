import { create } from "zustand";

/**
 * Auth tokens are issued as httpOnly cookies by the API.
 * In-memory values mirror the login response for the current SPA session only (not persisted)
 * to avoid storing credentials in localStorage.
 */
interface AuthState {
  accessToken: string | null;
  refreshToken: string | null;
  setTokens: (access: string, refresh: string) => void;
  logout: () => void;
}

export const useAuthStore = create<AuthState>()((set) => ({
  accessToken: null,
  refreshToken: null,
  setTokens: (access, refresh) => set({ accessToken: access, refreshToken: refresh }),
  logout: () => set({ accessToken: null, refreshToken: null }),
}));
