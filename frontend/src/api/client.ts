import { useAuthStore } from "../store/authStore";
import { useWorkspaceStore } from "../store/workspaceStore";
import type {
  AgentOpsSummary,
  ApiEnvelope,
  AuthSessionPayload,
  AuthUserInfo,
  ChallengeOutcome,
  DimensionName,
  DimensionScore,
  EvidenceItem,
  IdeaSummary,
  NicheCluster,
  RagOpsSummary,
  StabilityType,
  StudentProfile,
  VerdictResult,
  VerdictType,
} from "../types/domain";
import type { RunTraceSummary } from "../types/workflow";

declare global {
  interface Window {
    __APP_CONFIG__?: {
      API_BASE_URL?: string;
      GOOGLE_CLIENT_ID?: string;
    };
  }
}

export function getApiBaseUrl(): string {
  const runtimeUrl = window.__APP_CONFIG__?.API_BASE_URL;
  if (runtimeUrl && !runtimeUrl.includes("${")) {
    return runtimeUrl.replace(/\/+$/, "");
  }
  return "http://localhost:8000";
}

const PUBLIC_AUTH_PATHS = new Set(["/auth/login", "/auth/register", "/auth/google", "/auth/refresh"]);
let inFlightRefresh: Promise<string | null> | null = null;

export function clearAllClientState(): void {
  useAuthStore.getState().clearSession();
  useWorkspaceStore.getState().resetWorkspace();
}

/**
 * Single-flight refresh lock: ensures concurrent 401 failures send only ONE
 * /auth/refresh request since refresh tokens are single-use and rotated server-side.
 */
export async function refreshSessionTokens(): Promise<string | null> {
  if (inFlightRefresh) {
    return inFlightRefresh;
  }

  const refreshToken = useAuthStore.getState().refreshToken;
  if (!refreshToken) {
    clearAllClientState();
    return null;
  }

  inFlightRefresh = (async () => {
    try {
      const resp = await fetch(`${getApiBaseUrl()}/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refreshToken }),
      });
      if (!resp.ok) {
        clearAllClientState();
        return null;
      }
      const envelope = (await resp.json()) as ApiEnvelope<AuthSessionPayload>;
      if (!envelope.success || !envelope.data?.access_token || !envelope.data?.refresh_token) {
        clearAllClientState();
        return null;
      }
      useAuthStore.getState().setSession(envelope.data);
      return envelope.data.access_token;
    } catch {
      clearAllClientState();
      return null;
    } finally {
      inFlightRefresh = null;
    }
  })();

  return inFlightRefresh;
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
  _retryAttempted = false,
): Promise<ApiEnvelope<T>> {
  const isPublicAuth = PUBLIC_AUTH_PATHS.has(path);
  const accessToken = useAuthStore.getState().accessToken;
  const headers = new Headers(options.headers);
  if (!headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }
  if (!isPublicAuth && accessToken) {
    headers.set("Authorization", `Bearer ${accessToken}`);
  }

  const resp = await fetch(`${getApiBaseUrl()}${path}`, { ...options, headers });

  if (resp.status === 401 && !isPublicAuth && !_retryAttempted) {
    const newAccessToken = await refreshSessionTokens();
    if (newAccessToken) {
      return apiRequest<T>(path, options, true);
    }
  }

  const json = (await resp.json()) as ApiEnvelope<T>;
  const cacheHit = resp.headers.get("X-Cache-Hit") === "true";

  if (!resp.ok || !json.success) {
    if (resp.status === 401 && !isPublicAuth) {
      clearAllClientState();
    }
    throw new Error(json.message || `Request failed (${resp.status})`);
  }

  return { ...json, cacheHit };
}

export async function streamRunEventsWithAuth(
  runId: string,
  onEvent: (line: string) => void,
  onDone: () => void,
  signal?: AbortSignal,
): Promise<void> {
  const token = useAuthStore.getState().accessToken;
  if (!token) {
    onDone();
    return;
  }

  let resp: Response;
  try {
    resp = await fetch(`${getApiBaseUrl()}/runs/${runId}/events`, {
      headers: { Authorization: `Bearer ${token}` },
      signal,
    });
    if (resp.status === 401) {
      const rotated = await refreshSessionTokens();
      if (rotated) {
        resp = await fetch(`${getApiBaseUrl()}/runs/${runId}/events`, {
          headers: { Authorization: `Bearer ${rotated}` },
          signal,
        });
      }
    }
  } catch {
    onDone();
    return;
  }

  if (!resp.ok || !resp.body) {
    onDone();
    return;
  }

  const reader = resp.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() ?? "";
      for (const line of lines) {
        if (line.startsWith("data:")) {
          onEvent(line.slice(5).trim());
        }
      }
    }
  } catch {
    // Graceful exit when stream aborted after request completion
  } finally {
    onDone();
  }
}

export interface IdeaVersionRecord {
  version_id?: string;
  version_num: number;
  pitch_text?: string;
  applied_whatif_change?: string | null;
  verdict: VerdictResult | VerdictType | null;
  stability?: StabilityType | null;
  score?: number | null;
  confidence?: number | null;
  dimensions?: Array<{
    dimension: DimensionName;
    score: number;
    confidence?: number;
    reason?: string;
  }>;
}

/** Normalize either flat M2 version rows or full VerdictResult payloads into VerdictResult. */
export function normalizeVersionToVerdict(
  ideaId: string,
  row: IdeaVersionRecord | null | undefined,
): VerdictResult | null {
  if (!row || !row.verdict) return null;
  if (typeof row.verdict === "object") {
    return row.verdict;
  }
  const scores: DimensionScore[] = (row.dimensions ?? []).map((d) => ({
    dimension: d.dimension,
    score: Number(d.score ?? 0),
    confidence: Number(d.confidence ?? 0.8),
    evidence_ids: [],
    features: {},
    reason: d.reason ?? "",
    rubric_version: "r1",
    model: "m10",
  }));
  return {
    idea_id: ideaId,
    version: Number(row.version_num ?? 1),
    run_id: row.version_id ?? ideaId,
    verdict: row.verdict,
    stability: row.stability ?? "BORDERLINE",
    score: Number(row.score ?? 0),
    confidence: Number(row.confidence ?? 0.8),
    gates: { evidence: "pass", feasibility: "pass", risk: "pass", duplicate: "pass" },
    gate_details: [],
    weights: {},
    thresholds: {},
    scores,
    weakest_dimension: null,
    insufficiency_reason: null,
    what_would_make_go: [],
    sensitivity: { runs: 0, flipped: 0, flip_triggers: [] },
    versions: { engine: "m11@v1", rubrics: "r1" },
  };
}

export const gatewayApi = {
  register: (payload: Record<string, unknown>) =>
    apiRequest<AuthSessionPayload>("/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  login: (email: string, password: string) =>
    apiRequest<AuthSessionPayload>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  googleLogin: (payload: { id_token?: string; access_token?: string; goal?: string }) =>
    apiRequest<AuthSessionPayload>("/auth/google", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  me: () =>
    apiRequest<{
      user: AuthUserInfo;
      profile_version_id: string | null;
      profile: StudentProfile | null;
    }>("/auth/me"),
  logout: async () => {
    const { accessToken, refreshToken } = useAuthStore.getState();
    try {
      if (accessToken) {
        await fetch(`${getApiBaseUrl()}/auth/logout`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${accessToken}`,
          },
          body: JSON.stringify({ refresh_token: refreshToken }),
        });
      }
    } catch {
      // Best-effort server blacklist; local Zustand/storage purge always executes below
    } finally {
      clearAllClientState();
    }
  },
  getProfile: () =>
    apiRequest<{ user?: AuthUserInfo; profile_version_id: string; profile: StudentProfile }>(
      "/profile",
    ),
  updateProfile: (
    payload: Omit<StudentProfile, "user_id" | "profile_version"> & { display_name?: string },
  ) =>
    apiRequest<{ user?: AuthUserInfo; profile_version_id: string; profile: StudentProfile }>(
      "/profile",
      {
        method: "PUT",
        body: JSON.stringify(payload),
      },
    ),
  discover: (niche_wish: string, max_candidates = 3) =>
    apiRequest<{
      run_id: string;
      ranked_ideas: Array<{
        idea_id: string;
        title: string;
        pitch_text: string;
        verdict: VerdictResult;
      }>;
      dropped_by_skeptic: Array<{ title: string; reason: string }>;
      debate_log?: Array<Record<string, unknown>>;
    }>("/discover", {
      method: "POST",
      body: JSON.stringify({ niche_wish, max_candidates }),
    }),
  validate: (payload: Record<string, unknown>) =>
    apiRequest<{
      run_id: string;
      idea_id?: string;
      status: string;
      cache_hit?: boolean;
      clarifications?: Array<{ key: string; question: string; dimension: string; rationale: string }>;
      approval?: { action: string; estimated_cost_usd: number; message: string };
      verdict?: VerdictResult;
      evidence?: EvidenceItem[];
      scout_evidence?: EvidenceItem[];
      scout_counts?: Record<string, number>;
    }>("/validate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  answerClarification: (runId: string, answers: Record<string, string>) =>
    apiRequest<{
      run_id: string;
      idea_id: string;
      status: string;
      verdict?: VerdictResult;
      evidence?: EvidenceItem[];
      scout_evidence?: EvidenceItem[];
      scout_counts?: Record<string, number>;
      approval?: { action: string; estimated_cost_usd: number; message: string };
    }>(`/runs/${runId}/answer`, {
      method: "POST",
      body: JSON.stringify({ answers }),
    }),
  approveBudget: (runId: string, approved: boolean) =>
    apiRequest<{
      run_id: string;
      status: string;
      verdict?: VerdictResult;
      evidence?: EvidenceItem[];
      scout_evidence?: EvidenceItem[];
      scout_counts?: Record<string, number>;
      reason?: string;
    }>(
      `/runs/${runId}/approve`,
      {
        method: "POST",
        body: JSON.stringify({ approved }),
      },
    ),
  challengeClaim: (
    ideaId: string,
    dimension: DimensionName,
    claimText: string,
    counterHint: string,
  ) =>
    apiRequest<ChallengeOutcome>(`/ideas/${ideaId}/challenge`, {
      method: "POST",
      body: JSON.stringify({ dimension, claim_text: claimText, counter_hint: counterHint }),
    }),
  applyWhatIf: (ideaId: string, target_dimension: DimensionName, proposed_change: string) =>
    apiRequest<{ idea_id: string; version: number; verdict: VerdictResult }>(
      `/ideas/${ideaId}/whatif`,
      {
        method: "POST",
        body: JSON.stringify({ target_dimension, proposed_change }),
      },
    ),
  listIdeas: () => apiRequest<IdeaSummary[]>("/ideas"),
  getVersions: (ideaId: string) => apiRequest<IdeaVersionRecord[]>(`/ideas/${ideaId}/versions`),
  compareIdeas: (ideaA: string, ideaB: string) =>
    apiRequest<{
      idea_a: {
        idea_id: string;
        latest: IdeaVersionRecord | null;
      };
      idea_b: {
        idea_id: string;
        latest: IdeaVersionRecord | null;
      };
    }>(`/compare?idea_a=${encodeURIComponent(ideaA)}&idea_b=${encodeURIComponent(ideaB)}`),
  listNiches: () => apiRequest<NicheCluster[]>("/niches"),
  searchKb: (q: string, opts?: { source?: string; niche?: string }) => {
    const params = new URLSearchParams({ q });
    if (opts?.source) params.set("source", opts.source);
    if (opts?.niche) params.set("niche", opts.niche);
    return apiRequest<EvidenceItem[]>(`/kb/search?${params.toString()}`);
  },
  getAgentOps: () => apiRequest<AgentOpsSummary>("/agentops/summary"),
  runAgentOpsEval: () =>
    apiRequest<NonNullable<AgentOpsSummary["latest_eval"]>>("/agentops/eval", {
      method: "POST",
    }),
  computeDrift: () =>
    apiRequest<NonNullable<AgentOpsSummary["latest_drift"]>>("/agentops/drift", {
      method: "POST",
    }),
  refreshLiveScouts: () =>
    apiRequest<{
      scout: { counts: Record<string, number>; errors: Record<string, string>; total_fetched: number };
      ingest: Record<string, unknown>;
      drift: NonNullable<AgentOpsSummary["latest_drift"]>;
    }>("/scouts/refresh", { method: "POST" }),
  getRagOps: () => apiRequest<RagOpsSummary>("/kb/ragops"),
  runRagOpsEval: () =>
    apiRequest<NonNullable<RagOpsSummary["latest_eval"]>>("/kb/ragops/eval", { method: "POST" }),
  getRunTrace: (runId: string) => apiRequest<RunTraceSummary>(`/runs/${runId}/trace`),
};
