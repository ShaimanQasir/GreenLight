import { useEffect, useRef, useState, type ReactNode } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  ExternalLink,
  FastForward,
  Loader2,
  X,
} from "lucide-react";
import type { ResolvedWorkflowNode, WorkflowNodeStatus } from "../../types/workflow";

interface NodeDetailDialogProps {
  node: ResolvedWorkflowNode;
  hasPrev: boolean;
  hasNext: boolean;
  onPrev: () => void;
  onNext: () => void;
  onClose: () => void;
  onOpenClarification?: () => void;
  hasPendingClarification?: boolean;
  hasClarificationHistory?: boolean;
}

const STATUS_BADGE: Record<
  WorkflowNodeStatus,
  { label: string; bg: string; fg: string; Icon: typeof CheckCircle2 }
> = {
  idle: {
    label: "STANDBY",
    bg: "rgba(148,163,184,0.14)",
    fg: "#969cb8",
    Icon: Clock,
  },
  running: {
    label: "ANALYZING",
    bg: "var(--verdict-pivot-bg)",
    fg: "var(--verdict-pivot)",
    Icon: Loader2,
  },
  waiting: {
    label: "ACTION NEEDED",
    bg: "var(--verdict-pivot-bg)",
    fg: "var(--verdict-pivot)",
    Icon: Clock,
  },
  completed: {
    label: "VERIFIED",
    bg: "var(--verdict-go-bg)",
    fg: "var(--verdict-go)",
    Icon: CheckCircle2,
  },
  skipped: {
    label: "BYPASSED",
    bg: "var(--verdict-insuff-bg)",
    fg: "var(--verdict-insuff)",
    Icon: FastForward,
  },
  error: {
    label: "BLOCKED",
    bg: "var(--verdict-nogo-bg)",
    fg: "var(--verdict-nogo)",
    Icon: AlertTriangle,
  },
};

function renderStructuredValue(key: string, val: unknown): ReactNode {
  if (val === null || val === undefined) {
    return <span className="font-mono text-[11px] text-[#7c84aa]">Not recorded</span>;
  }

  if (typeof val === "boolean") {
    return (
      <span
        className="inline-flex px-2 py-0.5 rounded-full text-[10px] font-mono font-bold"
        style={{
          backgroundColor: val ? "var(--verdict-go-bg)" : "rgba(148,163,184,0.14)",
          color: val ? "var(--verdict-go)" : "#969cb8",
        }}
      >
        {val ? "YES" : "NO"}
      </span>
    );
  }

  if (typeof val === "string" || typeof val === "number") {
    return <div className="text-xs font-semibold text-[#e2e8f0] break-words">{String(val)}</div>;
  }

  if (Array.isArray(val)) {
    if (val.length === 0) {
      return <span className="text-[11px] text-[#7c84aa]">None</span>;
    }

    if (val.every((item) => typeof item === "string" || typeof item === "number")) {
      const asLog = key === "activity_log" || key === "clarifying_prompts" || key === "ranked_opportunities";
      if (asLog) {
        return (
          <ul className="space-y-1.5 text-[11px] text-[#cbd0ee]">
            {val.map((item, i) => (
              <li key={i} className="flex items-start gap-2">
                <span className="font-mono text-[10px] text-[#60a5fa] mt-0.5">{i + 1}.</span>
                <span className="leading-snug">{String(item)}</span>
              </li>
            ))}
          </ul>
        );
      }
      return (
        <div className="flex flex-wrap gap-1.5">
          {val.map((item, i) => (
            <span
              key={i}
              className="px-2 py-0.5 rounded-lg bg-[#14172b] border border-[var(--border)] font-mono text-[10px] text-[#cbd0ee]"
            >
              {String(item)}
            </span>
          ))}
        </div>
      );
    }

    if (key === "citations" || key === "live_web_results") {
      return (
        <div className="space-y-2">
          {(val as Array<{ id?: string; source?: string; title?: string; excerpt?: string; url?: string }>).map(
            (c, i) => {
              const safeUrl =
                c.url && (c.url.startsWith("https://") || c.url.startsWith("http://")) ? c.url : null;
              return (
                <div key={i} className="p-2.5 rounded-xl bg-[#0c0e1d] border border-[var(--border)] space-y-1">
                  <div className="flex items-center justify-between gap-2 text-[10px] font-mono">
                    <span className="text-[#93c5fd] font-bold">[{c.id ?? i + 1}]</span>
                    {c.source && (
                      <span className="uppercase px-1.5 py-0.5 rounded bg-[#14172b] text-[#cbd0ee]">
                        {c.source}
                      </span>
                    )}
                  </div>
                  {c.title && <div className="text-[11px] font-bold text-white leading-snug">{c.title}</div>}
                  {c.excerpt && <p className="text-[11px] text-[#cbd0ee] leading-snug">“{c.excerpt}”</p>}
                  {safeUrl && (
                    <a
                      href={safeUrl}
                      target="_blank"
                      rel="noreferrer noopener"
                      className="inline-flex items-center gap-1 text-[10px] font-semibold text-[#60a5fa] hover:underline pt-0.5"
                    >
                      Open live source
                      <ExternalLink className="w-3 h-3" aria-hidden="true" />
                    </a>
                  )}
                </div>
              );
            },
          )}
        </div>
      );
    }

    if (key === "viability_gates") {
      return (
        <div className="space-y-1.5">
          {(val as Array<{ gate?: string; passed?: boolean; reason?: string }>).map((g, i) => (
            <div
              key={i}
              className="p-2 rounded-xl border text-[11px] flex items-start justify-between gap-2"
              style={{
                backgroundColor: g.passed ? "rgba(16,185,129,0.08)" : "rgba(244,63,94,0.08)",
                borderColor: g.passed ? "rgba(52,211,153,0.28)" : "rgba(251,113,133,0.3)",
              }}
            >
              <div>
                <div className="font-bold text-white capitalize">{g.gate}</div>
                {g.reason && <div className="text-[#969cb8] text-[10px] leading-snug">{g.reason}</div>}
              </div>
              <span
                className="font-mono text-[10px] font-extrabold shrink-0"
                style={{ color: g.passed ? "var(--verdict-go)" : "var(--verdict-nogo)" }}
              >
                {g.passed ? "PASS" : "FAIL"}
              </span>
            </div>
          ))}
        </div>
      );
    }

    if (key === "factor_scores") {
      return (
        <div className="space-y-1.5">
          {(
            val as Array<{
              factor?: string;
              score?: number;
              confidence?: number;
              rationale?: string;
              citations?: string[];
            }>
          ).map((f, i) => (
            <div key={i} className="p-2.5 rounded-xl bg-[#0c0e1d] border border-[var(--border)] space-y-1">
              <div className="flex items-center justify-between gap-2 text-[11px]">
                <span className="font-bold text-white capitalize">{f.factor}</span>
                <span className="font-mono font-extrabold text-[#93c5fd]">
                  {f.score !== undefined ? `${f.score.toFixed(1)}/5` : "--"}
                  {f.confidence !== undefined ? ` · ${Math.round(f.confidence * 100)}%` : ""}
                </span>
              </div>
              {f.rationale && <div className="text-[10px] text-[#969cb8] leading-snug">{f.rationale}</div>}
              {Array.isArray(f.citations) && f.citations.length > 0 && (
                <div className="flex flex-wrap gap-1 pt-0.5">
                  {f.citations.map((cid) => (
                    <span
                      key={cid}
                      className="px-1.5 py-0.5 rounded bg-[#14172b] font-mono text-[9px] text-[#cbd0ee]"
                    >
                      [{cid}]
                    </span>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      );
    }

    if (key === "pivot_paths") {
      return (
        <div className="space-y-1.5">
          {(
            val as Array<{ change?: string; new_score?: number; new_verdict?: string; new_stability?: string }>
          ).map((p, i) => (
            <div key={i} className="p-2.5 rounded-xl bg-[#0c0e1d] border border-[var(--border)] space-y-1 text-[11px]">
              <div className="font-semibold text-white leading-snug">{p.change}</div>
              <div className="font-mono text-[10px] text-[var(--verdict-go)]">
                → {p.new_score} · {p.new_verdict} ({p.new_stability})
              </div>
            </div>
          ))}
        </div>
      );
    }

    if (key === "execution_steps") {
      return (
        <div className="space-y-1">
          {(
            val as Array<{ agent?: string; latency_ms?: number; tokens_in?: number; tokens_out?: number }>
          ).map((step, i) => (
            <div
              key={i}
              className="px-2.5 py-1.5 rounded-lg bg-[#0c0e1d] border border-[var(--border)] flex items-center justify-between gap-2 font-mono text-[10px]"
            >
              <span className="text-[#cbd0ee] truncate">{step.agent}</span>
              <span className="text-[#93c5fd] shrink-0">
                {Math.round(step.latency_ms ?? 0)}ms · {(step.tokens_in ?? 0) + (step.tokens_out ?? 0)} tok
              </span>
            </div>
          ))}
        </div>
      );
    }
  }

  if (typeof val === "object") {
    const entries = Object.entries(val as Record<string, unknown>);
    if (entries.length === 0) return <span className="text-[11px] text-[#7c84aa]">None</span>;
    return (
      <div className="grid grid-cols-2 gap-1.5">
        {entries.map(([subKey, subVal]) => (
          <div key={subKey} className="px-2.5 py-1.5 rounded-xl bg-[#0c0e1d] border border-[var(--border)]">
            <div className="text-[9px] uppercase tracking-wider text-[#7c84aa]">
              {subKey.replace(/_/g, " ")}
            </div>
            <div className="text-[11px] font-mono font-semibold text-white truncate">
              {typeof subVal === "object" ? JSON.stringify(subVal) : String(subVal)}
            </div>
          </div>
        ))}
      </div>
    );
  }

  return (
    <pre className="text-[11px] font-mono whitespace-pre-wrap break-words text-[#e0e4ff]">
      {JSON.stringify(val, null, 2)}
    </pre>
  );
}

export function NodeDetailDialog({
  node,
  hasPrev,
  hasNext,
  onPrev,
  onNext,
  onClose,
  onOpenClarification,
  hasPendingClarification = false,
  hasClarificationHistory = false,
}: NodeDetailDialogProps) {
  const closeBtnRef = useRef<HTMLButtonElement | null>(null);
  const [tab, setTab] = useState<"summary" | "data">("summary");
  const badge = STATUS_BADGE[node.runtime.status];
  const StatusIcon = badge.Icon;

  useEffect(() => {
    closeBtnRef.current?.focus();
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onClose();
      }
    };
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [node.id, onClose]);

  const inputEntries = Object.entries(node.runtime.inputs);
  const outputEntries = Object.entries(node.runtime.outputs).filter(([, val]) => {
    if (Array.isArray(val) && val.length === 0) return false;
    return val !== null && val !== undefined;
  });
  const rawOutputEntries = Object.entries(node.runtime.outputs);

  return (
    <div
      role="dialog"
      aria-modal="false"
      aria-labelledby={`stage-dialog-title-${node.id}`}
      aria-describedby={`stage-dialog-desc-${node.id}`}
      className="animate-scale-in rounded-3xl bg-[#0a0c17] border border-[#3b4578] p-5 shadow-[0_24px_60px_-12px_rgba(0,0,0,0.98),0_0_0_1px_rgba(96,165,250,0.2)] space-y-4 text-xs"
    >
      {/* Header */}
      <div className="flex items-start justify-between gap-3">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <span className="px-2.5 py-0.5 rounded-lg text-[10px] font-mono font-bold bg-[#171a33] text-[var(--primary-glow)] border border-[var(--border)]">
              NODE {node.moduleCode}
            </span>
            <span
              className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-extrabold"
              style={{ backgroundColor: badge.bg, color: badge.fg }}
            >
              <StatusIcon
                className={`w-3 h-3 ${node.runtime.status === "running" ? "animate-spin motion-reduce:animate-none" : ""}`}
                aria-hidden="true"
              />
              {badge.label}
            </span>
          </div>
          <h4 id={`stage-dialog-title-${node.id}`} className="text-base font-extrabold text-white">
            {node.label}
          </h4>
        </div>

        <button
          ref={closeBtnRef}
          type="button"
          aria-label="Close node details"
          onClick={onClose}
          className="p-2 rounded-xl border border-[var(--border)] bg-[#080912] text-[#969cb8] hover:text-white transition cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)]"
        >
          <X className="w-3.5 h-3.5" aria-hidden="true" />
        </button>
      </div>

      <p id={`stage-dialog-desc-${node.id}`} className="text-[#969cb8] leading-relaxed">
        {node.description}
      </p>

      {node.id === "m3_clarify" &&
        onOpenClarification &&
        (hasPendingClarification || hasClarificationHistory) && (
          <button
            type="button"
            onClick={() => {
              onClose();
              onOpenClarification();
            }}
            className="btn-cobalt-glow w-full h-9 px-4 rounded-xl text-xs font-bold inline-flex items-center justify-center gap-2 cursor-pointer"
          >
            {hasPendingClarification
              ? "Open Clarification Questions Dialog"
              : "Reopen Scope Clarification Q&A"}
          </button>
        )}

      {(node.runtime.durationMs !== undefined ||
        node.runtime.tokensIn !== undefined ||
        node.runtime.model) && (
        <div className="flex flex-wrap gap-1.5 text-[11px] font-mono">
          {node.runtime.durationMs !== undefined && (
            <span className="px-2.5 py-1 rounded-xl bg-[#070811] border border-[var(--border)] text-white">
              {node.runtime.durationMs}ms
            </span>
          )}
          {(node.runtime.tokensIn !== undefined || node.runtime.tokensOut !== undefined) && (
            <span className="px-2.5 py-1 rounded-xl bg-[#070811] border border-[var(--border)] text-white">
              {(node.runtime.tokensIn ?? 0) + (node.runtime.tokensOut ?? 0)} tokens
            </span>
          )}
          {node.runtime.costUsd !== undefined && (
            <span className="px-2.5 py-1 rounded-xl bg-[#070811] border border-[var(--border)] text-white">
              ${node.runtime.costUsd.toFixed(4)}
            </span>
          )}
          {node.runtime.model && (
            <span className="px-2.5 py-1 rounded-xl bg-[#161933] border border-[var(--border-strong)] font-semibold text-[#cbd0ee]">
              {node.runtime.model}
            </span>
          )}
        </div>
      )}

      {/* Tabs */}
      <div className="inline-flex p-1 rounded-xl bg-[#070811] border border-[var(--border)]">
        {(
          [
            { id: "summary", label: "Findings" },
            { id: "data", label: "Input / Output" },
          ] as const
        ).map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setTab(t.id)}
            className="px-3 py-1 rounded-lg text-[11px] font-bold transition cursor-pointer"
            style={{
              backgroundColor: tab === t.id ? "#4d55f5" : "transparent",
              color: tab === t.id ? "#ffffff" : "#8f96b8",
            }}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === "summary" ? (
        <div className="obsidian-scroll space-y-2.5 max-h-60 overflow-y-auto pr-1.5">
          <div className="p-3 rounded-2xl bg-[#070811] border border-[var(--border)] space-y-1">
            <div className="text-[10px] font-bold uppercase tracking-wider text-[#7c84aa]">
              Node Outcome
            </div>
            <div className="font-semibold text-white leading-snug">{node.runtime.summary}</div>
          </div>

          {inputEntries.length > 0 && (
            <div className="p-3 rounded-2xl bg-[#070811] border border-[var(--border)] space-y-1.5">
              <div className="text-[10px] font-bold uppercase tracking-wider text-[#7c84aa]">
                Stage Context
              </div>
              <div className="grid grid-cols-2 gap-1.5">
                {inputEntries.map(([k, v]) => (
                  <div key={k} className="px-2.5 py-1.5 rounded-xl bg-[#0c0e1d] border border-[var(--border)]">
                    <div className="text-[9px] uppercase tracking-wider text-[#7c84aa]">
                      {k.replace(/_/g, " ")}
                    </div>
                    <div className="text-[11px] font-mono text-[#e2e8f0] truncate">
                      {typeof v === "object" ? JSON.stringify(v) : String(v)}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {outputEntries.map(([key, val]) => (
            <div
              key={key}
              className="p-3 rounded-2xl bg-[#070811] border border-[var(--border)] space-y-1.5"
            >
              <div className="text-[10px] font-bold uppercase tracking-wider text-[#7c84aa]">
                {key.replace(/_/g, " ")}
              </div>
              {renderStructuredValue(key, val)}
            </div>
          ))}
        </div>
      ) : (
        <div className="obsidian-scroll space-y-2.5 max-h-60 overflow-y-auto pr-1.5">
          <div className="rounded-2xl bg-[#070811] border border-[var(--border)] p-3 space-y-1">
            <div className="text-[10px] font-bold uppercase tracking-wider text-[#7c84aa]">
              Node Inputs
            </div>
            <pre className="text-[11px] font-mono whitespace-pre-wrap break-words text-[#e0e4ff]">
              {JSON.stringify(Object.fromEntries(inputEntries), null, 2)}
            </pre>
          </div>
          <div className="rounded-2xl bg-[#070811] border border-[var(--border)] p-3 space-y-1">
            <div className="text-[10px] font-bold uppercase tracking-wider text-[#7c84aa]">
              Node Outputs
            </div>
            <pre className="text-[11px] font-mono whitespace-pre-wrap break-words text-[#e0e4ff]">
              {JSON.stringify(Object.fromEntries(rawOutputEntries), null, 2)}
            </pre>
          </div>
        </div>
      )}

      {/* Stepper Footer */}
      <div className="pt-3 border-t border-[var(--border)] flex items-center justify-between gap-2">
        <button
          type="button"
          disabled={!hasPrev}
          onClick={onPrev}
          className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl border border-[var(--border)] bg-[#080912] text-white font-bold disabled:opacity-40 cursor-pointer disabled:cursor-not-allowed"
        >
          <ChevronLeft className="w-3.5 h-3.5" aria-hidden="true" />
          Previous
        </button>
        <button
          type="button"
          disabled={!hasNext}
          onClick={onNext}
          className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl border border-[var(--border)] bg-[#080912] text-white font-bold disabled:opacity-40 cursor-pointer disabled:cursor-not-allowed"
        >
          Next
          <ChevronRight className="w-3.5 h-3.5" aria-hidden="true" />
        </button>
      </div>
    </div>
  );
}
