import { useEffect, useState, type FormEvent } from "react";
import { ArrowRight, Eye, EyeOff, Lock, Mail, ShieldCheck, UserCheck, X } from "lucide-react";
import { gatewayApi } from "../../api/client";
import { useAuthStore } from "../../store/authStore";
import { useWorkspaceStore } from "../../store/workspaceStore";
import { BrandMark } from "../brand/BrandMark";

export interface AuthModalProps {
  open: boolean;
  initialMode?: "login" | "register";
  notice?: string;
  onClose: () => void;
  onSuccess: (mode?: "login" | "register") => void;
}

const QUICK_WORKSPACES = [
  { label: "Founder · 18h/wk", email: "startup@greenlight.edu", pass: "Pass1234!" },
  { label: "Indie Builder · 10h/wk", email: "portfolio@greenlight.edu", pass: "Pass1234!" },
  { label: "Sprint Team · 8h/wk", email: "course@greenlight.edu", pass: "Pass1234!" },
];

function GoogleEmblem() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">
      <path
        fill="#4285F4"
        d="M23.745 12.27c0-.7-.06-1.4-.19-2.07H12v4.51h6.6c-.29 1.52-1.14 2.82-2.4 3.68v3.05h3.88c2.27-2.09 3.665-5.17 3.665-9.17Z"
      />
      <path
        fill="#34A853"
        d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.88-3.05c-1.08.72-2.45 1.16-4.05 1.16-3.12 0-5.77-2.11-6.72-4.96H1.29v3.14C3.26 21.3 7.31 24 12 24Z"
      />
      <path
        fill="#FBBC05"
        d="M5.28 14.24c-.24-.72-.38-1.49-.38-2.24s.14-1.52.38-2.24V6.62H1.29C.47 8.24 0 10.06 0 12s.47 3.76 1.29 5.38l3.99-3.14Z"
      />
      <path
        fill="#EA4335"
        d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.31 0 3.26 2.7 1.29 6.62l3.99 3.14c.95-2.85 3.6-4.96 6.72-4.96Z"
      />
    </svg>
  );
}

export function AuthModal({
  open,
  initialMode = "login",
  notice,
  onClose,
  onSuccess,
}: AuthModalProps) {
  const setSession = useAuthStore((s) => s.setSession);
  const setErrorMsg = useWorkspaceStore((s) => s.setErrorMsg);
  const setStatusMsg = useWorkspaceStore((s) => s.setStatusMsg);

  const [authMode, setAuthMode] = useState<"login" | "register">(initialMode);
  const [email, setEmail] = useState(initialMode === "login" ? "startup@greenlight.edu" : "");
  const [password, setPassword] = useState(initialMode === "login" ? "Pass1234!" : "");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [localError, setLocalError] = useState("");
  const [ssoInfo, setSsoInfo] = useState("");

  useEffect(() => {
    if (open) {
      setAuthMode(initialMode);
      setLocalError("");
      setSsoInfo("");
      setConfirmPassword("");
      setShowPassword(false);
      setShowConfirmPassword(false);
      if (initialMode === "register") {
        setEmail("");
        setPassword("");
      } else {
        setEmail((prev) => prev || "startup@greenlight.edu");
        setPassword((prev) => prev || "Pass1234!");
      }
    }
  }, [open, initialMode]);

  function handleModeChange(nextMode: "login" | "register") {
    setAuthMode(nextMode);
    setLocalError("");
    setSsoInfo("");
    setConfirmPassword("");
    if (nextMode === "register") {
      if (email === "startup@greenlight.edu" && password === "Pass1234!") {
        setEmail("");
        setPassword("");
      }
    } else if (!email && !password) {
      setEmail("startup@greenlight.edu");
      setPassword("Pass1234!");
    }
  }

  if (!open) return null;

  function handleGoogleSSO() {
    setLocalError("");
    const rawId = window.__APP_CONFIG__?.GOOGLE_CLIENT_ID;
    const clientId = rawId && !rawId.includes("${") ? rawId.trim() : "";
    if (clientId) {
      const redirectUri = encodeURIComponent(window.location.origin);
      window.location.assign(
        `https://accounts.google.com/o/oauth2/v2/auth?client_id=${encodeURIComponent(clientId)}&redirect_uri=${redirectUri}&response_type=token&scope=openid%20email%20profile&prompt=select_account`,
      );
      return;
    }
    setSsoInfo(
      "Google Single Sign-On activates once OAuth client credentials are connected. Sign in with your email or choose an instant demo workspace below.",
    );
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setLocalError("");
    setSsoInfo("");
    setErrorMsg("");

    const cleanEmail = email.trim();
    if (authMode === "register") {
      if (password.length < 8) {
        setLocalError("Password must be at least 8 characters.");
        return;
      }
      if (password !== confirmPassword) {
        setLocalError("Passwords do not match.");
        return;
      }
    }

    setSubmitting(true);
    try {
      const res =
        authMode === "register"
          ? await gatewayApi.register({
              email: cleanEmail,
              password,
            })
          : await gatewayApi.login(cleanEmail, password);

      setSession(res.data);
      setStatusMsg(
        authMode === "register"
          ? "Workspace created — complete your builder profile setup."
          : `Welcome back, ${res.data.user.display_name}`,
      );
      onSuccess(authMode);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Authentication failed";
      setLocalError(msg);
      setErrorMsg(msg);
    } finally {
      setSubmitting(false);
    }
  }

  const inputBase =
    "w-full h-10 px-3.5 rounded-xl border border-[var(--border)] bg-[#06070d] text-sm text-[var(--foreground)] placeholder:text-[var(--muted-foreground)]/65 transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)] focus-visible:border-[var(--primary)]";

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Account Authentication"
      className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-4 bg-black/75 backdrop-blur-md overflow-hidden"
    >
      <div
        className="animate-scale-in obsidian-card w-full max-w-lg h-[580px] max-h-[calc(100dvh-1.5rem)] flex flex-col rounded-3xl overflow-hidden relative"
      >
        {/* Subtle electric blue radial halo */}
        <div
          className="pointer-events-none absolute -top-24 left-1/2 -translate-x-1/2 w-80 h-44 rounded-full opacity-40 blur-3xl"
          style={{ background: "var(--primary)" }}
          aria-hidden="true"
        />

        {/* Top Modal Header */}
        <div className="relative shrink-0 px-5 sm:px-6 pt-4 pb-3.5 border-b border-[var(--border)] flex items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <BrandMark compact size="sm" />
            <div className="min-w-0">
              <h2 className="text-lg font-extrabold tracking-tight text-[var(--foreground)] leading-tight truncate">
                {authMode === "register" ? "Create your account" : "Welcome back"}
              </h2>
              <p className="text-xs text-[var(--muted-foreground)] mt-0.5 truncate">
                {authMode === "register"
                  ? "Create your account, then personalize your profile inside."
                  : "Sign in to access live validation & scope simulation."}
              </p>
            </div>
          </div>
          <button
            type="button"
            aria-label="Close authentication dialog"
            onClick={onClose}
            className="shrink-0 p-2 rounded-xl border border-[var(--border)] bg-[#080912] text-[var(--muted-foreground)] hover:text-[var(--foreground)] hover:border-[var(--border-strong)] transition cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)]"
          >
            <X className="w-4 h-4" aria-hidden="true" />
          </button>
        </div>

        <div className="relative flex-1 overflow-hidden px-5 sm:px-6 py-4 flex flex-col justify-between gap-3">
          <div className="space-y-3 min-w-0">
          {/* Mode Tabs */}
          <div
            role="tablist"
            aria-label="Authentication mode"
            className="grid grid-cols-2 p-1 rounded-2xl bg-[#070810] border border-[var(--border)]"
          >
            {(
              [
                { id: "login", label: "Sign In" },
                { id: "register", label: "Create Account" },
              ] as const
            ).map((tab) => {
              const active = authMode === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => handleModeChange(tab.id)}
                  className="h-9 rounded-xl text-xs font-bold transition-all cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)]"
                  style={{
                    background: active
                      ? "linear-gradient(135deg, rgba(37,99,235,0.42), rgba(29,78,216,0.22))"
                      : "transparent",
                    color: active ? "#ffffff" : "var(--muted-foreground)",
                    border: active ? "1px solid rgba(96,165,250,0.68)" : "1px solid transparent",
                    boxShadow: active ? "0 0 16px -4px rgba(59,130,246,0.55)" : "none",
                  }}
                >
                  {tab.label}
                </button>
              );
            })}
          </div>

          {notice && (
            <div className="rounded-xl px-3.5 py-2 text-xs font-medium bg-[var(--secondary)] border border-[var(--border)] flex items-center gap-2 text-[var(--foreground)]">
              <ShieldCheck className="w-3.5 h-3.5 text-[var(--accent)] shrink-0" aria-hidden="true" />
              <span className="truncate">{notice}</span>
            </div>
          )}

          {localError && (
            <div
              role="alert"
              className="rounded-xl px-3.5 py-2 text-xs font-semibold border border-[var(--verdict-nogo)]/40"
              style={{ backgroundColor: "var(--verdict-nogo-bg)", color: "var(--verdict-nogo)" }}
            >
              {localError}
            </div>
          )}

          {ssoInfo && (
            <div className="rounded-xl px-3.5 py-2 text-xs font-medium border border-[var(--verdict-pivot)]/35 bg-[var(--verdict-pivot-bg)] text-[var(--verdict-pivot)]">
              {ssoInfo}
            </div>
          )}

          {/* Google SSO Button */}
          <button
            type="button"
            onClick={handleGoogleSSO}
            className="btn-glass-pill w-full h-10 px-4 rounded-xl text-xs font-bold flex items-center justify-center gap-2.5 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)]"
          >
            <GoogleEmblem />
            <span>{authMode === "register" ? "Sign up with Google" : "Continue with Google"}</span>
          </button>

          <div className="relative flex items-center justify-center">
            <div className="w-full border-t border-[var(--border)]" />
            <span className="px-3 text-[10px] font-semibold uppercase tracking-wider text-[var(--muted-foreground)] bg-[#0c0d17] whitespace-nowrap">
              or continue with email
            </span>
            <div className="w-full border-t border-[var(--border)]" />
          </div>

          {/* Form */}
          <form onSubmit={handleSubmit} className="space-y-3">
            <div className="space-y-2.5">
              <div className="space-y-1">
                <label htmlFor="auth-email" className="block text-xs font-semibold text-[var(--foreground)]">
                  Work or Personal Email
                </label>
                <div className="relative">
                  <Mail
                    className="w-4 h-4 text-[var(--muted-foreground)] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none"
                    aria-hidden="true"
                  />
                  <input
                    id="auth-email"
                    required
                    type="email"
                    autoComplete="email"
                    placeholder="Email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className={`${inputBase} pl-10`}
                  />
                </div>
              </div>

              <div className="space-y-1">
                <label htmlFor="auth-password" className="block text-xs font-semibold text-[var(--foreground)]">
                  Password
                </label>
                <div className="relative">
                  <Lock
                    className="w-4 h-4 text-[var(--muted-foreground)] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none"
                    aria-hidden="true"
                  />
                  <input
                    id="auth-password"
                    required
                    type={showPassword ? "text" : "password"}
                    autoComplete={authMode === "login" ? "current-password" : "new-password"}
                    placeholder="Minimum 8 characters"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className={`${inputBase} pl-10 pr-11`}
                  />
                  <button
                    type="button"
                    aria-label={showPassword ? "Hide password" : "Show password"}
                    onClick={() => setShowPassword((prev) => !prev)}
                    className="absolute right-2.5 top-1/2 -translate-y-1/2 p-1.5 rounded-lg text-[var(--muted-foreground)] hover:text-[var(--foreground)] hover:bg-[var(--secondary)] transition cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)]"
                  >
                    {showPassword ? (
                      <EyeOff className="w-4 h-4" aria-hidden="true" />
                    ) : (
                      <Eye className="w-4 h-4" aria-hidden="true" />
                    )}
                  </button>
                </div>
              </div>

              {authMode === "register" && (
                <div className="space-y-1">
                  <label htmlFor="auth-confirm-password" className="block text-xs font-semibold text-[var(--foreground)]">
                    Confirm Password
                  </label>
                  <div className="relative">
                    <Lock
                      className="w-4 h-4 text-[var(--muted-foreground)] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none"
                      aria-hidden="true"
                    />
                    <input
                      id="auth-confirm-password"
                      required
                      type={showConfirmPassword ? "text" : "password"}
                      autoComplete="new-password"
                      placeholder="Re-enter password"
                      value={confirmPassword}
                      onChange={(e) => setConfirmPassword(e.target.value)}
                      className={`${inputBase} pl-10 pr-11`}
                    />
                    <button
                      type="button"
                      aria-label={showConfirmPassword ? "Hide confirm password" : "Show confirm password"}
                      onClick={() => setShowConfirmPassword((prev) => !prev)}
                      className="absolute right-2.5 top-1/2 -translate-y-1/2 p-1.5 rounded-lg text-[var(--muted-foreground)] hover:text-[var(--foreground)] hover:bg-[var(--secondary)] transition cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)]"
                    >
                      {showConfirmPassword ? (
                        <EyeOff className="w-4 h-4" aria-hidden="true" />
                      ) : (
                        <Eye className="w-4 h-4" aria-hidden="true" />
                      )}
                    </button>
                  </div>
                </div>
              )}
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="btn-cobalt-glow w-full h-10 px-5 rounded-xl text-xs font-bold inline-flex items-center justify-center gap-2 cursor-pointer disabled:opacity-60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)]"
            >
              <span>
                {submitting
                  ? authMode === "register"
                    ? "Creating account..."
                    : "Signing in..."
                  : authMode === "register"
                    ? "Create Account & Continue"
                    : "Sign In to Workspace"}
              </span>
              <ArrowRight className="w-4 h-4" aria-hidden="true" />
            </button>

            {authMode === "register" && (
              <p className="text-[11px] text-center text-[var(--muted-foreground)]">
                Profile details, skills, and launch goals are configured right after sign-in.
              </p>
            )}
          </form>
          </div>

          {/* Instant Demo Presets */}
          {authMode === "login" && (
            <div className="rounded-2xl p-3 bg-[#080912] border border-[var(--border)] space-y-1.5 shrink-0">
              <div className="flex items-center justify-between text-[11px] font-bold text-[var(--foreground)]">
                <span className="inline-flex items-center gap-1.5">
                  <UserCheck className="w-3.5 h-3.5 text-[var(--accent)]" aria-hidden="true" />
                  Instant Demo Workspaces
                </span>
                <span className="font-mono text-[var(--muted-foreground)]">1-click fill</span>
              </div>
              <div className="grid grid-cols-3 gap-1.5">
                {QUICK_WORKSPACES.map((demo) => {
                  const selected = email === demo.email;
                  return (
                    <button
                      key={demo.email}
                      type="button"
                      onClick={() => {
                        setEmail(demo.email);
                        setPassword(demo.pass);
                        setLocalError("");
                      }}
                      className="px-2 py-1.5 rounded-xl text-[10.5px] font-semibold border transition cursor-pointer truncate focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)]"
                      style={{
                        backgroundColor: selected ? "rgba(37,99,235,0.28)" : "#0d0f1b",
                        borderColor: selected ? "#60a5fa" : "var(--border)",
                        color: selected ? "#ffffff" : "var(--muted-foreground)",
                        boxShadow: selected ? "0 0 12px -3px rgba(59,130,246,0.55)" : "none",
                      }}
                    >
                      {demo.label}
                    </button>
                  );
                })}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
