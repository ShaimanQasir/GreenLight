import { useEffect, useState, type FormEvent } from "react";
import { ArrowRight, Check, Compass, Cpu, Gauge, Loader2, Plus, ShieldCheck, Target, User, Users } from "lucide-react";
import { toast } from "../components/ui/sonner";
import { gatewayApi } from "../api/client";
import {
  GreenlightRadarMultipleChart,
  GreenlightRadialShapeChart,
} from "../components/ui/GreenlightCharts";
import { useAuthStore } from "../store/authStore";
import { useWorkspaceStore } from "../store/workspaceStore";
import type { ComputeTier, GoalType } from "../types/domain";

const GOAL_CONFIG: Record<
  GoalType,
  {
    title: string;
    badge: string;
    summary: string;
    weights: Array<{ label: string; pct: number }>;
  }
> = {
  startup: {
    title: "Venture / SaaS Launch",
    badge: "Growth Focus",
    summary: "Prioritizes urgent customer demand, competitive white space, and revenue defensibility.",
    weights: [
      { label: "Demand", pct: 25 },
      { label: "Competition", pct: 20 },
      { label: "Differentiation", pct: 20 },
      { label: "Feasibility", pct: 15 },
      { label: "Risk", pct: 15 },
      { label: "Upside", pct: 5 },
    ],
  },
  portfolio: {
    title: "Showcase / Indie Build",
    badge: "Balanced Ship",
    summary: "Balances real market usefulness with shippable architecture and technical depth.",
    weights: [
      { label: "Demand", pct: 15 },
      { label: "Competition", pct: 15 },
      { label: "Differentiation", pct: 15 },
      { label: "Feasibility", pct: 25 },
      { label: "Risk", pct: 10 },
      { label: "Upside", pct: 20 },
    ],
  },
  course_project: {
    title: "Fixed-Timeline Sprint",
    badge: "Deadline Guard",
    summary: "Heavily protects schedule feasibility so the milestone ships cleanly before your deadline.",
    weights: [
      { label: "Demand", pct: 10 },
      { label: "Competition", pct: 10 },
      { label: "Differentiation", pct: 15 },
      { label: "Feasibility", pct: 35 },
      { label: "Risk", pct: 10 },
      { label: "Upside", pct: 20 },
    ],
  },
};

const SKILL_SUGGESTIONS = [
  "Python",
  "TypeScript",
  "React",
  "FastAPI",
  "Docker",
  "Kubernetes",
  "PostgreSQL",
  "PyTorch",
  "Go",
  "SQL",
];

const INTEREST_OPTIONS = [
  "devtools",
  "aiops",
  "edtech",
  "fintech",
  "privacy",
  "productivity",
  "healthtech",
  "opensource",
];

const COMPUTE_TIERS: Array<{ id: ComputeTier; label: string; note: string }> = [
  { id: "laptop", label: "Local Machine", note: "CPU / Browser local execution" },
  { id: "free_gpu", label: "Free Cloud GPU", note: "Serverless & free tier GPUs" },
  { id: "paid", label: "Cloud Cluster", note: "Dedicated API & cluster budget" },
];

export function ProfilePage({ onCompleteSetup }: { onCompleteSetup?: () => void } = {}) {
  const user = useAuthStore((s) => s.user);
  const profile = useAuthStore((s) => s.profile);
  const setUserProfile = useAuthStore((s) => s.setUserProfile);
  const setStatusMsg = useWorkspaceStore((s) => s.setStatusMsg);
  const setErrorMsg = useWorkspaceStore((s) => s.setErrorMsg);

  const [displayName, setDisplayName] = useState(user?.display_name ?? "");
  const [skills, setSkills] = useState<string[]>(
    profile?.skills?.length ? profile.skills : ["Python", "React", "Docker"],
  );
  const [customSkill, setCustomSkill] = useState("");
  const [interests, setInterests] = useState<string[]>(
    profile?.interests?.length ? profile.interests : ["devtools"],
  );
  const [customInterest, setCustomInterest] = useState("");
  const [hoursWk, setHoursWk] = useState(profile?.hours_per_week ?? 10);
  const [weeks, setWeeks] = useState(profile?.weeks_available ?? 12);
  const [teamSize, setTeamSize] = useState(profile?.team_size ?? 2);
  const [compute, setCompute] = useState<ComputeTier>(profile?.compute ?? "laptop");
  const [goal, setGoal] = useState<GoalType>(profile?.goal ?? "portfolio");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (user?.display_name) {
      setDisplayName(user.display_name);
    }
  }, [user?.display_name]);

  useEffect(() => {
    if (profile) {
      setSkills(profile.skills.length ? profile.skills : ["Python", "React"]);
      setInterests(profile.interests?.length ? profile.interests : ["devtools"]);
      setHoursWk(profile.hours_per_week);
      setWeeks(profile.weeks_available);
      setTeamSize(profile.team_size);
      setCompute(profile.compute);
      setGoal(profile.goal);
    }
  }, [profile]);

  function toggleTag(list: string[], value: string, setter: (next: string[]) => void) {
    const clean = value.trim();
    if (!clean) return;
    const exists = list.some((item) => item.toLowerCase() === clean.toLowerCase());
    if (exists) {
      if (list.length > 1) {
        setter(list.filter((item) => item.toLowerCase() !== clean.toLowerCase()));
      }
    } else {
      setter([...list, clean]);
    }
  }

  function addCustomSkill() {
    const val = customSkill.trim();
    if (!val) return;
    if (!skills.some((s) => s.toLowerCase() === val.toLowerCase())) {
      setSkills([...skills, val]);
    }
    setCustomSkill("");
  }

  function addCustomInterest() {
    const val = customInterest.trim().toLowerCase();
    if (!val) return;
    if (!interests.some((i) => i.toLowerCase() === val)) {
      setInterests([...interests, val]);
    }
    setCustomInterest("");
  }

  async function handleUpdateProfile(e: FormEvent) {
    e.preventDefault();
    setErrorMsg("", { silent: true });
    setSaving(true);
    const toastId = toast.loading("Saving builder calibration...");
    try {
      const cleanDisplayName = displayName.trim();
      const res = await gatewayApi.updateProfile({
        ...(cleanDisplayName.length >= 2 ? { display_name: cleanDisplayName } : {}),
        skills,
        hours_per_week: hoursWk,
        weeks_available: weeks,
        team_size: teamSize,
        compute,
        goal,
        interests,
      });
      setUserProfile({
        user:
          res.data.user ??
          (user && cleanDisplayName.length >= 2
            ? { ...user, display_name: cleanDisplayName }
            : user),
        profile: res.data.profile,
        profileVersionId: res.data.profile_version_id,
      });
      setStatusMsg(
        `Builder calibration saved (Revision ${res.data.profile.profile_version}).`,
        { toastId },
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Profile update failed", { toastId });
    } finally {
      setSaving(false);
    }
  }

  const totalHours = Math.round(hoursWk * weeks * teamSize);
  const goalMeta = GOAL_CONFIG[goal];
  const inputCls =
    "w-full h-11 px-3.5 rounded-xl border border-[var(--border)] bg-[#06070d] text-xs font-medium text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)]";

  return (
    <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 animate-fade-up">
      {/* Left Identity, Capacity Gauge & Active Track Weight Visualization */}
      <aside className="xl:col-span-4 space-y-5">
        <div className="obsidian-card rounded-3xl p-6 space-y-5">
          <div className="flex items-start justify-between gap-2">
            <div>
              <span className="px-2.5 py-1 rounded-full text-[11px] font-mono font-bold bg-[#161933] border border-[var(--border-strong)] text-[var(--primary-glow)]">
                Revision v{profile?.profile_version ?? 1}
              </span>
              <h2 className="text-xl font-extrabold text-white mt-3">
                {user?.display_name ?? "Workspace"}
              </h2>
              <p className="text-xs text-[#8f96b8] mt-0.5">{user?.email}</p>
            </div>
            <ShieldCheck className="w-5 h-5 text-[var(--verdict-go)] shrink-0" aria-hidden="true" />
          </div>

          <div className="rounded-2xl p-4 bg-[#070811] border border-[var(--border)] space-y-1.5">
            <div className="flex items-center justify-between text-xs">
              <span className="text-[#8f96b8] inline-flex items-center gap-1.5">
                <Gauge className="w-3.5 h-3.5 text-[var(--primary-glow)]" aria-hidden="true" />
                Total Delivery Budget
              </span>
              <span className="font-mono font-extrabold text-base text-white">{totalHours} hrs</span>
            </div>
            <div className="text-[11px] text-[#8f96b8]">
              {hoursWk} hrs/wk × {weeks} wks × {teamSize} {teamSize === 1 ? "builder" : "builders"}
            </div>
          </div>

          {/* Live Track Weight Distribution */}
          <div className="cobalt-spotlight-card rounded-2xl p-4 space-y-3 text-white">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-extrabold inline-flex items-center gap-1.5">
                <Target className="w-3.5 h-3.5" aria-hidden="true" />
                {goalMeta.title}
              </span>
              <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-white/20">
                {goalMeta.badge}
              </span>
            </div>
            <p className="text-[11px] text-white/85 leading-relaxed">{goalMeta.summary}</p>
            <div className="grid grid-cols-2 gap-1.5 pt-1">
              {goalMeta.weights.map((w) => (
                <div
                  key={w.label}
                  className="flex items-center justify-between px-2.5 py-1.5 rounded-xl bg-white/12 border border-white/15 text-[10px] font-mono text-white"
                >
                  <span>{w.label}</span>
                  <span className="font-bold">{w.pct}%</span>
                </div>
              ))}
            </div>
          </div>

          <GreenlightRadialShapeChart
            title="Sprint Capacity Utilization"
            description="Calibrated against 400h launch benchmark"
            value={Math.min(400, totalHours)}
            maxValue={400}
            valueDisplay={`${totalHours}h`}
            unitLabel="Total Budget"
            fillColor="#34d399"
            footerTitle={`${Math.min(100, Math.round((totalHours / 400) * 100))}% sprint envelope`}
            footerSubtitle={`${skills.length} skills · ${interests.length} sectors active`}
            heightClass="h-40"
            className="!p-4 !bg-[#070811]"
          />

          <GreenlightRadarMultipleChart
            title="Track Weight Calibration Radar"
            description="Active track bias vs balanced baseline"
            data={goalMeta.weights.map((w) => ({
              dimension: w.label,
              primary: w.pct,
              secondary: 16.7,
            }))}
            primaryName={goalMeta.badge}
            secondaryName="Balanced"
            primaryColor="#3b82f6"
            secondaryColor="#34d399"
            heightClass="h-44"
            className="!p-4 !bg-[#070811]"
          />
        </div>
      </aside>

      {/* Right Full Precision Calibration Studio */}
      <section className="xl:col-span-8 obsidian-card rounded-3xl p-6 sm:p-7 space-y-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            {profile?.profile_version === 1 && (
              <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[10px] font-mono font-bold uppercase tracking-wider bg-[#2563eb]/20 border border-[#60a5fa]/50 text-[#bfdbfe] shadow-[0_0_12px_-3px_rgba(59,130,246,0.5)] mb-2">
                Initial Profile Setup
              </span>
            )}
            <h3 className="text-lg font-extrabold text-white">Builder Calibration &amp; Accuracy Settings</h3>
            <p className="text-xs text-[#8f96b8] mt-0.5">
              Set your builder identity, stack, market interests, bandwidth, and compute tier to sharpen opportunity matching and feasibility gates.
            </p>
          </div>
          {onCompleteSetup && (
            <button
              type="button"
              onClick={onCompleteSetup}
              className="btn-glass-pill h-9 px-4 rounded-full text-xs font-bold inline-flex items-center gap-1.5 cursor-pointer shrink-0"
            >
              <span>Open Dashboard</span>
              <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
            </button>
          )}
        </div>

        <form onSubmit={handleUpdateProfile} className="space-y-6">
          {/* Builder Name / Workspace Identity */}
          <div className="space-y-2">
            <label
              htmlFor="profile-display-name"
              className="block text-xs font-bold uppercase tracking-wider text-[#969cb8] flex items-center gap-1.5"
            >
              <User className="w-3.5 h-3.5 text-[var(--primary-glow)]" aria-hidden="true" />
              Workspace / Builder Name
            </label>
            <input
              id="profile-display-name"
              placeholder="e.g., Jordan Avery"
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              className={inputCls}
            />
          </div>

          {/* Interactive Target Goal Cards */}
          <div className="space-y-2">
            <label className="block text-xs font-bold uppercase tracking-wider text-[#969cb8]">
              1. Launch Track &amp; Scoring Bias
            </label>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              {(["startup", "portfolio", "course_project"] as GoalType[]).map((g) => {
                const selected = goal === g;
                const meta = GOAL_CONFIG[g];
                return (
                  <button
                    key={g}
                    type="button"
                    onClick={() => setGoal(g)}
                    className="p-4 rounded-2xl border text-left transition cursor-pointer space-y-1"
                    style={{
                      background: selected
                        ? "linear-gradient(145deg, rgba(37,99,235,0.34), rgba(14,16,33,0.96))"
                        : "#070811",
                      borderColor: selected ? "#60a5fa" : "var(--border)",
                      boxShadow: selected ? "0 0 18px -5px rgba(59,130,246,0.5)" : "none",
                    }}
                  >
                    <div className="text-xs font-extrabold text-white">{meta.title}</div>
                    <div className="text-[11px] text-[#8f96b8] line-clamp-2">{meta.summary}</div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Interactive Technical Skills Picker + Custom Input */}
          <div className="space-y-2.5">
            <label className="block text-xs font-bold uppercase tracking-wider text-[#969cb8]">
              2. Active Technical Skills ({skills.length} selected)
            </label>
            <div className="flex flex-wrap gap-2">
              {Array.from(new Set([...SKILL_SUGGESTIONS, ...skills])).map((skill) => {
                const active = skills.some((s) => s.toLowerCase() === skill.toLowerCase());
                return (
                  <button
                    key={skill}
                    type="button"
                    onClick={() => toggleTag(skills, skill, setSkills)}
                    className="px-3 py-1.5 rounded-full text-xs font-bold border transition cursor-pointer"
                    style={{
                      backgroundColor: active ? "#2563eb" : "#070811",
                      borderColor: active ? "#60a5fa" : "var(--border)",
                      color: active ? "#ffffff" : "#969cb8",
                      boxShadow: active ? "0 0 14px -3px rgba(59,130,246,0.62)" : "none",
                    }}
                  >
                    {skill}
                  </button>
                );
              })}
            </div>
            <div className="flex gap-2">
              <input
                placeholder="Add custom skill (e.g., Rust, Next.js, LangGraph)"
                value={customSkill}
                onChange={(e) => setCustomSkill(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    e.preventDefault();
                    addCustomSkill();
                  }
                }}
                className={inputCls}
              />
              <button
                type="button"
                onClick={addCustomSkill}
                className="btn-glass-pill h-11 px-4 rounded-xl text-xs font-bold inline-flex items-center gap-1.5 shrink-0 cursor-pointer"
              >
                <Plus className="w-3.5 h-3.5" aria-hidden="true" />
                Add
              </button>
            </div>
          </div>

          {/* Domain Interests Picker (Persisted in Postgres profile_interests!) */}
          <div className="space-y-2.5">
            <label className="block text-xs font-bold uppercase tracking-wider text-[#969cb8] flex items-center gap-1.5">
              <Compass className="w-3.5 h-3.5 text-[var(--primary-glow)]" aria-hidden="true" />
              3. Market Domains &amp; Opportunity Focus ({interests.length} active)
            </label>
            <div className="flex flex-wrap gap-2">
              {Array.from(new Set([...INTEREST_OPTIONS, ...interests])).map((dom) => {
                const active = interests.some((i) => i.toLowerCase() === dom.toLowerCase());
                return (
                  <button
                    key={dom}
                    type="button"
                    onClick={() => toggleTag(interests, dom, setInterests)}
                    className="px-3 py-1.5 rounded-full text-xs font-bold capitalize border transition cursor-pointer"
                    style={{
                      backgroundColor: active ? "rgba(52, 211, 153, 0.16)" : "#070811",
                      borderColor: active ? "#34d399" : "var(--border)",
                      color: active ? "#34d399" : "#969cb8",
                    }}
                  >
                    {dom}
                  </button>
                );
              })}
            </div>
            <div className="flex gap-2">
              <input
                placeholder="Add target sector (e.g., robotics, legaltech, climate)"
                value={customInterest}
                onChange={(e) => setCustomInterest(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    e.preventDefault();
                    addCustomInterest();
                  }
                }}
                className={inputCls}
              />
              <button
                type="button"
                onClick={addCustomInterest}
                className="btn-glass-pill h-11 px-4 rounded-xl text-xs font-bold inline-flex items-center gap-1.5 shrink-0 cursor-pointer"
              >
                <Plus className="w-3.5 h-3.5" aria-hidden="true" />
                Add
              </button>
            </div>
          </div>

          {/* Time, Horizon & Team Controls */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 pt-2 border-t border-[var(--border)]">
            <div className="space-y-2">
              <div className="flex items-center justify-between text-xs font-semibold text-[#e0e4ff]">
                <label htmlFor="profile-hours">Hours / Week</label>
                <span className="font-mono font-bold text-[var(--primary-glow)]">{hoursWk}h</span>
              </div>
              <input
                id="profile-hours"
                type="range"
                min={2}
                max={60}
                value={hoursWk}
                onChange={(e) => setHoursWk(Number(e.target.value))}
                className="w-full accent-[#2563eb] cursor-pointer"
              />
              <div className="flex justify-between text-[10px] font-mono text-[#6f779c]">
                <span>2h</span>
                <span>30h</span>
                <span>60h</span>
              </div>
            </div>

            <div className="space-y-2">
              <label htmlFor="profile-weeks" className="block text-xs font-semibold text-[#e0e4ff]">
                Horizon (Weeks)
              </label>
              <input
                id="profile-weeks"
                type="number"
                min={1}
                max={104}
                value={weeks}
                onChange={(e) => setWeeks(Number(e.target.value))}
                className={inputCls}
              />
            </div>

            <div className="space-y-2">
              <label htmlFor="profile-team" className="block text-xs font-semibold text-[#e0e4ff] flex items-center gap-1.5">
                <Users className="w-3.5 h-3.5 text-[var(--primary-glow)]" aria-hidden="true" />
                Team Size
              </label>
              <input
                id="profile-team"
                type="number"
                min={1}
                max={20}
                value={teamSize}
                onChange={(e) => setTeamSize(Number(e.target.value))}
                className={inputCls}
              />
            </div>
          </div>

          {/* Infrastructure Compute Selector Cards */}
          <div className="space-y-2">
            <label className="block text-xs font-bold uppercase tracking-wider text-[#969cb8] flex items-center gap-1.5">
              <Cpu className="w-3.5 h-3.5 text-[var(--primary-glow)]" aria-hidden="true" />
              4. Infrastructure &amp; Compute Budget
            </label>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              {COMPUTE_TIERS.map((tier) => {
                const selected = compute === tier.id;
                return (
                  <button
                    key={tier.id}
                    type="button"
                    onClick={() => setCompute(tier.id)}
                    className="p-3.5 rounded-2xl border text-left transition cursor-pointer"
                    style={{
                      background: selected ? "rgba(37,99,235,0.3)" : "#070811",
                      borderColor: selected ? "#60a5fa" : "var(--border)",
                      boxShadow: selected ? "0 0 16px -4px rgba(59,130,246,0.55)" : "none",
                    }}
                  >
                    <div className="text-xs font-extrabold text-white">{tier.label}</div>
                    <div className="text-[11px] text-[#8f96b8] mt-0.5">{tier.note}</div>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="pt-2">
            <button
              type="submit"
              disabled={saving}
              className="btn-cobalt-glow h-11 px-7 rounded-full text-xs font-bold inline-flex items-center gap-2 cursor-pointer disabled:opacity-60"
            >
              {saving ? (
                <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
              ) : (
                <Check className="w-4 h-4" aria-hidden="true" />
              )}
              {saving ? "Saving Calibration..." : "Save Precision Profile"}
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}
