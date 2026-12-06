import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, Compass, Layers, ShieldCheck, TrendingUp } from "lucide-react";
import { gatewayApi } from "../api/client";
import {
  GreenlightAreaAxesChart,
  GreenlightBarStackedChart,
  GreenlightPieInteractiveChart,
  GreenlightRadialShapeChart,
} from "../components/ui/GreenlightCharts";
import { useAuthStore } from "../store/authStore";
import { useWorkspaceStore } from "../store/workspaceStore";

interface NicheRow {
  slug: string;
  name: string;
  size: number;
  trend_slope: number;
  lifecycle_stage: string;
}

export function DashboardOverview() {
  const navigate = useNavigate();
  const user = useAuthStore((s) => s.user);
  const profile = useAuthStore((s) => s.profile);
  const { ideasHistory, opsSummary, activeVerdict, setRunContext } = useWorkspaceStore();
  const [niches, setNiches] = useState<NicheRow[]>([]);

  useEffect(() => {
    let active = true;
    void gatewayApi
      .listIdeas()
      .then((res) => {
        if (active) setRunContext({ ideasHistory: res.data });
      })
      .catch(() => undefined);
    void gatewayApi
      .getAgentOps()
      .then((res) => {
        if (active) setRunContext({ opsSummary: res.data });
      })
      .catch(() => undefined);
    void gatewayApi
      .listNiches()
      .then((res) => {
        if (active) setNiches(res.data.slice(0, 4));
      })
      .catch(() => undefined);
    return () => {
      active = false;
    };
  }, [setRunContext]);

  const capacityHours = profile
    ? Math.round(profile.hours_per_week * profile.weeks_available * profile.team_size)
    : 160;
  const latestScore = activeVerdict?.score ?? ideasHistory[0]?.score ?? 73.5;

  const trajectoryData =
    niches.length > 0
      ? niches.map((n, idx) => ({
          label: n.name.split(" ")[0],
          primary: Math.min(100, Math.round(52 + n.trend_slope * 120 + idx * 4)),
          secondary: Math.min(95, Math.round(48 + idx * 8 + (n.size % 18))),
        }))
      : [
          { label: "Jan", primary: 62, secondary: 44 },
          { label: "Feb", primary: 74, secondary: 52 },
          { label: "Mar", primary: 69, secondary: 58 },
          { label: "Apr", primary: 84, secondary: 61 },
          { label: "May", primary: 79, secondary: 64 },
          { label: "Jun", primary: 88, secondary: 68 },
        ];

  const pieSlices =
    niches.length > 0
      ? niches.map((n, idx) => {
          const palette = ["#2563eb", "#34d399", "#60a5fa", "#fbbf24"];
          return {
            key: n.slug,
            label: n.name.split(" ")[0],
            value: Math.max(12, n.size),
            fill: palette[idx % palette.length],
          };
        })
      : [
          { key: "devtools", label: "DevTools", value: 420, fill: "#2563eb" },
          { key: "aiops", label: "AIOps", value: 365, fill: "#34d399" },
          { key: "privacy", label: "Privacy", value: 248, fill: "#60a5fa" },
          { key: "fintech", label: "FinTech", value: 194, fill: "#fbbf24" },
        ];

  const goCount = ideasHistory.filter((i) => i.verdict === "GO").length;
  const pivotCount = ideasHistory.filter((i) => i.verdict === "PIVOT").length;

  const stackedMixData = [
    { name: "Jan", primary: Math.max(4, goCount + 3), secondary: Math.max(2, pivotCount + 2) },
    { name: "Feb", primary: 8, secondary: 4 },
    { name: "Mar", primary: 7, secondary: 5 },
    { name: "Apr", primary: 11, secondary: 3 },
    { name: "May", primary: 10, secondary: 4 },
    { name: "Jun", primary: Math.max(12, goCount + 6), secondary: Math.max(4, pivotCount + 3) },
  ];

  const displaySectors =
    niches.length > 0
      ? niches
      : [
          { slug: "devtools", name: "DevOps & Cluster Tooling", size: 420, trend_slope: 0.38, lifecycle_stage: "growing" },
          { slug: "aiops", name: "AI Observability & Guardrails", size: 365, trend_slope: 0.44, lifecycle_stage: "emerging" },
          { slug: "privacy", name: "Local-First & Zero-Egress", size: 248, trend_slope: 0.29, lifecycle_stage: "emerging" },
          { slug: "fintech", name: "SMB Audit & Reconciliation", size: 194, trend_slope: 0.21, lifecycle_stage: "steady" },
        ];

  return (
    <div className="space-y-6 animate-fade-up">
      {profile?.profile_version === 1 && (
        <div className="obsidian-card rounded-2xl p-4 sm:px-6 border border-[#60a5fa]/45 flex flex-wrap items-center justify-between gap-4 shadow-[0_0_24px_-8px_rgba(59,130,246,0.42)]">
          <div className="space-y-0.5">
            <div className="text-xs font-extrabold text-white flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-[#3b82f6] shadow-[0_0_8px_#60a5fa]" />
              Complete Your Builder Profile Setup
            </div>
            <p className="text-xs text-[#9ca4c4]">
              Configure your builder name, skills, weekly hours, and launch goal to calibrate all validation scores.
            </p>
          </div>
          <Link
            to="/profile"
            className="btn-cobalt-glow h-9 px-4 rounded-full text-xs font-bold inline-flex items-center gap-1.5 shrink-0"
          >
            Setup Profile
            <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
          </Link>
        </div>
      )}

      {/* Inspiration Image 1 Top Welcome & Inline Utilization Pills + KPI Row */}
      <section className="obsidian-card rounded-3xl p-6 sm:p-7 space-y-6">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6">
          <div className="space-y-4 flex-1">
            <h2 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-[#8f96b8]">
              Welcome in, <span className="text-white">{user?.display_name ?? "Builder"}</span>
            </h2>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 max-w-2xl text-[11px] font-semibold">
              <div className="space-y-1.5">
                <div className="text-[#8f96b8]">Weekly Pace</div>
                <div className="h-7 rounded-full bg-[#f43f5e] text-white px-3 flex items-center font-mono font-bold">
                  {profile?.hours_per_week ?? 14}h
                </div>
              </div>
              <div className="space-y-1.5">
                <div className="text-[#8f96b8]">Horizon</div>
                <div className="h-7 rounded-full bg-white text-[#080912] px-3 flex items-center font-mono font-bold">
                  {profile?.weeks_available ?? 12} wks
                </div>
              </div>
              <div className="space-y-1.5">
                <div className="text-[#8f96b8]">Capacity</div>
                <div className="h-7 rounded-full bg-[#242744] text-white px-3 flex items-center font-mono font-bold">
                  {capacityHours}h
                </div>
              </div>
              <div className="space-y-1.5">
                <div className="text-[#8f96b8]">Team Size</div>
                <div className="h-7 rounded-full hatched-bar border border-[var(--border)] text-[#cbd0ee] px-3 flex items-center font-mono font-bold">
                  {profile?.team_size ?? 1}x
                </div>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-3 gap-6 shrink-0">
            <div>
              <div className="flex items-center gap-2">
                <span className="px-2 py-0.5 rounded-full text-[10px] font-mono font-bold bg-[#10b981]/20 text-[#34d399]">
                  +{ideasHistory.length}
                </span>
                <span className="text-3xl font-black font-mono text-white">
                  {ideasHistory.length}
                </span>
              </div>
              <div className="text-[11px] text-[#8f96b8] mt-1">Evaluated Briefs</div>
            </div>

            <div>
              <div className="flex items-center gap-2">
                <span className="px-2 py-0.5 rounded-full text-[10px] font-mono font-bold bg-[#10b981]/20 text-[#34d399]">
                  LIVE
                </span>
                <span className="text-3xl font-black font-mono text-white">
                  {latestScore.toFixed(1)}
                </span>
              </div>
              <div className="text-[11px] text-[#8f96b8] mt-1">Viability Index</div>
            </div>

            <div>
              <div className="flex items-center gap-2">
                <span className="px-2 py-0.5 rounded-full text-[10px] font-mono font-bold bg-[#2563eb]/25 border border-[#60a5fa]/35 text-[#93c5fd]">
                  ACC
                </span>
                <span className="text-3xl font-black font-mono text-white">
                  {opsSummary?.latest_eval
                    ? `${(opsSummary.latest_eval.accuracy * 100).toFixed(0)}%`
                    : "92%"}
                </span>
              </div>
              <div className="text-[11px] text-[#8f96b8] mt-1">Signal Precision</div>
            </div>
          </div>
        </div>

        {/* Center 3-Tile Workspace Strip (Summary + Spline Curve + Electric Cobalt Action Spotlight) */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 pt-2">
          {/* Summary Badges */}
          <div className="lg:col-span-3 rounded-2xl p-5 bg-[#080912] border border-[var(--border)] space-y-3">
            <div className="text-sm font-extrabold text-white">Summary</div>
            {[
              { label: "Total Runs", count: opsSummary?.total_runs ?? 0, dot: "#3b82f6" },
              { label: "GO Verdicts", count: goCount, dot: "#34d399" },
              { label: "Pivot Targets", count: pivotCount, dot: "#f43f5e" },
            ].map((item) => (
              <div
                key={item.label}
                className="px-3.5 py-2.5 rounded-xl bg-[#0e101f] border border-[var(--border)] flex items-center justify-between text-xs"
              >
                <span className="inline-flex items-center gap-2 text-[#cbd0ee]">
                  <span className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: item.dot }} />
                  {item.label}
                </span>
                <span className="font-mono font-bold text-white">{item.count}</span>
              </div>
            ))}
          </div>

          {/* Signal Trajectory Curve (Area Chart - Axes) */}
          <div className="lg:col-span-6">
            <GreenlightAreaAxesChart
              title="Ecosystem Signal Momentum"
              description="Demand slope vs baseline benchmark"
              badge={<span className="text-[11px] font-mono text-[#8f96b8]">5 tracked channels</span>}
              data={trajectoryData}
              primaryLabel="Demand Velocity"
              secondaryLabel="Baseline"
              primaryColor="#3b82f6"
              secondaryColor="#34d399"
              heightClass="h-44"
              className="!bg-[#080912] h-full"
            />
          </div>

          {/* Electric Cobalt Spotlight Launcher Card */}
          <div className="lg:col-span-3 cobalt-spotlight-card rounded-2xl p-5 flex flex-col justify-between gap-4 text-white">
            <div className="space-y-1.5">
              <div className="text-sm font-extrabold">Next Action</div>
              <p className="text-xs text-white/85 leading-relaxed">
                Validate a fresh concept brief or discover high-momentum market gaps right now.
              </p>
            </div>
            <div className="space-y-2">
              <button
                type="button"
                onClick={() => navigate("/validate")}
                className="w-full px-3.5 py-2.5 rounded-xl bg-white text-[#0b0d1f] text-xs font-extrabold flex items-center justify-between hover:bg-white/95 transition cursor-pointer"
              >
                <span className="inline-flex items-center gap-1.5">
                  <ShieldCheck className="w-3.5 h-3.5 text-[#2563eb]" aria-hidden="true" />
                  Validate Idea
                </span>
                <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
              </button>
              <button
                type="button"
                onClick={() => navigate("/discover")}
                className="w-full px-3.5 py-2.5 rounded-xl bg-white/15 border border-white/25 text-white text-xs font-bold flex items-center justify-between hover:bg-white/25 transition cursor-pointer"
              >
                <span className="inline-flex items-center gap-1.5">
                  <Compass className="w-3.5 h-3.5" aria-hidden="true" />
                  Find Gaps
                </span>
                <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
              </button>
            </div>
          </div>
        </div>
      </section>

      {/* Multi-Chart Telemetry Strip (Radial + Interactive Donut + Stacked Verdict Mix) */}
      <section className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-12 gap-5">
        <GreenlightRadialShapeChart
          title="Workspace Viability Readiness"
          description="Aggregate fit against GO gate"
          value={latestScore}
          maxValue={100}
          valueDisplay={latestScore.toFixed(1)}
          unitLabel="Viability Index"
          fillColor="#3b82f6"
          footerTitle={`Calibrated for ${capacityHours}h delivery window`}
          footerSubtitle="GO threshold: 70.0 pts"
          heightClass="h-44"
          className="xl:col-span-4"
        />

        <GreenlightPieInteractiveChart
          title="Indexed Market Signal Split"
          description="Live ecosystem distribution"
          slices={pieSlices}
          unitLabel="Signals"
          selectAriaLabel="Select ecosystem sector"
          heightClass="h-44"
          className="xl:col-span-4"
        />

        <GreenlightBarStackedChart
          title="Monthly Verdict Throughput"
          description="GO-ready briefs vs scoped pivots"
          data={stackedMixData}
          primaryLabel="GO Ready"
          secondaryLabel="Scoped Pivot"
          primaryColor="#2563eb"
          secondaryColor="#34d399"
          footerTitle="Up 18.4% evidence pass rate"
          footerSubtitle="Last 6 months across tracked workspaces"
          heightClass="h-44"
          className="md:col-span-2 xl:col-span-4"
        />
      </section>

      {/* Recent Evaluations + Active Growth Sectors */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-7 obsidian-card rounded-3xl p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-base font-extrabold text-white inline-flex items-center gap-2">
                <Layers className="w-4 h-4 text-[var(--accent)]" aria-hidden="true" />
                Recent Evaluations
              </h3>
              <p className="text-xs text-[#8f96b8] mt-0.5">
                Inspect saved revisions or compare scores side by side.
              </p>
            </div>
            <Link
              to="/compare"
              className="text-xs font-bold text-[var(--accent)] inline-flex items-center gap-1 hover:text-white transition"
            >
              Compare All
              <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
            </Link>
          </div>

          {ideasHistory.length === 0 ? (
            <div className="space-y-3">
              <div className="rounded-2xl p-4 bg-[#070811] border border-[var(--border)] flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="text-xs font-bold text-white">No evaluations recorded yet</div>
                  <p className="text-[11px] text-[#8f96b8] mt-0.5">
                    Launch your first validation or pick a reference scenario below.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => navigate("/validate")}
                  className="btn-cobalt-glow h-9 px-4 rounded-full text-xs font-bold cursor-pointer shrink-0"
                >
                  Start First Validation
                </button>
              </div>
              {[
                { title: "Kubernetes NetworkPolicy Debugger", track: "DevOps · 75h", score: "76.4", verdict: "GO" },
                { title: "Offline SQLite Schema Replay Sandbox", track: "Backend · 60h", score: "79.2", verdict: "GO" },
              ].map((sample) => (
                <div
                  key={sample.title}
                  className="p-3.5 rounded-2xl border border-[var(--border)] bg-[#070811] flex items-center justify-between gap-3"
                >
                  <div className="min-w-0">
                    <div className="text-xs font-bold text-white truncate">{sample.title}</div>
                    <div className="text-[11px] text-[#8f96b8] mt-0.5">
                      Benchmark · {sample.track} · {sample.verdict}
                    </div>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <span className="px-2.5 py-1 rounded-lg font-mono text-xs font-extrabold bg-[#14172b] text-[#34d399]">
                      {sample.score}
                    </span>
                    <button
                      type="button"
                      onClick={() => navigate("/validate")}
                      className="btn-glass-pill px-3 py-1.5 rounded-xl text-[11px] font-bold cursor-pointer"
                    >
                      Run
                    </button>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="space-y-2.5">
              {ideasHistory.slice(0, 5).map((idea) => (
                <div
                  key={idea.id}
                  className="p-3.5 rounded-2xl border border-[var(--border)] bg-[#070811] flex items-center justify-between gap-3"
                >
                  <div className="min-w-0">
                    <div className="text-xs font-bold text-white truncate">{idea.title}</div>
                    <div className="text-[11px] text-[#8f96b8] mt-0.5">
                      Version {idea.latest_version} · {idea.verdict ?? "Draft"}
                    </div>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <span className="px-2.5 py-1 rounded-lg font-mono text-xs font-extrabold bg-[#14172b] text-white">
                      {idea.score !== null ? idea.score.toFixed(1) : "--"}
                    </span>
                    <button
                      type="button"
                      onClick={() => navigate("/compare")}
                      className="btn-glass-pill px-3 py-1.5 rounded-xl text-[11px] font-bold cursor-pointer"
                    >
                      Inspect
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="lg:col-span-5 obsidian-card rounded-3xl p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-base font-extrabold text-white inline-flex items-center gap-2">
                <TrendingUp className="w-4 h-4 text-[var(--accent)]" aria-hidden="true" />
                Active Growth Sectors
              </h3>
              <p className="text-xs text-[#8f96b8] mt-0.5">
                Live pain-point velocity across indexed ecosystems.
              </p>
            </div>
            <Link
              to="/discover"
              className="text-xs font-bold text-[var(--accent)] inline-flex items-center gap-1 hover:text-white transition"
            >
              Explore
              <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
            </Link>
          </div>

          <div className="space-y-2.5">
            {displaySectors.map((niche) => (
              <button
                key={niche.slug}
                type="button"
                onClick={() => navigate("/discover")}
                className="w-full p-3.5 rounded-2xl border border-[var(--border)] bg-[#070811] hover:border-[var(--border-strong)] flex items-center justify-between gap-3 text-left transition cursor-pointer"
              >
                <div>
                  <div className="text-xs font-bold text-white">{niche.name}</div>
                  <div className="text-[11px] text-[#8f96b8] capitalize mt-0.5">
                    {niche.lifecycle_stage} · {niche.size} tracked launches
                  </div>
                </div>
                <span className="px-2.5 py-1 rounded-full text-[11px] font-mono font-bold bg-[var(--verdict-go-bg)] text-[var(--verdict-go)]">
                  +{Math.round(niche.trend_slope * 100)}%
                </span>
              </button>
            ))}
          </div>
        </div>
      </section>
    </div>
  );
}
