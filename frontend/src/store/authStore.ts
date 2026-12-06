import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";
import type { AuthSessionPayload, AuthUserInfo, StudentProfile } from "../types/domain";

export const AUTH_STORAGE_KEY = "greenlight-auth-storage";

export interface AuthState {
  accessToken: string | null;
  refreshToken: string | null;
  accessExpiresAt: number | null;
  user: AuthUserInfo | null;
  profile: StudentProfile | null;
  profileVersionId: string | null;
  isAuthenticated: boolean;
  setSession: (payload: AuthSessionPayload) => void;
  setUserProfile: (payload: {
    user?: AuthUserInfo | null;
    profile: StudentProfile | null;
    profileVersionId?: string | null;
  }) => void;
  clearSession: () => void;
}

const INITIAL_AUTH_DATA = {
  accessToken: null,
  refreshToken: null,
  accessExpiresAt: null,
  user: null,
  profile: null,
  profileVersionId: null,
  isAuthenticated: false,
};

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      ...INITIAL_AUTH_DATA,
      setSession: (payload) => {
        const ttlMs = (payload.expires_in ?? 900) * 1000;
        set({
          accessToken: payload.access_token,
          refreshToken: payload.refresh_token,
          accessExpiresAt: Date.now() + ttlMs,
          user: payload.user,
          profile: payload.profile,
          profileVersionId: payload.profile_version_id,
          isAuthenticated: Boolean(payload.access_token && payload.refresh_token),
        });
      },
      setUserProfile: ({ user, profile, profileVersionId }) =>
        set((state) => ({
          user: user !== undefined ? user : state.user,
          profile,
          profileVersionId:
            profileVersionId !== undefined ? profileVersionId : state.profileVersionId,
        })),
      clearSession: () => {
        set({ ...INITIAL_AUTH_DATA });
        try {
          localStorage.removeItem(AUTH_STORAGE_KEY);
          localStorage.removeItem("ideapulse_jwt");
        } catch {
          // Safe fallback in restricted test/SSR storage contexts
        }
      },
    }),
    {
      name: AUTH_STORAGE_KEY,
      storage: createJSONStorage(() => localStorage),
      partialize: (state) => ({
        accessToken: state.accessToken,
        refreshToken: state.refreshToken,
        accessExpiresAt: state.accessExpiresAt,
        user: state.user,
        profile: state.profile,
        profileVersionId: state.profileVersionId,
        isAuthenticated: state.isAuthenticated,
      }),
    },
  ),
);
