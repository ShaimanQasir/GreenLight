import type {
  AgentOpsSummary,
  EvidenceItem,
  StudentProfile,
  VerdictResult,
} from "../types/domain";
import type {
  NodeRuntimeData,
  ResolvedWorkflowNode,
  RunTraceSummary,
  WorkflowEdgeSpec,
  WorkflowMode,
  WorkflowNodeSpec,
  WorkflowNodeStatus,
} from "../types/workflow";
import type {
  ApprovalPrompt,
  ClarificationPrompt,
  ClarificationRecord,
  DiscoverCard,
} from "../store/workspaceStore";

export const NODE_WIDTH = 260;
export const NODE_HEIGHT = 114;

// Spacious 3x3 serpentine constellation fitting 1220x684 with dedicated horizontal, vertical & outer-right bypass highways (0 crossings)
export const VALIDATE_NODES: WorkflowNodeSpec[] = [
  {
    id: "m12_guard",
    moduleCode: "01",
    label: "Brief Safety Check",
    subtitle: "Input Sanitization",
    category: "guard",
    description: "Validates product brief formatting and filters adversarial prompt text.",
    traceAgent: "m12_input_guard",
    x: 32,
    y: 48,
  },
  {
    id: "m2_cache",
    moduleCode: "02",
    label: "Snapshot Memory",
    subtitle: "Prior Analysis Match",
    category: "cache",
    description: "Checks whether an identical concept and build profile revision already exists.",
    traceAgent: "m2_verdict_cache",
    x: 422,
    y: 48,
  },
  {
    id: "m3_clarify",
    moduleCode: "03",
    label: "Scope Clarifier",
    subtitle: "Missing Gate Inputs",
    category: "gate",
    description: "Prompts for target customer and build-hour assumptions only if missing.",
    x: 812,
    y: 48,
  },
  {
    id: "m6_rag",
    moduleCode: "04",
    label: "Market Signal Retrieval",
    subtitle: "Hybrid Vector + GIN Search",
    category: "rag",
    description: "Surfaces pain points, existing tools, and excerpts across indexed & live market records.",
    traceAgent: "m6_kb_retriever",
    x: 812,
    y: 286,
  },
  {
    id: "m4_m5_scout",
    moduleCode: "05",
    label: "Live Web Research",
    subtitle: "Targeted Deep Scout",
    category: "gate",
    description: "Requests approval before executing live HN, GitHub & YC searches when needed.",
    traceAgent: "m4_deep_scout",
    x: 422,
    y: 286,
  },
  {
    id: "m7_analyst",
    moduleCode: "06",
    label: "Opportunity Matrix",
    subtitle: "Competitor & Time Fit",
    category: "agent",
    description: "Measures distinct platforms, complaint density, and weekly schedule fit.",
    traceAgent: "m7_feature_extractor",
    x: 32,
    y: 286,
  },
  {
    id: "m9_m10_scorers",
    moduleCode: "07",
    label: "Multi-Angle Scoring",
    subtitle: "6-Factor Parallel Pass",
    category: "agent",
    description: "Evaluates demand, moat, differentiation, feasibility, risk, and upside with citations.",
    traceAgent: "m9_parallel_scorers",
    x: 32,
    y: 524,
  },
  {
    id: "m11_verdict",
    moduleCode: "08",
    label: "Decision & Stress-Test",
    subtitle: "4 Gates · 14 Scenarios",
    category: "decision",
    description: "Enforces viability gates, floor safeguards, sensitivity tests, and pivot targets.",
    traceAgent: "m11_verdict_engine",
    x: 422,
    y: 524,
  },
  {
    id: "m2_m13_persist",
    moduleCode: "09",
    label: "Report Saved",
    subtitle: "Versioned Snapshot",
    category: "persist",
    description: "Stores the final scorecard, citations, and execution timeline for side-by-side comparison.",
    traceAgent: "m2_persist_verdict",
    x: 812,
    y: 524,
  },
];

export const VALIDATE_EDGES: WorkflowEdgeSpec[] = [
  { id: "v_e1", source: "m12_guard", target: "m2_cache", label: "verified" },
  { id: "v_e2", source: "m2_cache", target: "m3_clarify", label: "fresh run", conditional: true },
  { id: "v_e3", source: "m2_cache", target: "m2_m13_persist", label: "snapshot hit", conditional: true },
  { id: "v_e4", source: "m3_clarify", target: "m6_rag", label: "scoped" },
  { id: "v_e5", source: "m6_rag", target: "m4_m5_scout", label: "deep scout", conditional: true },
  { id: "v_e6", source: "m6_rag", target: "m7_analyst", label: "signals" },
  { id: "v_e7", source: "m4_m5_scout", target: "m7_analyst", label: "enriched", conditional: true },
  { id: "v_e8", source: "m7_analyst", target: "m9_m10_scorers", label: "metrics" },
  { id: "v_e9", source: "m9_m10_scorers", target: "m11_verdict", label: "factors" },
  { id: "v_e10", source: "m11_verdict", target: "m2_m13_persist", label: "verdict" },
];

export const DISCOVER_NODES: WorkflowNodeSpec[] = [
  {
    id: "d_m2_profile",
    moduleCode: "01",
    label: "Capacity Profile",
    subtitle: "Skills · Bandwidth · Track",
    category: "persist",
    description: "Loads your delivery hours, team size, stack skills, and strategic launch goal.",
    x: 50,
    y: 48,
  },
  {
    id: "d_m7_niches",
    moduleCode: "02",
    label: "Growth Sector Scan",
    subtitle: "Momentum & White Space",
    category: "agent",
    description: "Ranks emerging market sectors by complaint growth and lifecycle maturity.",
    traceAgent: "m7_niche_list",
    x: 480,
    y: 48,
  },
  {
    id: "d_m6_rag",
    moduleCode: "03",
    label: "Signal Pool Synthesis",
    subtitle: "Cross-Source Pain Points",
    category: "rag",
    description: "Extracts verified market problems across Hacker News, GitHub, Reddit & YC.",
    traceAgent: "m6_discover_search",
    x: 910,
    y: 48,
  },
  {
    id: "d_m8_debate",
    moduleCode: "04",
    label: "Bull vs. Bear Stress-Test",
    subtitle: "3-Round Filtering",
    category: "gate",
    description: "Proposes build candidates while skeptical analysts eliminate unsupported ideas.",
    traceAgent: "m8_ideation_debate",
    x: 695,
    y: 268,
  },
  {
    id: "d_m9_m11_rank",
    moduleCode: "05",
    label: "Ranked Shortlist",
    subtitle: "Personalized Index",
    category: "decision",
    description: "Scores surviving opportunities against your capacity and ranks the top launches.",
    x: 265,
    y: 268,
  },
];

export const DISCOVER_EDGES: WorkflowEdgeSpec[] = [
  { id: "d_e1", source: "d_m2_profile", target: "d_m7_niches", label: "profile" },
  { id: "d_e2", source: "d_m7_niches", target: "d_m6_rag", label: "focus sector" },
  { id: "d_e3", source: "d_m6_rag", target: "d_m8_debate", label: "signal pool" },
  { id: "d_e4", source: "d_m8_debate", target: "d_m9_m11_rank", label: "survivors" },
];

export interface WorkflowProjectionInput {
  mode: WorkflowMode;
  profile: StudentProfile | null;
  ideaTitle: string;
  ideaPitch: string;
  targetUser: string;
  estHours: string;
  nicheWish: string;
  activeRunId: string | null;
  activeVerdict: VerdictResult | null;
  validateEvidence: EvidenceItem[];
  scoutEvidence?: EvidenceItem[];
  scoutCounts?: Record<string, number>;
  clarifications: ClarificationPrompt[];
  clarificationRecord?: ClarificationRecord | null;
  clarifyAnswers?: Record<string, string>;
  approvalPrompt: ApprovalPrompt | null;
  cacheHit: boolean;
  sseActive: boolean;
  sseEvents: string[];
  discoverList: DiscoverCard[];
  droppedIdeas: Array<{ title: string; reason: string }>;
  debateLog: Array<Record<string, unknown>>;
  runTrace: RunTraceSummary | null;
  opsSummary: AgentOpsSummary | null;
  errorMsg: string;
}

export function deriveWorkflowGraph(input: WorkflowProjectionInput): {
  nodes: ResolvedWorkflowNode[];
  edges: WorkflowEdgeSpec[];
} {
  if (input.mode === "discover") {
    return deriveDiscoverGraph(input);
  }
  return deriveValidateGraph(input);
}

function deriveValidateGraph(input: WorkflowProjectionInput): {
  nodes: ResolvedWorkflowNode[];
  edges: WorkflowEdgeSpec[];
} {
  const {
    activeVerdict,
    clarifications,
    approvalPrompt,
    cacheHit,
    sseActive,
    sseEvents,
    runTrace,
    errorMsg,
  } = input;

  const traceByAgent = new Map(
    (runTrace?.steps ?? []).flatMap((s) =>
      s.agent === "kb_retriever"
        ? ([
            [s.agent, s],
            ["m6_kb_retriever", s],
          ] as const)
        : ([[s.agent, s]] as const),
    ),
  );

  const isStarted =
    sseActive ||
    sseEvents.length > 0 ||
    clarifications.length > 0 ||
    Boolean(approvalPrompt) ||
    Boolean(activeVerdict);

  const statusMap: Record<string, WorkflowNodeStatus> = {};
  if (!isStarted) {
    for (const n of VALIDATE_NODES) statusMap[n.id] = "idle";
  } else if (cacheHit && activeVerdict) {
    statusMap.m12_guard = "completed";
    statusMap.m2_cache = "completed";
    statusMap.m3_clarify = "skipped";
    statusMap.m6_rag = "skipped";
    statusMap.m4_m5_scout = "skipped";
    statusMap.m7_analyst = "skipped";
    statusMap.m9_m10_scorers = "skipped";
    statusMap.m11_verdict = "completed";
    statusMap.m2_m13_persist = "completed";
  } else if (clarifications.length > 0) {
    statusMap.m12_guard = "completed";
    statusMap.m2_cache = "completed";
    statusMap.m3_clarify = "waiting";
    statusMap.m6_rag = "idle";
    statusMap.m4_m5_scout = "idle";
    statusMap.m7_analyst = "idle";
    statusMap.m9_m10_scorers = "idle";
    statusMap.m11_verdict = "idle";
    statusMap.m2_m13_persist = "idle";
  } else if (approvalPrompt) {
    statusMap.m12_guard = "completed";
    statusMap.m2_cache = "completed";
    statusMap.m3_clarify = "completed";
    statusMap.m6_rag = "completed";
    statusMap.m4_m5_scout = "waiting";
    statusMap.m7_analyst = "idle";
    statusMap.m9_m10_scorers = "idle";
    statusMap.m11_verdict = "idle";
    statusMap.m2_m13_persist = "idle";
  } else if (activeVerdict) {
    const scoutEvent =
      sseEvents.some((e) => e.toLowerCase().includes("deep scout")) ||
      Boolean(traceByAgent.get("m4_deep_scout"));
    statusMap.m12_guard = "completed";
    statusMap.m2_cache = "completed";
    statusMap.m3_clarify = "completed";
    statusMap.m6_rag = "completed";
    statusMap.m4_m5_scout = scoutEvent ? "completed" : "skipped";
    statusMap.m7_analyst = "completed";
    statusMap.m9_m10_scorers = "completed";
    statusMap.m11_verdict = activeVerdict.verdict === "INSUFFICIENT_EVIDENCE" ? "waiting" : "completed";
    statusMap.m2_m13_persist = "completed";
  } else if (sseActive) {
    const scoutRunning = sseEvents.some(
      (e) =>
        e.includes("NODE 05 · Deep Scout approved") ||
        e.includes("Fetching live HN") ||
        e.toLowerCase().includes("deep scout approved"),
    );
    statusMap.m12_guard = "completed";
    statusMap.m2_cache = "completed";
    statusMap.m3_clarify = "completed";
    statusMap.m6_rag = scoutRunning ? "completed" : "running";
    statusMap.m4_m5_scout = scoutRunning ? "running" : "idle";
    statusMap.m7_analyst = "running";
    statusMap.m9_m10_scorers = "running";
    statusMap.m11_verdict = "idle";
    statusMap.m2_m13_persist = "idle";
  } else if (errorMsg) {
    statusMap.m12_guard = "error";
    for (const n of VALIDATE_NODES.slice(1)) statusMap[n.id] = "idle";
  }

  const nodes: ResolvedWorkflowNode[] = VALIDATE_NODES.map((spec) => {
    const trace =
      (spec.traceAgent ? traceByAgent.get(spec.traceAgent) : undefined) ??
      (spec.id === "m9_m10_scorers" ? traceByAgent.get("m9_whatif_scorers") : undefined) ??
      (spec.id === "m11_verdict" ? traceByAgent.get("m11_whatif_verdict") : undefined) ??
      (spec.id === "m6_rag" ? traceByAgent.get("m6_whatif_search") : undefined) ??
      (spec.id === "m7_analyst" ? traceByAgent.get("m7_whatif_features") : undefined);
    let status = trace?.error ? "error" : (statusMap[spec.id] ?? "idle");
    if (spec.id === "m4_m5_scout" && trace && !trace.error && status === "skipped") {
      status = "completed";
    }
    const runtime = buildValidateNodeRuntime(spec, status, trace, input);
    return { ...spec, runtime };
  });

  return { nodes, edges: VALIDATE_EDGES };
}

function buildValidateNodeRuntime(
  spec: WorkflowNodeSpec,
  status: WorkflowNodeStatus,
  trace: RunTraceSummary["steps"][number] | undefined,
  input: WorkflowProjectionInput,
): NodeRuntimeData {
  const baseMetrics = {
    durationMs: trace ? Math.round(trace.latency_ms) : undefined,
    tokensIn: trace?.tokens_in,
    tokensOut: trace?.tokens_out,
    costUsd: trace?.cost_usd,
    model: trace?.model ?? undefined,
  };

  switch (spec.id) {
    case "m12_guard":
      return {
        ...baseMetrics,
        status,
        summary:
          status === "error"
            ? input.errorMsg
            : input.ideaTitle
              ? `Validated brief "${input.ideaTitle}"`
              : "Ready for product pitch",
        inputs: {
          title: input.ideaTitle || "(none yet)",
          pitch_preview: input.ideaPitch ? input.ideaPitch.slice(0, 140) : "(empty)",
        },
        outputs: {
          safety_status: status === "error" ? "blocked" : status === "idle" ? "pending" : "verified",
        },
      };

    case "m2_cache":
      return {
        ...baseMetrics,
        status,
        summary: input.cacheHit
          ? `Instant snapshot hit (Profile v${input.profile?.profile_version ?? 1})`
          : status === "idle"
            ? "Prior snapshot lookup ready"
            : "Fresh brief -> running live analysis",
        inputs: {
          profile_revision: input.profile?.profile_version ?? 1,
          track: input.profile?.goal ?? "portfolio",
        },
        outputs: {
          snapshot_reused: input.cacheHit,
        },
      };

    case "m3_clarify": {
      const answeredMap = input.clarificationRecord?.answers ?? input.clarifyAnswers ?? {};
      const resolvedCount = Object.values(answeredMap).filter((v) => String(v).trim()).length;
      return {
        ...baseMetrics,
        status,
        summary:
          input.clarifications.length > 0
            ? `Paused — click node to answer ${input.clarifications.length} question(s)`
            : status === "skipped"
              ? "Skipped via instant snapshot"
              : status === "idle"
                ? "Standby — checks target user & hours"
                : resolvedCount > 0
                  ? `Clarified (${Object.entries(answeredMap)
                      .map(([k, v]) => `${k}: ${v}`)
                      .join(", ")})`
                  : "Audience & build hours confirmed",
        inputs: {
          target_audience: input.targetUser || answeredMap.target_user || "(not provided)",
          estimated_hours: input.estHours || answeredMap.estimated_hours || "(not provided)",
        },
        outputs: {
          status:
            input.clarifications.length > 0
              ? "awaiting_user_clarification"
              : status === "idle"
                ? "standby"
                : "scope_confirmed",
          clarifying_prompts: input.clarifications.map((q) => q.question),
          ...(Object.keys(answeredMap).length > 0 ? { submitted_answers: answeredMap } : {}),
        },
      };
    }

    case "m6_rag":
      return {
        ...baseMetrics,
        status,
        summary:
          input.validateEvidence.length > 0
            ? `Grounded ${input.validateEvidence.length} market excerpts across ${
                new Set(input.validateEvidence.map((e) => e.source)).size
              } platform(s)`
            : status === "running"
              ? "Searching pgvector + GIN market index..."
              : status === "skipped"
                ? "Served from cached snapshot"
                : status === "completed"
                  ? "Initial KB check complete — updating with scout signals"
                  : "Signal search standing by",
        inputs: {
          search_focus: input.ideaTitle || "product pitch",
          retrieval_mode: "Hybrid pgvector HNSW + GIN RRF",
          excerpts_limit: 8,
        },
        outputs: {
          matched_sources: input.validateEvidence.length,
          platforms: Array.from(new Set(input.validateEvidence.map((e) => e.source))),
          citations: input.validateEvidence.slice(0, 6).map((e) => ({
            id: e.evidence_id,
            source: e.source,
            excerpt: e.quote.slice(0, 120),
          })),
        },
      };

    case "m4_m5_scout": {
      const scoutList = input.scoutEvidence ?? [];
      return {
        ...baseMetrics,
        status,
        summary: input.approvalPrompt
          ? `Awaiting +$${input.approvalPrompt.estimated_cost_usd.toFixed(2)} confirmation`
          : status === "running"
            ? "Scraping HN, GitHub & YC Directory..."
            : scoutList.length > 0
              ? `Fetched ${scoutList.length} live HN, GitHub & YC items`
              : status === "completed"
                ? "Live HN, GitHub & YC Directory scout ingested"
                : status === "skipped"
                  ? "Bypassed — cached KB evidence sufficient"
                  : "Live ecosystem research ready",
        inputs: {
          active_scouts: ["Hacker News", "GitHub", "YC Directory"],
          skipped_scouts: ["Reddit (disabled)"],
        },
        outputs: {
          decision:
            status === "running"
              ? "executing_live_scout"
              : status === "completed"
                ? "executed"
                : status === "skipped"
                  ? "bypassed"
                  : "standby",
          ...(trace?.tool ? { executed_tool: trace.tool, latency_ms: Math.round(trace.latency_ms) } : {}),
          ...(input.scoutCounts && Object.keys(input.scoutCounts).length > 0
            ? { source_breakdown: input.scoutCounts }
            : {}),
          ...(scoutList.length > 0
            ? {
                live_web_results: scoutList.slice(0, 9).map((e) => ({
                  id: e.evidence_id,
                  source: e.source,
                  title: e.title || "",
                  excerpt: e.quote.slice(0, 140),
                  url: e.url,
                })),
              }
            : {}),
          ...(input.approvalPrompt?.message ? { approval_message: input.approvalPrompt.message } : {}),
        },
      };
    }

    case "m7_analyst":
      return {
        ...baseMetrics,
        status,
        summary: input.activeVerdict
          ? `Extracted signals & ${input.activeVerdict.gate_details.length}/4 gate features`
          : status === "running"
            ? "Extracting complaints, growth slope & capacity fit..."
            : "Waiting for market signals",
        inputs: {
          weekly_hours: input.profile?.hours_per_week ?? 10,
          horizon_weeks: input.profile?.weeks_available ?? 12,
          team_size: input.profile?.team_size ?? 1,
          requested_mvp_hours: input.estHours || "80",
        },
        outputs: {
          ...(trace?.tool ? { extractor_tool: trace.tool, latency_ms: Math.round(trace.latency_ms) } : {}),
          viability_gates: input.activeVerdict?.gate_details.map((g) => ({
            gate: g.gate,
            passed: g.passed,
            reason: g.reason,
          })) ?? [],
        },
      };

    case "m9_m10_scorers":
      return {
        ...baseMetrics,
        status,
        summary: input.activeVerdict
          ? `Evaluated ${input.activeVerdict.scores.length} opportunity factors`
          : status === "running"
            ? "Running multi-angle scoring..."
            : "6-factor evaluator ready",
        inputs: {
          evaluated_factors: 6,
          parallel_passes: 4,
        },
        outputs: {
          factor_scores:
            input.activeVerdict?.scores.map((s) => ({
              factor: s.dimension.replace("_", " "),
              score: s.score,
              confidence: s.confidence,
              rationale: s.reason,
              citations: s.evidence_ids,
            })) ?? [],
        },
      };

    case "m11_verdict":
      return {
        ...baseMetrics,
        status,
        summary: input.activeVerdict
          ? `${input.activeVerdict.verdict} · ${input.activeVerdict.score} (${input.activeVerdict.stability})`
          : "Viability & stability engine ready",
        inputs: {
          factor_weights: input.activeVerdict?.weights ?? {},
          thresholds: input.activeVerdict?.thresholds ?? { T_go: 70, T_no: 50, floor: 1.5 },
        },
        outputs: {
          verdict: input.activeVerdict?.verdict ?? null,
          score: input.activeVerdict?.score ?? null,
          stability: input.activeVerdict?.stability ?? null,
          weight_flips: input.activeVerdict?.sensitivity.flipped ?? 0,
          pivot_paths: input.activeVerdict?.what_would_make_go ?? [],
        },
      };

    default:
      return {
        ...baseMetrics,
        status,
        summary: input.activeRunId
          ? `Report ${input.activeRunId.slice(0, 8)} committed`
          : "Ready to save versioned scorecard",
        inputs: {
          run_id: input.activeRunId ?? "(none)",
          metrics: input.runTrace?.summary ?? null,
        },
        outputs: {
          activity_log: input.sseEvents,
          execution_steps: input.runTrace?.steps ?? [],
        },
      };
  }
}

function deriveDiscoverGraph(input: WorkflowProjectionInput): {
  nodes: ResolvedWorkflowNode[];
  edges: WorkflowEdgeSpec[];
} {
  const { discoverList, droppedIdeas, debateLog, sseActive, nicheWish, profile, runTrace } = input;
  const traceByAgent = new Map((runTrace?.steps ?? []).map((s) => [s.agent, s]));
  const done = discoverList.length > 0;
  const running = sseActive && !done;

  const statusFor = (id: string): WorkflowNodeStatus => {
    if (done) return "completed";
    if (!running) return "idle";
    if (id === "d_m2_profile" || id === "d_m7_niches") return "completed";
    if (id === "d_m6_rag" || id === "d_m8_debate") return "running";
    return "idle";
  };

  const nodes: ResolvedWorkflowNode[] = DISCOVER_NODES.map((spec) => {
    const trace = spec.traceAgent ? traceByAgent.get(spec.traceAgent) : undefined;
    const baseMetrics = {
      durationMs: trace ? Math.round(trace.latency_ms) : undefined,
      tokensIn: trace?.tokens_in,
      tokensOut: trace?.tokens_out,
      costUsd: trace?.cost_usd,
      model: trace?.model ?? undefined,
    };
    const status = statusFor(spec.id);
    let summary = "Ready";
    let inputs: Record<string, unknown> = {};
    let outputs: Record<string, unknown> = {};

    if (spec.id === "d_m2_profile") {
      summary = `Revision v${profile?.profile_version ?? 1} · ${profile?.hours_per_week ?? 10}h/wk`;
      inputs = { skills: profile?.skills ?? [], infrastructure: profile?.compute ?? "laptop" };
      outputs = { launch_track: profile?.goal ?? "portfolio" };
    } else if (spec.id === "d_m7_niches") {
      summary = nicheWish ? `Focused on "${nicheWish}"` : "Scanning fastest-growing sectors";
      inputs = { sector_focus: nicheWish || "auto-select" };
      outputs = { stage_status: status, ...(trace?.tool ? { tool: trace.tool, latency_ms: Math.round(trace.latency_ms) } : {}) };
    } else if (spec.id === "d_m6_rag") {
      summary = done ? "Matched top cross-source complaints" : running ? "Synthesizing market gaps..." : "Waiting";
      inputs = { sector: nicheWish || "devtools", pool_size: 10 };
      outputs = { signals_ready: done, ...(trace?.tool ? { tool: trace.tool, latency_ms: Math.round(trace.latency_ms) } : {}) };
    } else if (spec.id === "d_m8_debate") {
      summary = done
        ? `${discoverList.length} shortlisted · ${droppedIdeas.length} eliminated`
        : running
          ? "Bull vs. Bear debate in progress..."
          : "3-round adversarial filtering";
      inputs = { rounds: 3, focus: nicheWish || "devtools" };
      outputs = { filtered_out: droppedIdeas, rounds_log: debateLog };
    } else {
      summary = done
        ? `#1 Pick: ${discoverList[0].title} (${discoverList[0].verdict.score})`
        : "Ranks winning opportunities by score";
      inputs = { shortlisted: discoverList.length };
      outputs = {
        ranked_opportunities: discoverList.map((i) => `${i.title} — ${i.verdict.verdict} (${i.verdict.score})`),
      };
    }

    return {
      ...spec,
      runtime: { ...baseMetrics, status, summary, inputs, outputs },
    };
  });

  return { nodes, edges: DISCOVER_EDGES };
}
