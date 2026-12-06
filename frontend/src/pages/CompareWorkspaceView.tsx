import { useState } from "react";
import { ArrowUpRight, GitCompare, Layers, Search } from "lucide-react";
import { RadarComparison } from "../components/domain/RadarComparison";
import { GreenlightBarNegativeChart } from "../components/ui/GreenlightCharts";
import { ObsidianSelect } from "../components/ui/ObsidianSelect";
import type { IdeaSummary, VerdictResult } from "../types/domain";

interface CompareWorkspaceViewProps {
  ideasHistory: IdeaSummary[];
  compareA: VerdictResult | null;
  compareB: VerdictResult | null;
  loadingVersionId: string | null;
  onInspectVersions: (ideaId: string, title: string) => void;
  onComparePair?: (ideaAId: string, ideaBId: string) => void;
  onLoadSampleComparison: (a: VerdictResult, b: VerdictResult) => void;
}

const SAMPLE_V1: VerdictResult = {
  idea_id: "sample_idea",
  version: 1,
  run_id: "sample_v1",
  verdict: "PIVOT",
  stability: "BORDERLINE",
  score: 68.2,
  confidence: 0.72,
  gates: { evidence: "pass", feasibility: "pass", risk: "pass", duplicate: "pass" },
  gate_details: [],
  weights: {},
  thresholds: { T_go: 70, T_no: 50, floor: 1.5 },
  scores: [
    { dimension: "demand_pain", score: 3.4, confidence: 0.8, evidence_ids: [], features: {}, reason: "General DevOps alerts", rubric_version: "r1", model: "core" },
    { dimension: "competition", score: 2.0, confidence: 0.7, evidence_ids: [], features: {}, reason: "Broad generalist overlap", rubric_version: "r1", model: "core" },
    { dimension: "differentiation", score: 3.0, confidence: 0.72, evidence_ids: [], features: {}, reason: "Telemetry hook", rubric_version: "r1", model: "core" },
    { dimension: "feasibility", score: 4.1, confidence: 0.85, evidence_ids: [], features: {}, reason: "Fits schedule", rubric_version: "r1", model: "core" },
    { dimension: "risk", score: 4.2, confidence: 0.85, evidence_ids: [], features: {}, reason: "Low risk", rubric_version: "r1", model: "core" },
    { dimension: "learning", score: 4.0, confidence: 0.82, evidence_ids: [], features: {}, reason: "High engineering value", rubric_version: "r1", model: "core" },
  ],
  weakest_dimension: "competition",
  insufficiency_reason: null,
  what_would_make_go: [],
  sensitivity: { runs: 14, flipped: 3, flip_triggers: [] },
  versions: {},
};

const SAMPLE_V2: VerdictResult = {
  ...SAMPLE_V1,
  version: 2,
  run_id: "sample_v2",
  verdict: "GO",
  stability: "STABLE",
  score: 77.6,
  confidence: 0.84,
  scores: [
    { dimension: "demand_pain", score: 4.2, confidence: 0.86, evidence_ids: [], features: {}, reason: "Targeted Kubernetes NetworkPolicy debugging", rubric_version: "r1", model: "core" },
    { dimension: "competition", score: 3.6, confidence: 0.82, evidence_ids: [], features: {}, reason: "Focused CI packet-drop wedge", rubric_version: "r1", model: "core" },
    { dimension: "differentiation", score: 4.1, confidence: 0.84, evidence_ids: [], features: {}, reason: "Automated network policy generator", rubric_version: "r1", model: "core" },
    { dimension: "feasibility", score: 4.3, confidence: 0.88, evidence_ids: [], features: {}, reason: "Scoped cleanly for MVP", rubric_version: "r1", model: "core" },
    { dimension: "risk", score: 4.4, confidence: 0.86, evidence_ids: [], features: {}, reason: "Read-only diagnostics", rubric_version: "r1", model: "core" },
    { dimension: "learning", score: 4.2, confidence: 0.84, evidence_ids: [], features: {}, reason: "Strong systems depth", rubric_version: "r1", model: "core" },
  ],
};

export function CompareWorkspaceView({
  ideasHistory,
  compareA,
  compareB,
  loadingVersionId,
  onInspectVersions,
  onComparePair,
  onLoadSampleComparison,
}: CompareWorkspaceViewProps) {
  const [query, setQuery] = useState("");
  const [selectedA, setSelectedA] = useState("");
  const [selectedB, setSelectedB] = useState("");
  const activeA = compareA ?? SAMPLE_V1;
  const activeB = compareB ?? (compareA ? undefined : SAMPLE_V2);
  const usingSample = !compareA;

  const filteredIdeas = ideasHistory.filter((i) =>
    i.title.toLowerCase().includes(query.trim().toLowerCase()),
  );
  const pairA = selectedA || ideasHistory[0]?.id || "";
  const pairB = selectedB || ideasHistory[1]?.id || "";
  const peakScore = ideasHistory.reduce((mx, i) => Math.max(mx, i.score ?? 0), 0);

  return (
    <section className="space-y-6 animate-fade-up">
      {/* Top Telemetry KPI Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="obsidian-card rounded-3xl p-5 space-y-1.5">
          <div className="text-xs font-semibold text-[#8f96b8] flex items-center justify-between">
            <span>Saved Concepts</span>
            <Layers className="w-4 h-4 text-[var(--primary-glow)]" aria-hidden="true" />
          </div>
          <div className="text-3xl font-black font-mono text-white">{ideasHistory.length}</div>
          <div className="text-[11px] text-[#8f96b8]">Tracked in workspace history</div>
        </div>

        <div className="obsidian-card rounded-3xl p-5 space-y-1.5">
          <div className="text-xs font-semibold text-[#8f96b8] flex items-center justify-between">
            <span>Peak Saved Score</span>
            <ArrowUpRight className="w-4 h-4 text-[var(--verdict-go)]" aria-hidden="true" />
          </div>
          <div className="text-3xl font-black font-mono text-white">
            {peakScore > 0 ? peakScore.toFixed(1) : activeB?.score.toFixed(1) ?? activeA.score.toFixed(1)}
          </div>
          <div className="text-[11px] text-[#8f96b8]">Highest evaluation recorded</div>
        </div>

        <div className="obsidian-card rounded-3xl p-5 space-y-1.5">
          <div className="text-xs font-semibold text-[#8f96b8] flex items-center justify-between">
            <span>Active Baseline</span>
            <GitCompare className="w-4 h-4 text-[#60a5fa]" aria-hidden="true" />
          </div>
          <div className="text-3xl font-black font-mono text-white">v{activeA.version}</div>
          <div className="text-[11px] text-[#8f96b8]">
            {activeA.verdict} · {activeA.score.toFixed(1)} pts
          </div>
        </div>

        <div className="cobalt-spotlight-card rounded-3xl p-5 space-y-1.5 text-white">
          <div className="text-xs font-semibold text-white/85 flex items-center justify-between">
            <span>Evolution Lift</span>
            <ArrowUpRight className="w-4 h-4" aria-hidden="true" />
          </div>
          <div className="text-3xl font-black font-mono">
            {activeB
              ? `${activeB.score - activeA.score >= 0 ? "+" : ""}${(activeB.score - activeA.score).toFixed(1)}`
              : "Ready"}
          </div>
          <div className="text-[11px] text-white/80">
            {usingSample ? "Interactive benchmark preview" : "Net score gain across versions"}
          </div>
        </div>
      </div>

      {/* Main 12-Col Comparison Studio */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
        {/* Left Concept & Revision Selector */}
        <div className="xl:col-span-5 obsidian-card rounded-3xl p-6 space-y-4">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-extrabold text-white">Concept &amp; Revision Explorer</h2>
              <p className="text-xs text-[#8f96b8] mt-0.5">
                Pick any saved concept to plot v1 vs latest iterations cleanly.
              </p>
            </div>
            <button
              type="button"
              onClick={() => onLoadSampleComparison(SAMPLE_V1, SAMPLE_V2)}
              className="btn-glass-pill px-3 py-1.5 rounded-full text-[11px] font-bold cursor-pointer shrink-0"
            >
              Benchmark Diff
            </button>
          </div>

          <div className="relative">
            <Search
              className="w-4 h-4 text-[#6f779c] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none"
              aria-hidden="true"
            />
            <input
              placeholder="Filter concepts by title..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              className="w-full h-10 pl-10 pr-3.5 rounded-xl border border-[var(--border)] bg-[#06070d] text-xs text-white placeholder:text-[#6f779c] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)]"
            />
          </div>

          {ideasHistory.length >= 2 && onComparePair && (
            <div className="rounded-2xl p-3.5 bg-[#070811] border border-[var(--border)] space-y-2.5">
              <div className="text-[11px] font-bold uppercase tracking-wider text-[#8f96b8]">
                Compare Two Saved Concepts
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                <ObsidianSelect
                  ariaLabel="Concept A"
                  value={pairA}
                  onChange={setSelectedA}
                  options={ideasHistory.map((idea) => ({
                    value: idea.id,
                    label: idea.title,
                    dotColor: idea.verdict === "GO" ? "#34d399" : "#60a5fa",
                  }))}
                />
                <ObsidianSelect
                  ariaLabel="Concept B"
                  value={pairB}
                  onChange={setSelectedB}
                  options={ideasHistory.map((idea) => ({
                    value: idea.id,
                    label: idea.title,
                    dotColor: idea.verdict === "GO" ? "#34d399" : "#60a5fa",
                  }))}
                />
              </div>
              <button
                type="button"
                disabled={!pairA || !pairB || pairA === pairB}
                onClick={() => onComparePair(pairA, pairB)}
                className="btn-cobalt-glow w-full h-9 rounded-full text-[11px] font-bold cursor-pointer disabled:opacity-45"
              >
                Compare Selected Ideas
              </button>
            </div>
          )}

          {filteredIdeas.length === 0 ? (
            <div className="rounded-2xl p-5 bg-[#070811] border border-[var(--border)] space-y-2 text-xs">
              <div className="font-bold text-white">Showing Interactive Benchmark Evolution</div>
              <p className="text-[#8f96b8] leading-relaxed">
                Your live evaluations will appear here as soon as you run Idea Validator or apply a Scope Pivot simulation.
              </p>
              <div className="pt-1 grid grid-cols-2 gap-2 text-[11px]">
                <div className="p-2.5 rounded-xl bg-[#0c0e1d] border border-[var(--border)]">
                  <div className="text-[#8f96b8]">Baseline (v1)</div>
                  <div className="font-mono font-bold text-white mt-0.5">PIVOT · 68.2</div>
                </div>
                <div className="p-2.5 rounded-xl bg-[#0c0e1d] border border-[var(--border)]">
                  <div className="text-[#8f96b8]">Scoped (v2)</div>
                  <div className="font-mono font-bold text-[#34d399] mt-0.5">GO · 77.6 (+9.4)</div>
                </div>
              </div>
            </div>
          ) : (
            <div className="space-y-2.5 max-h-[380px] overflow-y-auto pr-1">
              {filteredIdeas.map((idea) => (
                <button
                  key={idea.id}
                  type="button"
                  onClick={() => onInspectVersions(idea.id, idea.title)}
                  className="w-full p-4 rounded-2xl border border-[var(--border)] bg-[#070811] hover:border-[var(--border-strong)] flex items-center justify-between gap-3 text-left transition cursor-pointer"
                >
                  <div className="min-w-0">
                    <div className="font-extrabold text-xs text-white truncate">{idea.title}</div>
                    <div className="text-[11px] text-[#8f96b8] mt-0.5">
                      v{idea.latest_version} · {idea.verdict ?? "Draft"} ({idea.score ?? "--"})
                    </div>
                  </div>
                  <span className="btn-glass-pill px-3 py-1.5 rounded-full font-bold text-[11px] shrink-0">
                    {loadingVersionId === idea.id ? "Loading..." : "Load Radar"}
                  </span>
                </button>
              ))}
            </div>
          )}

          {/* Factor Delta Pills Matrix */}
          {activeB && (
            <div className="rounded-2xl p-4 bg-[#070811] border border-[var(--border)] space-y-2.5">
              <div className="text-[11px] font-bold uppercase tracking-wider text-[#8f96b8]">
                Factor Delta Matrix (v{activeA.version} -&gt; v{activeB.version})
              </div>
              <div className="grid grid-cols-2 gap-2">
                {activeA.scores.map((rowA) => {
                  const rowB = activeB.scores.find((s) => s.dimension === rowA.dimension);
                  const diff = rowB ? Number((rowB.score - rowA.score).toFixed(1)) : 0;
                  return (
                    <div
                      key={rowA.dimension}
                      className="px-3 py-2 rounded-xl bg-[#0d0f1d] border border-[var(--border)] flex items-center justify-between text-[11px]"
                    >
                      <span className="capitalize text-[#cbd0ee] truncate">
                        {rowA.dimension.replace("_", " ")}
                      </span>
                      <span
                        className="font-mono font-bold"
                        style={{
                          color:
                            diff > 0
                              ? "var(--verdict-go)"
                              : diff < 0
                                ? "var(--verdict-nogo)"
                                : "#8f96b8",
                        }}
                      >
                        {diff > 0 ? `+${diff}` : diff}
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {activeB && (
            <GreenlightBarNegativeChart
              title="Score Shift Delta by Dimension"
              description={`Net change from v${activeA.version} to v${activeB.version}`}
              valueLabel="Delta"
              data={activeA.scores.map((rowA) => {
                const rowB = activeB.scores.find((s) => s.dimension === rowA.dimension);
                const diff = rowB ? Number((rowB.score - rowA.score).toFixed(1)) : 0;
                return {
                  label: rowA.dimension.replace("_", " ").slice(0, 6),
                  value: diff,
                };
              })}
              heightClass="h-40"
              className="!p-4 !bg-[#070811]"
            />
          )}
        </div>

        {/* Right Full Radar Visual */}
        <div className="xl:col-span-7 space-y-4">
          {usingSample && (
            <div className="px-4 py-2.5 rounded-2xl bg-[#101326] border border-[var(--border-strong)] text-xs text-[#cbd0ee] flex items-center justify-between gap-2">
              <span>Previewing benchmark comparison: Generic Monitor (v1) vs Scoped Debugger (v2)</span>
              <span className="px-2 py-0.5 rounded-full text-[10px] font-mono font-bold bg-[#2563eb] text-white border border-[#93c5fd]/40 shadow-[0_0_12px_-3px_rgba(59,130,246,0.65)]">
                SAMPLE DIFF
              </span>
            </div>
          )}
          <RadarComparison
            titleA={`v${activeA.version} (${activeA.score.toFixed(1)})`}
            scoresA={activeA.scores}
            titleB={activeB ? `v${activeB.version} (${activeB.score.toFixed(1)})` : undefined}
            scoresB={activeB?.scores}
          />
        </div>
      </div>
    </section>
  );
}
