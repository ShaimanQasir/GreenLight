import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuthStore } from "../store/authStore";

export interface AuthRedirectState {
  authRequired?: boolean;
  from?: string;
}

/**
 * Route-level authentication middleware:
 * Unauthenticated visitors can only view the public Landing Page (`/`);
 * any attempt to access protected routes redirects to `/` and prompts login.
 */
export function RequireAuth() {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  const accessToken = useAuthStore((s) => s.accessToken);
  const location = useLocation();

  if (!isAuthenticated || !accessToken) {
    const redirectState: AuthRedirectState = {
      authRequired: true,
      from: `${location.pathname}${location.search}`,
    };
    return <Navigate to="/" replace state={redirectState} />;
  }

  return <Outlet />;
}
