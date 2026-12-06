import { useState } from "react";
import {
  AlertTriangle,
  ArrowUpRight,
  CheckCircle2,
  ExternalLink,
  HelpCircle,
  Loader2,
  Scale,
  ShieldAlert,
  Sliders,
  XCircle,
} from "lucide-react";
import {
  GreenlightBarMultipleChart,
  GreenlightBarNegativeChart,
} from "../ui/GreenlightCharts";
import type {
  ChallengeOutcome,
  DimensionName,
  EvidenceItem,
  VerdictResult,
} from "../../types/domain";

interface Props {
  verdict: VerdictResult;
  cacheHit?: boolean;
  evidence?: EvidenceItem[];
  lastChallenge?: ChallengeOutcome | null;
  challengeBusyDim?: DimensionName | null;
  whatifBusy?: boolean;
  deepScoutBusy?: boolean;
  onChallenge?: (dimension: DimensionName, claimText: string, counterHint?: string) => void;
  onApplyWhatIf?: (targetDimension: DimensionName, change: string) => void;
  onDeepScout?: () => void;
}

const VERDICT_STYLE: Record<
  string,
  { bg: string; color: string; stroke: string; label: string }
> = {
  GO: {
    bg: "var(--verdict-go-bg)",
    color: "var(--verdict-go)",
    stroke: "#34d399",
    label: "GO",
  },
  PIVOT: {
    bg: "var(--verdict-pivot-bg)",
    color: "var(--verdict-pivot)",
    stroke: "#fbbf24",
    label: "PIVOT",
  },
  "NO-GO": {
    bg: "var(--verdict-nogo-bg)",
    color: "var(--verdict-nogo)",
    stroke: "#fb7185",
    label: "NO-GO",
  },
  INSUFFICIENT_EVIDENCE: {
    bg: "var(--verdict-insuff-bg)",
    color: "var(--verdict-insuff)",
    stroke: "#94a3b8",
    label: "INSUFFICIENT EVIDENCE",
  },
};

function safeExternalUrl(url: string | null | undefined): string | null {
  if (!url) return null;
  try {
    const parsed = new URL(url);
    return parsed.protocol === "https:" || parsed.protocol === "http:" ? parsed.href : null;
  } catch {
    return null;
  }
}

export function VerdictBentoCard({
  verdict,
  cacheHit = false,
  evidence = [],
  lastChallenge = null,
  challengeBusyDim = null,
  whatifBusy = false,
  deepScoutBusy = false,
  onChallenge,
  onApplyWhatIf,
  onDeepScout,
}: Props) {
  const [selectedEvidenceKey, setSelectedEvidenceKey] = useState<string | null>(null);
  const [counterHints, setCounterHints] = useState<Record<string, string>>({});
  const tone = VERDICT_STYLE[verdict.verdict] ?? VERDICT_STYLE.INSUFFICIENT_EVIDENCE;

  const VerdictIcon =
    verdict.verdict === "GO"
      ? CheckCircle2
      : verdict.verdict === "PIVOT"
        ? AlertTriangle
        : verdict.verdict === "NO-GO"
          ? XCircle
          : HelpCircle;

  const normalizedScore = Math.max(0, Math.min(100, verdict.score));
  const radius = 40;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference * (1 - normalizedScore / 100);

  const CANONICAL_DIM_ORDER: DimensionName[] = [
    "demand_pain",
    "competition",
    "differentiation",
    "feasibility",
    "risk",
    "learning",
  ];
  const orderedScores = [...verdict.scores].sort(
    (a, b) => CANONICAL_DIM_ORDER.indexOf(a.dimension) - CANONICAL_DIM_ORDER.indexOf(b.dimension),
  );
  const failedGates = verdict.gate_details.filter((g) => !g.passed);
  const goFloor = verdict.thresholds?.T_go ?? 70;
  const goGap = Math.max(0, goFloor - verdict.score);
  const multiFactorTargets = orderedScores
    .filter((s) => s.score < 4.0)
    .map((s) => {
      const weightPct = Number(verdict.weights?.[s.dimension] ?? 15);
      const liftPts = Number((((4.0 - s.score) * weightPct) / 5).toFixed(1));
      return { dimension: s.dimension, current: s.score, weightPct, liftPts };
    })
    .sort((a, b) => b.liftPts - a.liftPts)
    .slice(0, 3);

  return (
    <div
      className="grid grid-cols-1 lg:grid-cols-12 gap-5 animate-fade-up"
      data-testid="verdict-bento-card"
    >
      {/* Tile 1: Decision Overview with Radial SVG Score Arc */}
      <div className="lg:col-span-5 relative overflow-hidden obsidian-card rounded-3xl p-6 flex flex-col justify-between gap-5">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -top-12 -right-12 w-40 h-40 rounded-full blur-3xl opacity-18"
          style={{ background: tone.stroke }}
        />

        <div className="relative flex flex-wrap items-center justify-between gap-2">
          <span
            className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-extrabold"
            style={{ backgroundColor: tone.bg, color: tone.color }}
          >
            <VerdictIcon className="w-3.5 h-3.5" aria-hidden="true" />
            {tone.label} · {verdict.stability}
          </span>
          <span className="px-2.5 py-1 rounded-full text-[11px] font-mono font-semibold bg-[#13162a] border border-[var(--border)] text-[#9ca2c2]">
            v{verdict.version} · {cacheHit ? "INSTANT SNAPSHOT" : "LIVE ANALYSIS"}
          </span>
        </div>

        <div className="relative flex items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            {/* Radial SVG Arc Gauge */}
            <div className="relative w-24 h-24 shrink-0 flex items-center justify-center">
              <svg
                width="96"
                height="96"
                viewBox="0 0 96 96"
                className="-rotate-90"
                aria-hidden="true"
              >
                <circle
                  cx="48"
                  cy="48"
                  r={radius}
                  fill="none"
                  stroke="rgba(124, 134, 255, 0.14)"
                  strokeWidth="8"
                />
                <circle
                  cx="48"
                  cy="48"
                  r={radius}
                  fill="none"
                  stroke={tone.stroke}
                  strokeWidth="8"
                  strokeLinecap="round"
                  strokeDasharray={circumference}
                  strokeDashoffset={dashOffset}
                  style={{ transition: "stroke-dashoffset 600ms cubic-bezier(0.22,1,0.36,1)" }}
                />
              </svg>
              <div className="absolute inset-0 flex flex-col items-center justify-center">
                <span className="text-xl font-black font-mono text-white leading-none">
                  {verdict.score.toFixed(1)}
                </span>
                <span className="text-[9px] font-mono text-[#8f96b8] mt-1">/ 100</span>
              </div>
            </div>

            <div>
              <div className="text-[11px] font-bold uppercase tracking-wider text-[#8f96b8]">
                Opportunity Index
              </div>
              <div className="text-xs font-semibold text-[#cbd0ee] mt-1">
                Go threshold:{" "}
                <span className="font-mono text-white">{verdict.thresholds?.T_go ?? 70}</span>
              </div>
              {verdict.weakest_dimension && (
                <div className="mt-1.5 inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[10px] font-semibold bg-[#070811] border border-[var(--border)] text-[#cbd0ee] capitalize">
                  Focus area: {verdict.weakest_dimension.replace("_", " ")}
                </div>
              )}
            </div>
          </div>

          <div className="text-right text-xs font-mono text-[#8f96b8] space-y-1.5">
            <div>
              Confidence:{" "}
              <span className="text-white font-bold">{(verdict.confidence * 100).toFixed(0)}%</span>
            </div>
            <div className="w-20 h-1.5 rounded-full bg-[#15182e] ml-auto overflow-hidden">
              <div
                className="h-full rounded-full"
                style={{
                  width: `${Math.round(verdict.confidence * 100)}%`,
                  background: "linear-gradient(90deg, #2563eb, #60a5fa)",
                }}
              />
            </div>
          </div>
        </div>

        {verdict.verdict === "INSUFFICIENT_EVIDENCE" && (
          <div className="rounded-2xl p-4 bg-[#070811] border border-[var(--border)] space-y-2 text-xs">
            <div className="font-bold text-white flex items-center gap-1.5">
              <ShieldAlert className="w-4 h-4 text-[var(--accent)]" aria-hidden="true" />
              Additional Market Proof Needed
            </div>
            <p className="text-[#969cb8] leading-relaxed">
              {verdict.insufficiency_reason ||
                "Not enough independent multi-source signals were retrieved."}
            </p>
            {onDeepScout && (
              <button
                type="button"
                disabled={deepScoutBusy}
                onClick={onDeepScout}
                className="btn-cobalt-glow px-4 py-2 rounded-full text-xs font-bold inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
              >
                {deepScoutBusy && <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />}
                {deepScoutBusy ? "Running Deep Research..." : "Run Deep Market Research"}
              </button>
            )}
          </div>
        )}

        {Object.keys(verdict.weights || {}).length > 0 && (
          <div className="flex flex-wrap gap-1.5 pt-1">
            {Object.entries(verdict.weights).map(([dimKey, pct]) => (
              <span
                key={dimKey}
                className="px-2 py-0.5 rounded-lg text-[10px] font-mono bg-[#070811] border border-[var(--border)] text-[#9ea5c8] capitalize"
              >
                {dimKey.replace("_", " ")} {pct}%
              </span>
            ))}
          </div>
        )}
      </div>

      {/* Tile 2: 4 Viability Gates */}
      <div className="lg:col-span-4 obsidian-card rounded-3xl p-6 space-y-3">
        <div className="flex items-center justify-between gap-2">
          <div className="text-[11px] font-bold uppercase tracking-wider text-[#8f96b8]">
            4 Viability Gates
          </div>
          <span className="text-[10px] font-mono text-[#8f96b8]">
            {verdict.gate_details.filter((g) => g.passed).length} / {verdict.gate_details.length} Clear
          </span>
        </div>
        <div className="grid grid-cols-2 gap-2.5 text-xs">
          {verdict.gate_details.map((g) => (
            <div
              key={g.gate}
              title={g.reason}
              className="p-3 rounded-2xl border space-y-1 transition hover:-translate-y-0.5"
              style={{
                backgroundColor: g.passed ? "var(--verdict-go-bg)" : "var(--verdict-nogo-bg)",
                borderColor: g.passed ? "rgba(52,211,153,0.28)" : "rgba(251,113,133,0.35)",
                color: g.passed ? "var(--verdict-go)" : "var(--verdict-nogo)",
              }}
            >
              <div className="font-extrabold capitalize flex justify-between gap-1">
                <span>{g.gate}</span>
                <span className="font-mono">{g.passed ? "PASS" : "FAIL"}</span>
              </div>
              <div className="opacity-90 line-clamp-2 text-[11px] leading-snug">{g.reason}</div>
            </div>
          ))}
        </div>
      </div>

      {/* Tile 3: Sensitivity & Stability */}
      <div className="lg:col-span-3 cobalt-spotlight-card rounded-3xl p-6 space-y-3 flex flex-col justify-between text-white">
        <div>
          <div className="text-[11px] font-bold uppercase tracking-wider text-white/80">
            Stress-Test Stability
          </div>
          <div className="text-2xl font-black font-mono mt-1">
            {verdict.sensitivity.flipped} / {verdict.sensitivity.runs} Flips
          </div>
          <p className="text-xs text-white/85 mt-1 leading-relaxed">
            Evaluated across +/-20% weight shifts on every scoring factor.
          </p>
        </div>
        {verdict.sensitivity.flip_triggers.length > 0 ? (
          <div className="text-xs rounded-2xl p-3 bg-white/15 border border-white/25 text-white">
            Key driver:{" "}
            <strong className="capitalize">
              {verdict.sensitivity.flip_triggers[0].target_dimension.replace("_", " ")} (
              {verdict.sensitivity.flip_triggers[0].perturbation.replace(/_/g, " ")})
            </strong>
          </div>
        ) : (
          <div className="text-[11px] rounded-2xl p-3 bg-white/12 border border-white/20 text-white/90">
            Zero flips recorded under +/-20% weight stress.
          </div>
        )}
      </div>

      {/* Tile 4: 6-Factor Chart + Compact 2-Column Evidence Grid */}
      <div className="lg:col-span-8 obsidian-card rounded-3xl p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-base font-extrabold text-white">Six Evidence-Backed Factors</h3>
            <p className="text-[11px] text-[#8f96b8] mt-0.5">
              Compare normalized factor scores vs. citation confidence, inspect excerpts, or challenge a claim live.
            </p>
          </div>
          <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold text-[#8f96b8]">
            <Sliders className="w-3.5 h-3.5 text-[var(--accent)]" aria-hidden="true" />
            Click Challenge to stress-test any score
          </span>
        </div>

        {orderedScores.length > 0 && (
          <GreenlightBarMultipleChart
            title="Factor Performance vs. Evidence Confidence"
            description="Factor score normalized to 100% against retrieval citation confidence"
            primaryLabel="Factor Score %"
            secondaryLabel="Evidence Conf %"
            primaryColor="#3b82f6"
            secondaryColor="#34d399"
            heightClass="h-44"
            className="!p-4 !bg-[#070811]"
            data={orderedScores.map((s) => ({
              name: s.dimension.replace("_", " ").split(" ")[0],
              primary: Math.round((s.score / 5) * 100),
              secondary: Math.round(s.confidence * 100),
            }))}
          />
        )}

        {lastChallenge && (
          <div
            data-testid="challenge-ruling-banner"
            className="p-4 rounded-2xl border border-[#60a5fa]/50 bg-[#0c0e1d] space-y-2 text-xs animate-scale-in"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 font-extrabold text-white capitalize">
                <Scale className="w-3.5 h-3.5 text-[#60a5fa]" aria-hidden="true" />
                Critic Ruling · {(lastChallenge.dimension ?? "claim").replace("_", " ")}
              </span>
              <span
                className="px-2.5 py-0.5 rounded-full text-[10px] font-mono font-extrabold uppercase"
                style={{
                  backgroundColor:
                    lastChallenge.critic_decision === "penalized"
                      ? "var(--verdict-pivot-bg)"
                      : "var(--verdict-go-bg)",
                  color:
                    lastChallenge.critic_decision === "penalized"
                      ? "var(--verdict-pivot)"
                      : "var(--verdict-go)",
                }}
              >
                {lastChallenge.critic_decision} ({lastChallenge.score_delta >= 0 ? `+${lastChallenge.score_delta}` : lastChallenge.score_delta})
              </span>
            </div>
            <p className="text-[#cbd0ee] leading-relaxed">
              <strong className="text-white">Skeptic:</strong> {lastChallenge.skeptic_argument}
            </p>
            <p className="text-[#969cb8] leading-relaxed">
              <strong className="text-[#e0e4ff]">Critic:</strong> {lastChallenge.critic_rationale}
            </p>
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {orderedScores.map((s) => {
            const activeItemKey = selectedEvidenceKey?.startsWith(`${s.dimension}:`)
              ? selectedEvidenceKey.slice(s.dimension.length + 1)
              : null;
            const activeEvidenceItem = activeItemKey
              ? evidence.find((e) => e.evidence_id === activeItemKey)
              : null;
            const scoreBadgeStyle =
              s.score >= 4
                ? { bg: "var(--verdict-go-bg)", fg: "var(--verdict-go)" }
                : s.score >= 3
                  ? { bg: "rgba(59,130,246,0.18)", fg: "#93c5fd" }
                  : { bg: "var(--verdict-nogo-bg)", fg: "var(--verdict-nogo)" };

            return (
              <div
                key={s.dimension}
                className="p-3.5 rounded-2xl border border-[var(--border)] bg-[#070811] hover:border-[var(--border-strong)] transition flex flex-col justify-between gap-2.5"
              >
                <div className="space-y-2">
                  <div className="flex items-start justify-between gap-2 text-xs">
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5">
                        <span className="font-extrabold capitalize text-sm text-white truncate">
                          {s.dimension.replace("_", " ")}
                        </span>
                        {lastChallenge?.dimension === s.dimension && (
                          <span
                            className="px-1.5 py-0.5 rounded text-[9px] font-mono font-bold uppercase shrink-0"
                            style={{
                              backgroundColor:
                                lastChallenge.critic_decision === "penalized"
                                  ? "var(--verdict-pivot-bg)"
                                  : "var(--verdict-go-bg)",
                              color:
                                lastChallenge.critic_decision === "penalized"
                                  ? "var(--verdict-pivot)"
                                  : "var(--verdict-go)",
                            }}
                          >
                            {lastChallenge.critic_decision === "penalized"
                              ? `${lastChallenge.score_delta}`
                              : "Defended"}
                          </span>
                        )}
                      </div>
                      <div className="text-[10px] font-mono text-[#7c84aa] truncate mt-0.5">
                        {s.model}
                      </div>
                    </div>
                    <div className="flex items-center gap-1.5 shrink-0">
                      <span
                        className="px-2 py-0.5 rounded-lg font-mono font-extrabold text-xs"
                        style={{ backgroundColor: scoreBadgeStyle.bg, color: scoreBadgeStyle.fg }}
                      >
                        {s.score.toFixed(1)}/5
                      </span>
                      {onChallenge && (
                        <button
                          type="button"
                          disabled={challengeBusyDim === s.dimension}
                          onClick={() =>
                            onChallenge(
                              s.dimension,
                              s.reason,
                              counterHints[s.dimension]?.trim() || s.reason,
                            )
                          }
                          className="btn-glass-pill px-2.5 py-1 rounded-xl text-[11px] font-bold inline-flex items-center gap-1 cursor-pointer disabled:opacity-50"
                        >
                          {challengeBusyDim === s.dimension && (
                            <Loader2 className="w-3 h-3 animate-spin" aria-hidden="true" />
                          )}
                          {challengeBusyDim === s.dimension ? "Checking..." : "Challenge"}
                        </button>
                      )}
                    </div>
                  </div>

                  <p className="text-[11px] text-[#969cb8] leading-relaxed">
                    {s.reason.replace(/,\s*confidence=\d+(?:\.\d+)?/gi, "")}
                  </p>

                  <div className="flex flex-wrap items-center justify-between gap-1.5">
                    <div className="flex flex-wrap gap-1.5">
                      {s.evidence_ids.map((eid) => {
                        const compositeKey = `${s.dimension}:${eid}`;
                        const isSelected = selectedEvidenceKey === compositeKey;
                        return (
                          <button
                            key={eid}
                            type="button"
                            onClick={() =>
                              setSelectedEvidenceKey((prev) =>
                                prev === compositeKey ? null : compositeKey,
                              )
                            }
                            aria-expanded={isSelected}
                            className="px-2 py-0.5 rounded-lg font-mono text-[10px] border cursor-pointer transition"
                            style={{
                              backgroundColor: isSelected ? "rgba(37,99,235,0.28)" : "#101326",
                              borderColor: isSelected ? "#60a5fa" : "var(--border)",
                              color: isSelected ? "#ffffff" : "#cbd0ee",
                            }}
                          >
                            [{eid}]
                          </button>
                        );
                      })}
                    </div>
                    <span className="text-[10px] font-mono text-[#7c84aa]">
                      {(s.confidence * 100).toFixed(0)}% conf
                    </span>
                  </div>

                  {activeItemKey && (
                    <div className="rounded-xl p-2.5 bg-[#0c0e1d] border border-[#2563eb]/50 text-[11px] space-y-1 animate-fade-up">
                      <div className="flex flex-wrap items-center justify-between gap-1.5">
                        <span className="font-mono font-bold text-[#bfdbfe]">
                          Citation [{activeItemKey}]
                        </span>
                        {activeEvidenceItem && (
                          <span className="px-2 py-0.5 rounded-full text-[9px] font-mono uppercase bg-[#15182e] text-[#cbd0ee]">
                            {activeEvidenceItem.source} · {activeEvidenceItem.retrieved_at}
                          </span>
                        )}
                      </div>
                      <p className="text-[#cbd0ee] leading-relaxed">
                        {activeEvidenceItem
                          ? `“${activeEvidenceItem.quote}”`
                          : "Verified signal chunk linked from the current evidence packet."}
                      </p>
                      {safeExternalUrl(activeEvidenceItem?.url) && (
                        <a
                          href={safeExternalUrl(activeEvidenceItem?.url)!}
                          target="_blank"
                          rel="noreferrer noopener"
                          className="inline-flex items-center gap-1 text-[10px] font-semibold text-[#60a5fa] hover:underline"
                        >
                          Inspect original thread
                          <ExternalLink className="w-3 h-3" aria-hidden="true" />
                        </a>
                      )}
                    </div>
                  )}
                </div>

                {onChallenge && (
                  <input
                    aria-label={`Optional objection angle for ${s.dimension.replace("_", " ")}`}
                    placeholder="Optional counter-evidence hint..."
                    value={counterHints[s.dimension] ?? ""}
                    onChange={(e) =>
                      setCounterHints((prev) => ({ ...prev, [s.dimension]: e.target.value }))
                    }
                    className="w-full h-8 px-2.5 rounded-lg border border-[var(--border)] bg-[#05060b] text-[11px] text-[#cbd0ee] placeholder:text-[#5d658a] focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-[#60a5fa]"
                  />
                )}
              </div>
            );
          })}
        </div>
      </div>

      {/* Tile 5: Path to a Stronger GO + Trajectory & Baseline Margin */}
      <div className="lg:col-span-4 obsidian-card rounded-3xl p-6 flex flex-col justify-between gap-4">
        <div className="space-y-3.5">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-base font-extrabold text-white">
              <ArrowUpRight className="w-4 h-4 text-[var(--accent)]" aria-hidden="true" />
              Path to a Stronger GO
            </div>
            <span className="px-2.5 py-0.5 rounded-full text-[10px] font-mono font-bold bg-[#14172b] border border-[var(--border)] text-[#93c5fd]">
              {verdict.what_would_make_go.length} levers
            </span>
          </div>

          {/* Score Readiness & GO Floor Delta */}
          <div className="rounded-2xl p-3.5 bg-[#070811] border border-[var(--border)] grid grid-cols-3 gap-2 text-center text-xs">
            <div>
              <div className="text-[10px] uppercase tracking-wider text-[#7c84aa]">Current</div>
              <div className="font-mono font-black text-base text-white mt-0.5">
                {verdict.score.toFixed(1)}
              </div>
            </div>
            <div>
              <div className="text-[10px] uppercase tracking-wider text-[#7c84aa]">GO Floor</div>
              <div className="font-mono font-black text-base text-[#93c5fd] mt-0.5">
                {verdict.thresholds?.T_go ?? 70}
              </div>
            </div>
            <div>
              <div className="text-[10px] uppercase tracking-wider text-[#7c84aa]">Gap</div>
              <div
                className="font-mono font-black text-base mt-0.5"
                style={{
                  color:
                    verdict.score >= (verdict.thresholds?.T_go ?? 70)
                      ? "var(--verdict-go)"
                      : "var(--verdict-pivot)",
                }}
              >
                {verdict.score >= (verdict.thresholds?.T_go ?? 70)
                  ? "Cleared"
                  : `+${Math.max(0, (verdict.thresholds?.T_go ?? 70) - verdict.score).toFixed(1)}`}
              </div>
            </div>
          </div>

          {verdict.what_would_make_go.length === 0 ? (
            <div className="space-y-2.5">
              <div className="p-4 rounded-2xl border border-[var(--border)] bg-[#070811] text-xs space-y-2">
                <div className="font-bold text-white">
                  {verdict.verdict === "GO" && verdict.stability === "STABLE"
                    ? "All Stability Benchmarks Satisfied"
                    : failedGates.length > 0
                      ? "Gate Clearance Required First"
                      : "Multi-Factor Lift Required"}
                </div>
                <p className="text-[#8f96b8] leading-relaxed">
                  {verdict.verdict === "GO" && verdict.stability === "STABLE"
                    ? "Every scoring factor passes threshold safeguards across +/-20% sensitivity stress-tests."
                    : failedGates.length > 0
                      ? `Resolve failing viability gate(s) (${failedGates.map((g) => g.gate).join(", ")}) above to unlock GO score-lift simulations.`
                      : `Score ${verdict.score.toFixed(1)} needs +${goGap.toFixed(1)} pts across 2+ dimensions to cross ${goFloor} (no single factor can reach GO alone).`}
                </p>
              </div>
              {failedGates.length === 0 &&
                !(verdict.verdict === "GO" && verdict.stability === "STABLE") &&
                multiFactorTargets.length > 0 && (
                  <div className="p-3.5 rounded-2xl border border-[var(--border)] bg-[#070811] space-y-2 text-xs">
                    <div className="text-[10px] font-bold uppercase tracking-wider text-[#7c84aa]">
                      Highest-Impact Factor Targets
                    </div>
                    {multiFactorTargets.map((t, idx) => (
                      <div
                        key={t.dimension}
                        className="p-2.5 rounded-xl bg-[#0c0e1d] border border-[var(--border)] space-y-2 text-[11px]"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <div className="min-w-0">
                            <span className="font-bold text-white capitalize truncate">
                              {t.dimension.replace("_", " ")}
                            </span>
                            <span className="text-[#7c84aa] ml-1.5 font-mono">
                              {t.current.toFixed(1)} → 4.0 ({t.weightPct}%)
                            </span>
                          </div>
                          <span className="font-mono font-bold text-[#93c5fd] shrink-0">
                            +{t.liftPts} pts
                          </span>
                        </div>
                        {idx === 0 && onApplyWhatIf && (
                          <button
                            type="button"
                            disabled={whatifBusy}
                            onClick={() =>
                              onApplyWhatIf(
                                t.dimension,
                                `Raise ${t.dimension.replace("_", " ")} from ${t.current.toFixed(1)} to 4.0 and tighten delivery scope`,
                              )
                            }
                            className="btn-cobalt-glow w-full h-8 rounded-lg font-bold inline-flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-50"
                          >
                            {whatifBusy && <Loader2 className="w-3 h-3 animate-spin" aria-hidden="true" />}
                            {whatifBusy
                              ? `Computing v${verdict.version + 1}...`
                              : `Apply Lift & Compute v${verdict.version + 1}`}
                          </button>
                        )}
                      </div>
                    ))}
                  </div>
                )}
            </div>
          ) : (
            <div className="space-y-2.5">
              {verdict.what_would_make_go.map((p, idx) => (
                <div
                  key={idx}
                  className="p-3.5 rounded-2xl border border-[var(--border)] bg-[#070811] space-y-2 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="px-2 py-0.5 rounded-md text-[10px] font-mono uppercase bg-[#14172b] text-[#93c5fd] border border-[var(--border)]">
                      {p.target_dimension.replace("_", " ")}
                    </span>
                    <span className="font-mono font-bold text-[11px] text-[var(--verdict-go)]">
                      → {p.new_score} · {p.new_verdict} ({p.new_stability})
                    </span>
                  </div>
                  <div className="font-semibold text-white leading-snug">{p.change}</div>
                  {onApplyWhatIf && (
                    <button
                      type="button"
                      disabled={whatifBusy}
                      onClick={() => onApplyWhatIf(p.target_dimension, p.change)}
                      className="btn-cobalt-glow w-full h-9 rounded-xl font-bold inline-flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50"
                    >
                      {whatifBusy && <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />}
                      {whatifBusy ? `Computing v${verdict.version + 1}...` : `Apply & Compute v${verdict.version + 1}`}
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>

        {orderedScores.length > 0 && (
          <div className="space-y-2.5">
            <div className="rounded-2xl p-3 bg-[#070811] border border-[var(--border)] flex items-center justify-between gap-2 text-[11px]">
              <span className="text-[#8f96b8]">
                Lowest Factor:{" "}
                <strong className="text-white capitalize">
                  {(
                    verdict.weakest_dimension ||
                    [...orderedScores].sort((a, b) => a.score - b.score)[0]?.dimension ||
                    "feasibility"
                  ).replace("_", " ")}
                </strong>
              </span>
              <span className="font-mono font-bold text-[#93c5fd]">
                {orderedScores.filter((s) => s.score >= 3.0).length}/{orderedScores.length} ≥ 3.0
              </span>
            </div>
            <GreenlightBarNegativeChart
              title="Margin vs 3.0 GO Baseline"
              description="Dimension scores relative to 3.0 target"
              valueLabel="Margin"
              data={orderedScores.map((s) => ({
                label: s.dimension.replace("_", " ").slice(0, 6),
                value: Number((s.score - 3.0).toFixed(1)),
              }))}
              heightClass="h-52"
              className="!p-4 !bg-[#070811]"
            />
          </div>
        )}
      </div>
    </div>
  );
}
