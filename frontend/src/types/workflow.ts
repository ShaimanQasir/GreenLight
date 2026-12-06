export type WorkflowMode = "validate" | "discover";

export type WorkflowNodeStatus =
  | "idle"
  | "running"
  | "waiting"
  | "completed"
  | "skipped"
  | "error";

export type NodeCategory = "guard" | "cache" | "rag" | "agent" | "decision" | "persist" | "gate";

export interface WorkflowNodeSpec {
  id: string;
  moduleCode: string;
  label: string;
  subtitle: string;
  category: NodeCategory;
  description: string;
  /** Position on the logical n8n canvas grid (px) */
  x: number;
  y: number;
  /** Matching backend agent/step name in M13 trace steps when applicable */
  traceAgent?: string;
}

export interface WorkflowEdgeSpec {
  id: string;
  source: string;
  target: string;
  label?: string;
  conditional?: boolean;
}

export interface NodeRuntimeData {
  status: WorkflowNodeStatus;
  durationMs?: number;
  tokensIn?: number;
  tokensOut?: number;
  costUsd?: number;
  model?: string;
  summary: string;
  inputs: Record<string, unknown>;
  outputs: Record<string, unknown>;
}

export interface ResolvedWorkflowNode extends WorkflowNodeSpec {
  runtime: NodeRuntimeData;
}

export interface RunTraceStep {
  step_id: number;
  parent_step: number | null;
  agent: string;
  kind: string;
  tool: string | null;
  tokens_in: number;
  tokens_out: number;
  cost_usd: number;
  latency_ms: number;
  model: string | null;
  cache_hit: boolean;
  error: string | null;
  ts: string;
}

export interface RunTraceSummary {
  run_id: string;
  summary: {
    tokens_in: number;
    tokens_out: number;
    cost_usd: number;
    latency_ms: number;
    cache_hits: number;
    fallbacks: number;
    status: string;
  } | null;
  steps: RunTraceStep[];
}
