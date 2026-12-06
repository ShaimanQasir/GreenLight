export type GoalType = "startup" | "portfolio" | "course_project";
export type ComputeTier = "laptop" | "free_gpu" | "paid";
export type VerdictType = "GO" | "PIVOT" | "NO-GO" | "INSUFFICIENT_EVIDENCE";
export type StabilityType = "STABLE" | "BORDERLINE";
export type DimensionName =
  | "demand_pain"
  | "competition"
  | "differentiation"
  | "feasibility"
  | "risk"
  | "learning";

export interface ApiEnvelope<T> {
  status: number;
  success: boolean;
  message: string;
  data: T;
  cacheHit?: boolean;
}

export interface StudentProfile {
  user_id: string;
  profile_version: number;
  skills: string[];
  hours_per_week: number;
  weeks_available: number;
  team_size: number;
  compute: ComputeTier;
  goal: GoalType;
  interests: string[];
}

export interface EvidenceItem {
  evidence_id: string;
  card_id: string;
  title?: string;
  quote: string;
  source: string;
  url: string;
  retrieved_at: string;
}

export interface DimensionScore {
  dimension: DimensionName;
  score: number;
  confidence: number;
  evidence_ids: string[];
  features: Record<string, unknown>;
  reason: string;
  rubric_version: string;
  model: string;
  abstained?: boolean;
}

export interface HardGateResult {
  gate: string;
  passed: boolean;
  failure_verdict?: VerdictType | null;
  reason: string;
  blocker_ref?: string | null;
}

export interface WhatIfProposal {
  change: string;
  target_dimension: DimensionName;
  current_score: number;
  required_score: number;
  new_score: number;
  new_verdict: VerdictType;
  new_stability: StabilityType;
}

export interface SensitivitySummary {
  runs: number;
  flipped: number;
  flip_triggers: Array<{
    perturbation: string;
    target_dimension: DimensionName;
    perturbed_score: number;
    perturbed_verdict: VerdictType;
    flipped: boolean;
  }>;
}

export interface VerdictResult {
  idea_id: string;
  version: number;
  run_id: string;
  verdict: VerdictType;
  stability: StabilityType;
  score: number;
  confidence: number;
  gates: Record<string, string>;
  gate_details: HardGateResult[];
  weights: Record<string, number>;
  thresholds: Record<string, number>;
  scores: DimensionScore[];
  weakest_dimension: DimensionName | null;
  insufficiency_reason: string | null;
  what_would_make_go: WhatIfProposal[];
  sensitivity: SensitivitySummary;
  versions: Record<string, string>;
}

export interface IdeaSummary {
  id: string;
  title: string;
  origin: string;
  latest_version: number;
  verdict: VerdictType | null;
  stability: StabilityType | null;
  score: number | null;
  created_at: string;
}

export interface RagOpsSummary {
  kb_snapshot_version: string;
  corpus: {
    total_cards: number;
    total_chunks: number;
    avg_chunks_per_card: number;
    niche_coverage_pct: number;
    platforms: Record<string, number>;
    embedding_models: Record<string, number>;
  };
  freshness: {
    median_age_hours: number;
    stale_over_30d_sources: number;
  };
  security: {
    total_blocked_injections: number;
    unsanitized_flagged_chunks: number;
  };
  cache: {
    hits: number;
    misses: number;
    hit_rate: number;
  };
  latest_eval?: {
    recall_at_5: number;
    hit_at_1: number;
    mrr_at_5: number;
    ndcg_at_5: number;
    avg_unique_cards: number;
    avg_unique_platforms: number;
    zero_hit_rate: number;
    latency_p50_ms: number;
    latency_p95_ms: number;
    injection_block_rate: number;
    passed_gate: boolean;
  } | null;
}

export interface AgentOpsSummary {
  total_runs: number;
  avg_cost_per_verdict_usd: number;
  avg_latency_ms: number;
  total_cache_hits: number;
  total_fallbacks: number;
  blocked_injections: number;
  latest_eval?: {
    accuracy: number;
    false_go_on_nogo: number;
    retrieval_recall_at_5?: number;
    injection_block_rate?: number;
    passed_baseline: boolean;
    confusion_matrix: Record<string, Record<string, number>>;
  } | null;
  latest_drift?: {
    median_freshness_days: number;
    niche_coverage_pct: number;
    kl_divergence: number;
    drift_alert: boolean;
  } | null;
  ragops?: RagOpsSummary | null;
}

export interface NicheCluster {
  id?: string;
  slug: string;
  name: string;
  size: number;
  trend_slope: number;
  lifecycle_stage: string;
  monthly_series?: Array<{
    month: string;
    launches: number;
    mentions: number;
    complaints: number;
  }>;
  gaps?: Array<{
    gap_id: string;
    title: string;
    problem_summary: string;
    severity: number;
  }>;
}

export interface ChallengeOutcome {
  run_id?: string;
  idea_id?: string;
  dimension?: DimensionName;
  critic_decision: string;
  score_delta: number;
  confidence_delta?: number;
  skeptic_argument: string;
  critic_rationale: string;
  evidence_ids?: string[];
  verdict?: VerdictResult | null;
}

export interface AuthUserInfo {
  id: string;
  email: string;
  display_name: string;
}

export interface AuthSessionPayload {
  access_token: string;
  refresh_token: string;
  token?: string;
  token_type: string;
  expires_in?: number;
  refresh_expires_in?: number;
  user: AuthUserInfo;
  profile_version_id: string | null;
  profile: StudentProfile | null;
}
