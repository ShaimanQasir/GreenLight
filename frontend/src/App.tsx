import { useEffect, useState, type FormEvent } from "react";
import {
  BrowserRouter,
  Navigate,
  Route,
  Routes,
  useInRouterContext,
  useLocation,
  useNavigate,
} from "react-router-dom";
import {
  ArrowRight,
  CheckCircle2,
  Compass,
  FileText,
  Loader2,
  MessageSquare,
  ShieldCheck,
  Sliders,
  TrendingUp,
} from "lucide-react";
import { gatewayApi, normalizeVersionToVerdict, streamRunEventsWithAuth } from "./api/client";
import { AuthModal } from "./components/auth/AuthModal";
import { EvidencePoolPanel } from "./components/domain/EvidencePoolPanel";
import { LiveAgentDock } from "./components/domain/LiveAgentDock";
import { VerdictBentoCard } from "./components/domain/VerdictBentoCard";
import { DashboardLayout } from "./components/layout/DashboardLayout";
import {
  GreenlightAreaAxesChart,
  GreenlightBarMultipleChart,
  GreenlightCalibrationRadar,
  GreenlightRadarMultipleChart,
} from "./components/ui/GreenlightCharts";
import { ObsidianSelect } from "./components/ui/ObsidianSelect";
import { Toaster, toast } from "./components/ui/sonner";
import { AgentWorkflowCanvas } from "./components/workflow/AgentWorkflowCanvas";
import { ClarificationDialog } from "./components/workflow/ClarificationDialog";
import { RequireAuth, type AuthRedirectState } from "./middleware/AuthGuard";
import { CompareWorkspaceView } from "./pages/CompareWorkspaceView";
import { DashboardOverview } from "./pages/DashboardOverview";
import { InsightsWorkspaceView } from "./pages/InsightsWorkspaceView";
import { LandingBento } from "./pages/LandingBento";
import { ProfilePage } from "./pages/ProfilePage";
import { useAuthStore } from "./store/authStore";
import { useWorkspaceStore } from "./store/workspaceStore";
import type {
  ChallengeOutcome,
  DimensionName,
  GoalType,
  NicheCluster,
  VerdictResult,
} from "./types/domain";

const SECTOR_PRESETS = ["devtools", "aiops", "edtech", "fintech", "privacy", "productivity"];

const GOAL_TRACK_INFO: Record<
  GoalType,
  {
    label: string;
    threshold: number;
    weights: Array<{ key: string; pct: number }>;
  }
> = {
  startup: {
    label: "SaaS Startup Track",
    threshold: 70,
    weights: [
      { key: "Demand Pain", pct: 25 },
      { key: "Competition", pct: 20 },
      { key: "Differentiation", pct: 20 },
      { key: "Feasibility", pct: 15 },
      { key: "Risk Control", pct: 15 },
      { key: "Strategic Upside", pct: 5 },
    ],
  },
  portfolio: {
    label: "Indie Portfolio Track",
    threshold: 70,
    weights: [
      { key: "Demand Pain", pct: 15 },
      { key: "Competition", pct: 15 },
      { key: "Differentiation", pct: 15 },
      { key: "Feasibility", pct: 25 },
      { key: "Risk Control", pct: 10 },
      { key: "Strategic Upside", pct: 20 },
    ],
  },
  course_project: {
    label: "Fixed-Timeline Sprint",
    threshold: 70,
    weights: [
      { key: "Demand Pain", pct: 10 },
      { key: "Competition", pct: 10 },
      { key: "Differentiation", pct: 15 },
      { key: "Feasibility", pct: 35 },
      { key: "Risk Control", pct: 10 },
      { key: "Strategic Upside", pct: 20 },
    ],
  },
};

const QUICK_SAMPLE_PRESETS = [
  {
    label: "K8s NetworkPolicy Debugger",
    title: "Kubernetes NetworkPolicy Debugger",
    target: "DevOps engineers & platform teams",
    hours: "75",
    pitch:
      "CLI and browser visualizer that explains dropped cluster packets in real time across staging namespaces and generates verified network policy fixes.",
  },
  {
    label: "SQLite Staging Time-Travel",
    title: "Offline SQLite Schema Replay Sandbox",
    target: "Backend engineers & indie SaaS teams",
    hours: "60",
    pitch:
      "Lightweight CLI that clones production schema statistics into local ephemeral SQLite forks to stress-test migrations before CI deploy.",
  },
  {
    label: "GDPR Log Redaction Proxy",
    title: "Zero-Egress PII Log Scrubber",
    target: "Compliance engineers at SMB fintechs",
    hours: "90",
    pitch:
      "Streaming reverse proxy that detects and masks customer identifiers from telemetry streams prior to SaaS log ingestion.",
  },
];

function AppShell() {
  const navigate = useNavigate();
  const location = useLocation();

  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  const accessToken = useAuthStore((s) => s.accessToken);
  const setSession = useAuthStore((s) => s.setSession);
  const user = useAuthStore((s) => s.user);
  const profile = useAuthStore((s) => s.profile);
  const setUserProfile = useAuthStore((s) => s.setUserProfile);

  const {
    statusMsg,
    errorMsg,
    activeRunId,
    activeIdeaId,
    activeVerdict,
    validateEvidence,
    scoutEvidence,
    scoutCounts,
    runTrace,
    cacheHit,
    clarifications,
    clarificationRecord,
    approvalPrompt,
    discoverList,
    droppedIdeas,
    debateLog,
    ideasHistory,
    compareA,
    compareB,
    opsSummary,
    sseEvents,
    sseActive,
    setStatusMsg,
    setErrorMsg,
    setRunContext,
    appendSseEvent,
  } = useWorkspaceStore();

  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [authInitialMode, setAuthInitialMode] = useState<"login" | "register">("login");
  const [pendingPath, setPendingPath] = useState<string>("/dashboard");
  const [authNotice, setAuthNotice] = useState<string>("");

  // Local workspace form inputs
  const [ideaTitle, setIdeaTitle] = useState("");
  const [ideaPitch, setIdeaPitch] = useState("");
  const [targetUser, setTargetUser] = useState("");
  const [estHours, setEstHours] = useState<string>("80");
  const [simulateDeepAudit, setSimulateDeepAudit] = useState(false);
  const [clarifyAnswers, setClarifyAnswers] = useState<Record<string, string>>({});
  const [nicheWish, setNicheWish] = useState("devtools");
  const [nicheClusters, setNicheClusters] = useState<NicheCluster[]>([]);
  const [loadingVersionId, setLoadingVersionId] = useState<string | null>(null);
  const [busyValidate, setBusyValidate] = useState(false);
  const [busyClarify, setBusyClarify] = useState(false);
  const [busyBudget, setBusyBudget] = useState(false);
  const [clarifyDialogOpen, setClarifyDialogOpen] = useState(false);
  const [busyDiscover, setBusyDiscover] = useState(false);
  const [busyChallengeDim, setBusyChallengeDim] = useState<DimensionName | null>(null);
  const [busyWhatIf, setBusyWhatIf] = useState(false);
  const [busyDeepScout, setBusyDeepScout] = useState(false);
  const [busyOpsAction, setBusyOpsAction] = useState<string | null>(null);
  const [lastChallenge, setLastChallenge] = useState<ChallengeOutcome | null>(null);

  useEffect(() => {
    document.documentElement.classList.add("dark");
  }, []);

  // Complete Google OAuth redirect callback (#access_token=... or #id_token=...)
  useEffect(() => {
    const hash = window.location.hash;
    if (!hash || (!hash.includes("access_token=") && !hash.includes("id_token="))) {
      return;
    }
    const params = new URLSearchParams(hash.slice(1));
    const idToken = params.get("id_token") ?? undefined;
    const googleAccessToken = params.get("access_token") ?? undefined;
    if (!idToken && !googleAccessToken) return;

    window.history.replaceState(null, "", window.location.pathname + window.location.search);
    void gatewayApi
      .googleLogin({ id_token: idToken, access_token: googleAccessToken })
      .then((res) => {
        setSession(res.data);
        setAuthModalOpen(false);
        setStatusMsg(`Signed in as ${res.data.user.display_name}`);
        navigate("/dashboard", { replace: true });
      })
      .catch((err) => {
        setErrorMsg(err instanceof Error ? err.message : "Google authentication failed");
      });
  }, [navigate, setSession, setStatusMsg, setErrorMsg]);

  // Open auth modal when RequireAuth middleware redirects unauthenticated navigation back to `/`
  useEffect(() => {
    const state = location.state as AuthRedirectState | null;
    if (location.pathname === "/" && state?.authRequired && !isAuthenticated) {
      setPendingPath(state.from && state.from !== "/" ? state.from : "/dashboard");
      setAuthInitialMode("login");
      setAuthNotice("Sign in to open your validation workspace.");
      setAuthModalOpen(true);
    }
  }, [location, isAuthenticated]);

  // Hydrate fresh user/profile on reload if persisted tokens exist
  useEffect(() => {
    if (!isAuthenticated || !accessToken) return;
    let cancelled = false;
    gatewayApi
      .me()
      .then((res) => {
        if (!cancelled) {
          setUserProfile({
            user: res.data.user,
            profile: res.data.profile,
            profileVersionId: res.data.profile_version_id,
          });
        }
      })
      .catch(() => {
        // Refresh / logout handling runs inside gatewayApi interceptor
      });
    return () => {
      cancelled = true;
    };
  }, [isAuthenticated, accessToken, setUserProfile]);

  // Load workspace data when entering Discover, Compare, or Insights routes
  useEffect(() => {
    if (!isAuthenticated) return;
    if (location.pathname === "/discover") {
      gatewayApi
        .listNiches()
        .then((res) => setNicheClusters(res.data))
        .catch(() => undefined);
    } else if (location.pathname === "/compare") {
      gatewayApi
        .listIdeas()
        .then((res) => setRunContext({ ideasHistory: res.data }))
        .catch((err) => setErrorMsg(err instanceof Error ? err.message : "Failed to load concepts"));
    } else if (location.pathname === "/ops") {
      gatewayApi
        .getAgentOps()
        .then((res) => setRunContext({ opsSummary: res.data }))
        .catch((err) => setErrorMsg(err instanceof Error ? err.message : "Failed to load insights"));
    }
  }, [isAuthenticated, location.pathname, setRunContext, setErrorMsg]);

  function handleOpenAuth(mode: "login" | "register" = "login", target = "/dashboard") {
    setAuthInitialMode(mode);
    setPendingPath(target);
    setAuthNotice("");
    setAuthModalOpen(true);
  }

  function handleProtectedNavigation(target: "/dashboard" | "/discover" | "/validate") {
    if (isAuthenticated) {
      navigate(target);
      return;
    }
    setAuthInitialMode("login");
    setPendingPath(target);
    setAuthNotice("Sign in or create a free workspace to continue.");
    setAuthModalOpen(true);
  }

  async function handleLogout() {
    await gatewayApi.logout();
    setAuthModalOpen(false);
    setAuthNotice("");
    navigate("/", { replace: true });
  }

  function appendUniqueSseEvent(line: string) {
    const clean = line.trim();
    if (!clean) return;
    const current = useWorkspaceStore.getState().sseEvents;
    if (current[current.length - 1] === clean) return;
    appendSseEvent(clean);
  }

  function formatSseMessage(raw: string): string {
    try {
      const parsed = JSON.parse(raw) as Record<string, unknown>;
      if (typeof parsed.message === "string" && parsed.message.trim()) {
        return parsed.message.trim();
      }
      const step = String(parsed.step ?? parsed.status ?? "");
      if (step === "evidence_retrieved") {
        return `NODE 04 · Grounded ${String(parsed.count ?? 0)} market excerpts`;
      }
      if (step === "cache_hit") {
        return "NODE 02 · Instant Redis Snapshot match found";
      }
      if (step === "completed") {
        return "NODE 09 · Versioned report saved to PostgreSQL & Redis";
      }
      if (step) {
        return `Agent update: ${step.replace(/_/g, " ")}`;
      }
    } catch {
      // Plain text SSE line
    }
    return raw;
  }

  function startLiveStageFeed(stages: Array<{ delayMs: number; line: string }>) {
    const timers: number[] = [];
    for (const s of stages) {
      if (s.delayMs <= 0) {
        appendUniqueSseEvent(s.line);
      } else {
        const id = window.setTimeout(() => appendUniqueSseEvent(s.line), s.delayMs);
        timers.push(id);
      }
    }
    return () => {
      for (const id of timers) window.clearTimeout(id);
    };
  }

  function hydrateRunTrace(runId: string) {
    void gatewayApi
      .getRunTrace(runId)
      .then((traceRes) => {
        setRunContext({ runTrace: traceRes.data });
        for (const step of traceRes.data.steps ?? []) {
          const tok = (step.tokens_in ?? 0) + (step.tokens_out ?? 0);
          const tokPart = tok > 0 ? ` · ${tok} tok` : "";
          appendUniqueSseEvent(
            `Trace: ${step.agent} (${Math.round(step.latency_ms)}ms${tokPart})`,
          );
        }
      })
      .catch(() => undefined);
  }

  function fillSampleConcept() {
    setIdeaTitle("Kubernetes NetworkPolicy Debugger");
    setTargetUser("DevOps engineers & platform teams");
    setEstHours("75");
    setIdeaPitch(
      "CLI and browser visualizer that explains dropped cluster packets in real time across staging namespaces and generates verified network policy fixes.",
    );
  }

  async function handleValidate(e: FormEvent) {
    e.preventDefault();
    setErrorMsg("", { silent: true });
    setStatusMsg("", { silent: true });
    setLastChallenge(null);
    setClarifyAnswers({});
    setClarifyDialogOpen(false);
    setBusyValidate(true);
    const toastId = toast.loading("Checking brief safety & running validation...");
    setRunContext({
      clarifications: [],
      clarificationRecord: null,
      approvalPrompt: null,
      activeVerdict: null,
      validateEvidence: [],
      scoutEvidence: [],
      scoutCounts: {},
      runTrace: null,
      sseEvents: ["NODE 01 · Brief Safety Check: sanitizing pitch & prompt boundaries..."],
      sseActive: true,
    });
    const stopFeed = startLiveStageFeed([
      { delayMs: 400, line: "NODE 02 · Snapshot Memory: looking up Redis verdict cache..." },
      { delayMs: 1400, line: "NODE 04 · Hybrid RAG: searching pgvector HNSW + GIN RRF index..." },
      { delayMs: 3600, line: "NODE 06 · Opportunity Matrix: calculating complaint density & schedule fit..." },
      { delayMs: 6500, line: "NODE 07 · Multi-Angle Scoring: running 6-factor local GGUF evaluation..." },
      { delayMs: 22000, line: "NODE 07 · Scoring Demand, Competition & Differentiation evidence..." },
      { delayMs: 48000, line: "NODE 07 · Finalizing Feasibility, Risk & Upside calibration..." },
      { delayMs: 75000, line: "NODE 08 · Decision Engine: checking hard gates & sensitivity stability..." },
    ]);
    try {
      const res = await gatewayApi.validate({
        title: ideaTitle,
        pitch_text: ideaPitch,
        target_user: targetUser,
        estimated_hours: estHours ? Number(estHours) : null,
        simulate_expensive_scout: simulateDeepAudit,
      });
      stopFeed();
      const d = res.data;
      const isHit = Boolean(res.cacheHit || d.cache_hit);
      setRunContext({
        activeRunId: d.run_id,
        activeIdeaId: d.idea_id ?? activeIdeaId,
        cacheHit: isHit,
        validateEvidence: d.evidence ?? [],
        scoutEvidence: d.scout_evidence ?? [],
        scoutCounts: d.scout_counts ?? {},
      });

      if (d.status === "awaiting_clarification" && d.clarifications) {
        setRunContext({ clarifications: d.clarifications, sseActive: false });
        appendUniqueSseEvent(
          `NODE 03 · Paused for scope clarification (${d.clarifications.length} missing fields).`,
        );
        setClarifyDialogOpen(true);
        toast.info("Quick scope clarification required — answer the dialog to continue.", {
          id: toastId,
          duration: 5000,
        });
      } else if (d.status === "awaiting_approval" && d.approval) {
        setRunContext({ approvalPrompt: d.approval, sseActive: false });
        appendUniqueSseEvent("NODE 05 · Paused: Live Web Research (+$0.08) approval needed.");
        toast.info("Live Web Research (+$0.08) approval needed to proceed.", {
          id: toastId,
          duration: 5000,
        });
      } else if (d.verdict) {
        setRunContext({ activeVerdict: d.verdict, sseActive: false });
        appendUniqueSseEvent(
          `NODE 09 · ${isHit ? "Instant Snapshot" : "Completed"}: ${d.verdict.verdict} (${d.verdict.score})`,
        );
        hydrateRunTrace(d.run_id);
        setStatusMsg(
          `${isHit ? "Instant Snapshot" : "Validation complete"}: ${d.verdict.verdict} (${d.verdict.score.toFixed(1)})`,
          { toastId },
        );
      } else {
        toast.dismiss(toastId);
        void streamRunEventsWithAuth(
          d.run_id,
          (line) => appendUniqueSseEvent(formatSseMessage(line)),
          () => {
            setRunContext({ sseActive: false });
            hydrateRunTrace(d.run_id);
          },
        );
      }
    } catch (err) {
      setRunContext({ sseActive: false });
      appendUniqueSseEvent(`Error: ${err instanceof Error ? err.message : "Validation run failed"}`);
      setErrorMsg(err instanceof Error ? err.message : "Validation run failed", { toastId });
    } finally {
      stopFeed();
      setBusyValidate(false);
    }
  }

  async function handleDeepScoutFromCard() {
    if (!ideaTitle.trim() && !ideaPitch.trim()) return;
    setErrorMsg("", { silent: true });
    setStatusMsg("", { silent: true });
    setBusyDeepScout(true);
    const toastId = toast.loading("Checking live web research escalation (+$0.08)...");
    setRunContext({
      sseEvents: ["NODE 05 · Initiating deep live market scout escalation (+$0.08 budget check)..."],
      sseActive: true,
    });
    const stopFeed = startLiveStageFeed([
      { delayMs: 1200, line: "NODE 05 · M12 Budget Guard verifying run spend cap..." },
      { delayMs: 3500, line: "NODE 04 · Preparing Hacker News, GitHub & YC live scout connectors..." },
    ]);
    try {
      const res = await gatewayApi.validate({
        title: ideaTitle.trim() || "Market Research Escalation",
        pitch_text: ideaPitch.trim() || "Targeted live web evidence gathering",
        target_user: targetUser,
        estimated_hours: estHours ? Number(estHours) : 80,
        skip_clarification: true,
        simulate_expensive_scout: true,
      });
      stopFeed();
      const d = res.data;
      setRunContext({
        activeRunId: d.run_id,
        activeIdeaId: d.idea_id ?? activeIdeaId,
        validateEvidence: d.evidence ?? validateEvidence,
        scoutEvidence: d.scout_evidence ?? scoutEvidence,
        scoutCounts: d.scout_counts ?? scoutCounts,
        sseActive: false,
      });
      if (d.status === "awaiting_approval" && d.approval) {
        setRunContext({ approvalPrompt: d.approval });
        appendUniqueSseEvent("NODE 05 · Awaiting +$0.08 Live Web Research approval.");
        toast.info("Confirm Deep Web Audit budget (+$0.08) to continue.", { id: toastId, duration: 5000 });
      } else if (d.verdict) {
        setRunContext({ activeVerdict: d.verdict });
        appendUniqueSseEvent(`NODE 09 · Deep research complete: ${d.verdict.verdict} (${d.verdict.score})`);
        hydrateRunTrace(d.run_id);
        setStatusMsg(
          `Deep research complete: ${d.verdict.verdict} (${d.verdict.score.toFixed(1)})`,
          { toastId },
        );
      } else {
        toast.dismiss(toastId);
      }
    } catch (err) {
      setRunContext({ sseActive: false });
      setErrorMsg(err instanceof Error ? err.message : "Deep research escalation failed", { toastId });
    } finally {
      stopFeed();
      setBusyDeepScout(false);
    }
  }

  async function handleAnswerSubmit() {
    if (!activeRunId || busyClarify) return;
    const savedQuestions = [...clarifications];
    const submittedAnswers = { ...clarifyAnswers };
    if (submittedAnswers.target_user?.trim()) {
      setTargetUser(submittedAnswers.target_user.trim());
    }
    if (submittedAnswers.estimated_hours?.trim()) {
      setEstHours(submittedAnswers.estimated_hours.trim());
    }
    setErrorMsg("", { silent: true });
    setBusyClarify(true);
    setClarifyDialogOpen(false);
    const toastId = toast.loading(
      "Clarification saved — running market retrieval & 6-factor scoring...",
    );
    setRunContext({
      clarifications: [],
      clarificationRecord: {
        runId: activeRunId,
        questions: savedQuestions,
        answers: submittedAnswers,
      },
      sseActive: true,
    });
    appendUniqueSseEvent("NODE 03 · Scope Clarifier verified — resuming pipeline...");
    const sseAbort = new AbortController();
    void streamRunEventsWithAuth(
      activeRunId,
      (raw) => appendUniqueSseEvent(formatSseMessage(raw)),
      () => undefined,
      sseAbort.signal,
    );
    const stopFeed = startLiveStageFeed([
      { delayMs: 800, line: "NODE 04 · Hybrid RAG: searching pgvector + GIN market records..." },
      { delayMs: 3200, line: "NODE 06 · Opportunity Matrix: extracting signals & schedule margin..." },
      { delayMs: 6500, line: "NODE 07 · Multi-Angle Scoring: evaluating 6 factors on local GGUF..." },
      { delayMs: 25000, line: "NODE 07 · Cross-checking evidence citations & model confidence..." },
      { delayMs: 55000, line: "NODE 08 · Decision & Stress-Test: validating gates & flips..." },
    ]);
    try {
      const res = await gatewayApi.answerClarification(activeRunId, submittedAnswers);
      stopFeed();
      sseAbort.abort();
      setRunContext({
        validateEvidence: res.data.evidence ?? validateEvidence,
        scoutEvidence: res.data.scout_evidence ?? scoutEvidence,
        scoutCounts: res.data.scout_counts ?? scoutCounts,
        sseActive: false,
      });
      if (res.data.approval) {
        setRunContext({ approvalPrompt: res.data.approval });
        appendUniqueSseEvent("NODE 05 · Paused: Live Web Research (+$0.08) approval needed.");
        toast.info("Live Web Research (+$0.08) approval needed to proceed.", {
          id: toastId,
          duration: 5000,
        });
      } else if (res.data.verdict) {
        setRunContext({ activeVerdict: res.data.verdict, activeIdeaId: res.data.idea_id });
        appendUniqueSseEvent(`NODE 09 · Completed: ${res.data.verdict.verdict} (${res.data.verdict.score})`);
        hydrateRunTrace(activeRunId);
        setStatusMsg(
          `Validation complete: ${res.data.verdict.verdict} (${res.data.verdict.score.toFixed(1)})`,
          { toastId },
        );
      } else {
        setStatusMsg("Scope clarification applied.", { toastId });
      }
    } catch (err) {
      setRunContext({ clarifications: savedQuestions, sseActive: false });
      setClarifyDialogOpen(true);
      appendUniqueSseEvent(
        `Error: ${err instanceof Error ? err.message : "Could not submit clarification answers"}`,
      );
      setErrorMsg(err instanceof Error ? err.message : "Could not submit clarification answers", {
        toastId,
      });
    } finally {
      stopFeed();
      sseAbort.abort();
      setBusyClarify(false);
    }
  }

  async function handleBudgetDecision(approved: boolean) {
    if (!activeRunId || busyBudget) return;
    const savedApproval = approvalPrompt;
    setErrorMsg("", { silent: true });
    setBusyBudget(true);
    const toastId = toast.loading(
      approved
        ? "Running live HN, GitHub & YC scout and scoring 6 factors..."
        : "Canceling deep research escalation...",
    );
    setRunContext({ approvalPrompt: null, sseActive: approved });
    const sseAbort = new AbortController();
    let stopFeed = () => {};
    if (approved) {
      void streamRunEventsWithAuth(
        activeRunId,
        (raw) => appendUniqueSseEvent(formatSseMessage(raw)),
        () => undefined,
        sseAbort.signal,
      );
      stopFeed = startLiveStageFeed([
        { delayMs: 0, line: "NODE 05 · Deep Scout approved — scraping HN, GitHub & YC Directory..." },
        { delayMs: 2500, line: "NODE 04 · Ingesting & re-ranking fresh market excerpts in pgvector..." },
        { delayMs: 5500, line: "NODE 06 · Recomputing competition & demand features..." },
        { delayMs: 9000, line: "NODE 07 · Running 6-factor GGUF model with live scout evidence..." },
        { delayMs: 40000, line: "NODE 08 · Verifying hard gates & 14 weight permutations..." },
      ]);
    }
    try {
      const res = await gatewayApi.approveBudget(activeRunId, approved);
      stopFeed();
      sseAbort.abort();
      setRunContext({
        approvalPrompt: null,
        validateEvidence: res.data.evidence ?? validateEvidence,
        scoutEvidence: res.data.scout_evidence ?? scoutEvidence,
        scoutCounts: res.data.scout_counts ?? scoutCounts,
        sseActive: false,
      });
      if (res.data.verdict) {
        setRunContext({ activeVerdict: res.data.verdict });
        appendUniqueSseEvent(`NODE 09 · Deep validation complete: ${res.data.verdict.verdict} (${res.data.verdict.score})`);
        hydrateRunTrace(activeRunId);
        setStatusMsg(
          `Deep validation complete: ${res.data.verdict.verdict} (${res.data.verdict.score.toFixed(1)})`,
          { toastId },
        );
      } else {
        appendUniqueSseEvent(res.data.reason || "Deep research paused by user");
        setStatusMsg(res.data.reason || "Deep research paused by user", { toastId });
      }
    } catch (err) {
      setRunContext({ approvalPrompt: savedApproval, sseActive: false });
      appendUniqueSseEvent(`Error: ${err instanceof Error ? err.message : "Approval failed"}`);
      setErrorMsg(err instanceof Error ? err.message : "Approval failed", { toastId });
    } finally {
      stopFeed();
      sseAbort.abort();
      setBusyBudget(false);
    }
  }

  async function handleChallenge(dimension: DimensionName, claimText: string, counterHint?: string) {
    if (!activeIdeaId) return;
    setErrorMsg("", { silent: true });
    setBusyChallengeDim(dimension);
    const dimLabel = dimension.replace("_", " ");
    setRunContext({ sseActive: true });
    const stopFeed = startLiveStageFeed([
      { delayMs: 0, line: `Challenge (${dimLabel}) · Retrieving counter-evidence in pgvector KB...` },
      { delayMs: 1500, line: `M8 Skeptic · Formulating objection against ${dimLabel} claim...` },
      { delayMs: 3200, line: `M8 Critic · Auditing grounding & recalculating M11 verdict...` },
    ]);
    try {
      const res = await gatewayApi.challengeClaim(
        activeIdeaId,
        dimension,
        claimText,
        counterHint ?? claimText,
      );
      stopFeed();
      setLastChallenge({ ...res.data, dimension });
      if (res.data.verdict) {
        setRunContext({ activeVerdict: res.data.verdict, sseActive: false });
      } else {
        setRunContext({ sseActive: false });
      }
      appendUniqueSseEvent(
        `Critic Ruling (${dimLabel}): ${res.data.critic_decision.toUpperCase()} (${res.data.score_delta >= 0 ? `+${res.data.score_delta}` : res.data.score_delta})`,
      );
      setStatusMsg(
        `Challenge (${dimLabel}): ${res.data.critic_decision.toUpperCase()} — ${res.data.critic_rationale}`,
      );
    } catch (err) {
      setRunContext({ sseActive: false });
      appendUniqueSseEvent(`Challenge failed: ${err instanceof Error ? err.message : "error"}`);
      setErrorMsg(err instanceof Error ? err.message : "Challenge request failed");
    } finally {
      stopFeed();
      setBusyChallengeDim(null);
    }
  }

  async function handleWhatIf(targetDimension: DimensionName, change: string) {
    if (!activeIdeaId) return;
    setErrorMsg("", { silent: true });
    setBusyWhatIf(true);
    setLastChallenge(null);
    const toastId = toast.loading("Computing What-If revision across 6 dimensions...");
    setRunContext({ sseActive: true });
    const stopFeed = startLiveStageFeed([
      { delayMs: 0, line: `What-If (${targetDimension.replace("_", " ")}) · Creating revised version...` },
      { delayMs: 1200, line: "NODE 04 · Searching KB with refined scope assumptions..." },
      { delayMs: 3200, line: "NODE 06 · Re-extracting build hours & schedule fit..." },
      { delayMs: 6000, line: "NODE 07 · Re-scoring all 6 factors on updated revision..." },
      { delayMs: 45000, line: "NODE 08 · Recomputing sensitivity stability for new version..." },
    ]);
    try {
      if (activeVerdict) setRunContext({ compareA: activeVerdict });
      const res = await gatewayApi.applyWhatIf(activeIdeaId, targetDimension, change);
      stopFeed();
      setRunContext({ activeVerdict: res.data.verdict, compareB: res.data.verdict, sseActive: false });
      appendUniqueSseEvent(
        `What-If v${res.data.version} complete: ${res.data.verdict.verdict} (${res.data.verdict.score})`,
      );
      setStatusMsg(
        `Simulated v${res.data.version}: ${res.data.verdict.verdict} (${res.data.verdict.score})`,
        { toastId },
      );
    } catch (err) {
      setRunContext({ sseActive: false });
      appendUniqueSseEvent(`What-If failed: ${err instanceof Error ? err.message : "error"}`);
      setErrorMsg(err instanceof Error ? err.message : "Simulation failed", { toastId });
    } finally {
      stopFeed();
      setBusyWhatIf(false);
    }
  }

  async function handleDiscover(e: FormEvent) {
    e.preventDefault();
    setErrorMsg("", { silent: true });
    setStatusMsg("", { silent: true });
    setBusyDiscover(true);
    const sectorLabel = nicheWish || "all sectors";
    const toastId = toast.loading(
      `Scanning "${sectorLabel}" and stress-testing top candidates...`,
    );
    setRunContext({
      sseEvents: [`NODE 01 · Profile: loading delivery bandwidth & "${sectorLabel}" preferences...`],
      sseActive: true,
    });
    const stopFeed = startLiveStageFeed([
      { delayMs: 1200, line: `NODE 02 · Growth Sector Scan: ranking complaint slope in "${sectorLabel}"...` },
      { delayMs: 3000, line: "NODE 03 · Hybrid RAG: synthesizing cross-source pain point pool..." },
      { delayMs: 6000, line: "NODE 04 · Bull vs. Bear Debate: executing 3-round Skeptic filtering..." },
      { delayMs: 25000, line: "NODE 05 · Scoring surviving opportunity candidate #1 of 3..." },
      { delayMs: 85000, line: "NODE 05 · Scoring surviving opportunity candidate #2 of 3..." },
      { delayMs: 145000, line: "NODE 05 · Scoring final shortlist candidate & ranking verdicts..." },
    ]);
    try {
      const res = await gatewayApi.discover(nicheWish, 3);
      stopFeed();
      setRunContext({
        activeRunId: res.data.run_id,
        discoverList: res.data.ranked_ideas,
        droppedIdeas: res.data.dropped_by_skeptic,
        debateLog: res.data.debate_log ?? [],
        sseActive: false,
      });
      appendUniqueSseEvent(
        `Discovery complete: ${res.data.ranked_ideas.length} shortlisted, ${res.data.dropped_by_skeptic.length} filtered out.`,
      );
      hydrateRunTrace(res.data.run_id);
      setStatusMsg(
        `Ranked ${res.data.ranked_ideas.length} opportunities in "${sectorLabel}".`,
        { toastId },
      );
    } catch (err) {
      setRunContext({ sseActive: false });
      appendUniqueSseEvent(`Discovery error: ${err instanceof Error ? err.message : "failed"}`);
      setErrorMsg(err instanceof Error ? err.message : "Opportunity discovery failed", { toastId });
    } finally {
      stopFeed();
      setBusyDiscover(false);
    }
  }

  async function handleRunAgentOpsEval() {
    setBusyOpsAction("eval");
    setErrorMsg("");
    try {
      const evalRes = await gatewayApi.runAgentOpsEval();
      const summaryRes = await gatewayApi.getAgentOps();
      setRunContext({ opsSummary: summaryRes.data });
      setStatusMsg(
        `Benchmark eval complete: ${(evalRes.data.accuracy * 100).toFixed(1)}% accuracy, ${evalRes.data.false_go_on_nogo} False-GO.`,
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Evaluation harness failed");
    } finally {
      setBusyOpsAction(null);
    }
  }

  async function handleRunRagOpsEval() {
    setBusyOpsAction("ragops");
    setErrorMsg("");
    try {
      const rEval = await gatewayApi.runRagOpsEval();
      const summaryRes = await gatewayApi.getAgentOps();
      setRunContext({ opsSummary: summaryRes.data });
      setStatusMsg(
        `RAGOps Recall@5 gate: ${(rEval.data.recall_at_5 * 100).toFixed(1)}% (MRR@5 ${rEval.data.mrr_at_5.toFixed(2)}).`,
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "RAGOps evaluation failed");
    } finally {
      setBusyOpsAction(null);
    }
  }

  async function handleComputeDrift() {
    setBusyOpsAction("drift");
    setErrorMsg("");
    try {
      const dRes = await gatewayApi.computeDrift();
      const summaryRes = await gatewayApi.getAgentOps();
      setRunContext({ opsSummary: summaryRes.data });
      setStatusMsg(
        `Drift computed: ${dRes.data.median_freshness_days}d median freshness, ${dRes.data.niche_coverage_pct}% coverage, KL=${dRes.data.kl_divergence.toFixed(3)}.`,
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Drift computation failed");
    } finally {
      setBusyOpsAction(null);
    }
  }

  async function handleRefreshLiveScouts() {
    setBusyOpsAction("scouts");
    setErrorMsg("");
    try {
      const sRes = await gatewayApi.refreshLiveScouts();
      const [summaryRes, nichesRes] = await Promise.all([
        gatewayApi.getAgentOps(),
        gatewayApi.listNiches(),
      ]);
      setRunContext({ opsSummary: summaryRes.data });
      setNicheClusters(nichesRes.data);
      setStatusMsg(
        `Live scouts synced ${sRes.data.scout.total_fetched} items (${Object.entries(sRes.data.scout.counts).map(([k, v]) => `${k}:${v}`).join(", ")}).`,
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Live scout sync failed");
    } finally {
      setBusyOpsAction(null);
    }
  }

  async function handleInspectIdeaVersions(ideaId: string, ideaTitleText: string) {
    setLoadingVersionId(ideaId);
    setErrorMsg("");
    try {
      const res = await gatewayApi.getVersions(ideaId);
      const versionsWithVerdict = res.data
        .map((row) => normalizeVersionToVerdict(ideaId, row))
        .filter((v): v is VerdictResult => v !== null);
      if (versionsWithVerdict.length === 0) {
        setStatusMsg(`"${ideaTitleText}" has no completed scored versions yet.`);
        return;
      }
      const first = versionsWithVerdict[0];
      const latest =
        versionsWithVerdict.length > 1
          ? versionsWithVerdict[versionsWithVerdict.length - 1]
          : null;
      setRunContext({ compareA: first, compareB: latest });
      setStatusMsg(
        latest
          ? `Comparing v${first.version} and v${latest.version} for "${ideaTitleText}".`
          : `Loaded v${first.version} for "${ideaTitleText}".`,
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not load idea versions");
    } finally {
      setLoadingVersionId(null);
    }
  }

  async function handleCompareTwoIdeas(ideaAId: string, ideaBId: string) {
    setErrorMsg("");
    try {
      const res = await gatewayApi.compareIdeas(ideaAId, ideaBId);
      const va = normalizeVersionToVerdict(ideaAId, res.data.idea_a.latest);
      const vb = normalizeVersionToVerdict(ideaBId, res.data.idea_b.latest);
      if (!va || !vb) {
        setStatusMsg("Both selected concepts must have a completed verdict to compare.");
        return;
      }
      setRunContext({ compareA: va, compareB: vb });
      setStatusMsg(
        `Comparing "${ideasHistory.find((i) => i.id === ideaAId)?.title ?? ideaAId}" (${va.score.toFixed(1)}) vs "${ideasHistory.find((i) => i.id === ideaBId)?.title ?? ideaBId}" (${vb.score.toFixed(1)}).`,
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not compare selected ideas");
    }
  }

  function renderPipelineTheater(mode: "validate" | "discover") {
    return (
      <AgentWorkflowCanvas
        mode={mode}
        profile={profile}
        ideaTitle={ideaTitle}
        ideaPitch={ideaPitch}
        targetUser={targetUser}
        estHours={estHours}
        nicheWish={nicheWish}
        activeRunId={activeRunId}
        activeVerdict={activeVerdict}
        validateEvidence={validateEvidence}
        scoutEvidence={scoutEvidence}
        scoutCounts={scoutCounts}
        clarifications={clarifications}
        clarificationRecord={clarificationRecord}
        clarifyAnswers={clarifyAnswers}
        approvalPrompt={approvalPrompt}
        cacheHit={cacheHit}
        sseActive={sseActive}
        sseEvents={sseEvents}
        discoverList={discoverList}
        droppedIdeas={droppedIdeas}
        debateLog={debateLog}
        runTrace={runTrace}
        opsSummary={opsSummary}
        errorMsg={errorMsg}
        onModeSwitch={(nextMode) => navigate(nextMode === "discover" ? "/discover" : "/validate")}
        onOpenClarification={() => setClarifyDialogOpen(true)}
      />
    );
  }

  const inputCls =
    "w-full h-11 px-3.5 rounded-xl border border-[var(--border)] bg-[#06070d] text-xs font-medium text-white placeholder:text-[#6f779c] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)]";

  const activeGoalKey: GoalType = profile?.goal ?? "startup";
  const activeTrackMeta = GOAL_TRACK_INFO[activeGoalKey];
  const capacityHours = Math.max(
    1,
    (profile?.hours_per_week ?? 12) * (profile?.weeks_available ?? 8) * (profile?.team_size ?? 1),
  );
  const requestedHours = Math.max(0, Number(estHours) || 0);
  const bandwidthPct = Math.min(100, Math.round((requestedHours / capacityHours) * 100));

  function wrapDashboard(element: React.ReactNode) {
    return (
      <DashboardLayout
        user={user}
        profile={profile}
        statusMsg={statusMsg}
        errorMsg={errorMsg}
        onLogout={handleLogout}
      >
        {element}
      </DashboardLayout>
    );
  }

  return (
    <>
      <Routes>
        {/* Public Route: Cosmic Obsidian Product Landing Page Only */}
        <Route
          path="/"
          element={
            <LandingBento
              isAuthenticated={isAuthenticated}
              onOpenAuth={(m) => handleOpenAuth(m ?? "login", "/dashboard")}
              onProtectedAction={handleProtectedNavigation}
            />
          }
        />

        {/* Protected SaaS Dashboard Routes guarded by AuthGuard middleware */}
        <Route element={<RequireAuth />}>
          <Route path="/dashboard" element={wrapDashboard(<DashboardOverview />)} />
          <Route
            path="/profile"
            element={wrapDashboard(<ProfilePage onCompleteSetup={() => navigate("/dashboard")} />)}
          />

          <Route
            path="/validate"
            element={wrapDashboard(
              <section className="space-y-6">
                {/* 12-Col Executive Brief Composer + Calibration Panel */}
                <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
                  <form
                    onSubmit={handleValidate}
                    className="xl:col-span-8 obsidian-card rounded-3xl p-6 sm:p-7 space-y-5"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <h2 className="text-lg font-extrabold text-white flex items-center gap-2">
                          <FileText className="w-4 h-4 text-[var(--primary-glow)]" aria-hidden="true" />
                          Product Concept Brief
                        </h2>
                        <p className="text-xs text-[#8f96b8] mt-0.5">
                          Describe your concept and let our engine evaluate market demand, competition, and schedule fit.
                        </p>
                      </div>
                      <div className="flex flex-wrap items-center gap-2">
                        <ObsidianSelect
                          ariaLabel="Choose concept preset"
                          value={QUICK_SAMPLE_PRESETS.find((p) => p.title === ideaTitle)?.label ?? ""}
                          onChange={(label) => {
                            const match = QUICK_SAMPLE_PRESETS.find((p) => p.label === label);
                            if (match) {
                              setIdeaTitle(match.title);
                              setTargetUser(match.target);
                              setEstHours(match.hours);
                              setIdeaPitch(match.pitch);
                            }
                          }}
                          placeholder="Pick Concept Template..."
                          options={QUICK_SAMPLE_PRESETS.map((p) => ({
                            value: p.label,
                            label: p.label,
                            dotColor: "#3b82f6",
                          }))}
                          size="sm"
                          className="w-52"
                        />
                        <button
                          type="button"
                          onClick={fillSampleConcept}
                          className="btn-glass-pill px-4 py-2 rounded-full text-xs font-bold cursor-pointer"
                        >
                          Load Sample Concept
                        </button>
                      </div>
                    </div>

                    {/* Quick Scenario Switcher */}
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-[11px] font-semibold text-[#8f96b8] mr-1">
                        Quick templates:
                      </span>
                      {QUICK_SAMPLE_PRESETS.map((preset) => (
                        <button
                          key={preset.label}
                          type="button"
                          onClick={() => {
                            setIdeaTitle(preset.title);
                            setTargetUser(preset.target);
                            setEstHours(preset.hours);
                            setIdeaPitch(preset.pitch);
                          }}
                          className="px-3 py-1 rounded-full text-[11px] font-semibold border border-[var(--border)] bg-[#070811] text-[#cbd0ee] hover:border-[var(--border-strong)] hover:text-white transition cursor-pointer"
                        >
                          {preset.label}
                        </button>
                      ))}
                    </div>

                    <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                      <div className="space-y-1.5">
                        <label htmlFor="idea-title" className="block text-xs font-semibold text-[#e0e4ff]">
                          Product Name or Working Title
                        </label>
                        <input
                          id="idea-title"
                          required
                          placeholder="e.g., Kubernetes Policy Debugger"
                          value={ideaTitle}
                          onChange={(e) => setIdeaTitle(e.target.value)}
                          className={inputCls}
                        />
                      </div>
                      <div className="space-y-1.5">
                        <label htmlFor="idea-target-user" className="block text-xs font-semibold text-[#e0e4ff]">
                          Target Customer
                        </label>
                        <input
                          id="idea-target-user"
                          placeholder="e.g., DevOps teams (blank triggers prompt)"
                          value={targetUser}
                          onChange={(e) => setTargetUser(e.target.value)}
                          className={inputCls}
                        />
                      </div>
                      <div className="space-y-1.5">
                        <label htmlFor="idea-hours" className="block text-xs font-semibold text-[#e0e4ff]">
                          Estimated MVP Build Hours
                        </label>
                        <input
                          id="idea-hours"
                          placeholder="e.g., 80"
                          value={estHours}
                          onChange={(e) => setEstHours(e.target.value)}
                          className={inputCls}
                        />
                      </div>
                    </div>

                    <div className="space-y-1.5">
                      <label htmlFor="idea-pitch" className="block text-xs font-semibold text-[#e0e4ff]">
                        Problem, Workflow &amp; Differentiation
                      </label>
                      <textarea
                        id="idea-pitch"
                        required
                        rows={3}
                        placeholder="Explain who struggles with this problem today, what your solution automates, and why existing alternatives fall short..."
                        value={ideaPitch}
                        onChange={(e) => setIdeaPitch(e.target.value)}
                        className="w-full p-3.5 rounded-xl border border-[var(--border)] bg-[#06070d] text-xs font-medium text-white placeholder:text-[#6f779c] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)]"
                      />
                    </div>

                    {/* Live Bandwidth Fit Bar */}
                    <div className="rounded-2xl p-3.5 bg-[#070811] border border-[var(--border)] space-y-2">
                      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                        <span className="font-semibold text-[#cbd0ee]">
                          Schedule Margin ({requestedHours}h estimate vs {capacityHours}h capacity)
                        </span>
                        <span
                          className="font-mono font-bold"
                          style={{
                            color:
                              requestedHours > capacityHours
                                ? "var(--verdict-nogo)"
                                : "var(--verdict-go)",
                          }}
                        >
                          {requestedHours > capacityHours
                            ? "Exceeds sprint window"
                            : `${Math.max(0, capacityHours - requestedHours)}h buffer available`}
                        </span>
                      </div>
                      <div className="h-2 rounded-full bg-[#15182e] overflow-hidden">
                        <div
                          className="h-full rounded-full transition-all duration-300"
                          style={{
                            width: `${bandwidthPct}%`,
                            background:
                              requestedHours > capacityHours
                                ? "linear-gradient(90deg, #f43f5e, #fb7185)"
                                : "linear-gradient(90deg, #2563eb, #34d399)",
                          }}
                        />
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div className="flex flex-wrap items-center gap-3">
                        <button
                          type="submit"
                          disabled={busyValidate || busyClarify || busyBudget}
                          className="btn-cobalt-glow h-11 px-6 rounded-full text-xs font-bold inline-flex items-center gap-2 cursor-pointer disabled:opacity-55"
                        >
                          {busyValidate || busyClarify ? (
                            <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
                          ) : (
                            <ShieldCheck className="w-4 h-4" aria-hidden="true" />
                          )}
                          {busyClarify
                            ? "Resuming Validation..."
                            : busyValidate
                              ? "Running Validation..."
                              : "Run Market Validation"}
                        </button>
                        <label className="inline-flex items-center gap-2 text-[11px] text-[#cbd0ee] cursor-pointer select-none">
                          <input
                            type="checkbox"
                            checked={simulateDeepAudit}
                            onChange={(e) => setSimulateDeepAudit(e.target.checked)}
                            className="rounded border-[var(--border)] bg-[#06070d] accent-[#2563eb]"
                          />
                          Deep Web Audit (+$0.08 budget approval)
                        </label>
                      </div>
                      <span className="text-[11px] font-mono text-[#8f96b8]">
                        Go threshold: {activeTrackMeta.threshold}.0+
                      </span>
                    </div>
                  </form>

                  {/* Right 4-Col Calibration & Viability Gates Panel */}
                  <aside className="xl:col-span-4 obsidian-card rounded-3xl p-6 space-y-4">
                    <div className="flex items-center justify-between gap-2">
                      <div className="text-xs font-extrabold text-white flex items-center gap-2">
                        <Sliders className="w-4 h-4 text-[var(--primary-glow)]" aria-hidden="true" />
                        Active Score Calibration
                      </div>
                      <button
                        type="button"
                        onClick={() => navigate("/profile")}
                        className="text-[11px] font-semibold text-[#60a5fa] hover:underline cursor-pointer"
                      >
                        Tune Profile
                      </button>
                    </div>

                    <div className="rounded-2xl p-3.5 bg-[#070811] border border-[var(--border)] flex items-center justify-between text-xs">
                      <span className="font-bold text-white">{activeTrackMeta.label}</span>
                      <span className="font-mono text-[11px] px-2.5 py-0.5 rounded-full bg-[#15182e] text-[#cbd0ee] uppercase">
                        {profile?.compute ?? "laptop"}
                      </span>
                    </div>

                    <GreenlightCalibrationRadar
                      heightClass="h-44"
                      data={activeTrackMeta.weights.map((w) => ({
                        dimension: w.key.split(" ")[0],
                        pct: w.pct,
                      }))}
                    />

                    <div className="grid grid-cols-2 gap-1.5">
                      {activeTrackMeta.weights.map((w) => (
                        <div
                          key={w.key}
                          className="flex items-center justify-between px-2.5 py-1.5 rounded-xl bg-[#070811] border border-[var(--border)] text-[10px]"
                        >
                          <span className="text-[#cbd0ee] truncate">{w.key}</span>
                          <span className="font-mono font-bold text-[#93c5fd] shrink-0">{w.pct}%</span>
                        </div>
                      ))}
                    </div>

                    <div className="pt-2 border-t border-[var(--border)] space-y-2 text-[11px]">
                      <div className="font-bold text-[#8f96b8] uppercase tracking-wider text-[10px]">
                        Enforced Viability Gates
                      </div>
                      {["Multi-source Demand Proof", "Builder Schedule Fit", "Regulatory & Risk Guard", "Differentiation Check"].map(
                        (gate) => (
                          <div key={gate} className="flex items-center gap-2 text-[#cbd0ee]">
                            <CheckCircle2 className="w-3.5 h-3.5 text-[var(--verdict-go)] shrink-0" aria-hidden="true" />
                            <span>{gate}</span>
                          </div>
                        ),
                      )}
                    </div>
                  </aside>
                </div>

                {(busyValidate || busyClarify || busyBudget) && (
                  <div className="obsidian-card rounded-3xl p-4 border border-[#60a5fa]/45 flex items-center justify-between gap-3 text-xs animate-fade-up">
                    <div className="flex items-center gap-3">
                      <Loader2 className="w-4 h-4 text-[#60a5fa] animate-spin shrink-0" aria-hidden="true" />
                      <div>
                        <div className="font-bold text-white">
                          {busyClarify
                            ? "Scope Clarification Applied — Resuming Pipeline"
                            : busyBudget
                              ? "Executing Deep Web Research & Rescoring"
                              : "Validation Pipeline Running"}
                        </div>
                        <div className="text-[#8f96b8] mt-0.5">
                          Querying Hybrid RAG &amp; scoring 6 dimensions via local M10t model (~90s on CPU)...
                        </div>
                      </div>
                    </div>
                    <span className="px-2.5 py-1 rounded-full text-[10px] font-mono font-bold bg-[#141936] text-[#93c5fd] shrink-0">
                      LIVE
                    </span>
                  </div>
                )}

                {clarifications.length > 0 && !clarifyDialogOpen && !busyClarify && (
                  <div className="obsidian-card rounded-3xl p-5 border-2 border-[#6366f1] flex flex-wrap items-center justify-between gap-3 text-xs animate-scale-in">
                    <div>
                      <h3 className="font-extrabold text-sm text-white">
                        Scope Clarification Needed (Node 03)
                      </h3>
                      <p className="text-[#8f96b8] mt-0.5">
                        Click Node 03 (Scope Clarifier) in the node graph below or reopen the clarification dialog to finish this run.
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => setClarifyDialogOpen(true)}
                      className="btn-cobalt-glow h-10 px-5 rounded-full font-bold cursor-pointer"
                    >
                      Open Clarification Questions
                    </button>
                  </div>
                )}

                {approvalPrompt && (
                  <div className="obsidian-card rounded-3xl p-6 border-2 border-[var(--verdict-pivot)] space-y-3 text-xs animate-scale-in">
                    <h3 className="font-extrabold text-sm text-white">Confirm Live Web Research Budget</h3>
                    <p className="text-[#969cb8]">{approvalPrompt.message}</p>
                    <div className="flex flex-wrap gap-2.5">
                      <button
                        type="button"
                        disabled={busyBudget}
                        onClick={() => handleBudgetDecision(true)}
                        className="btn-cobalt-glow h-10 px-5 rounded-full font-bold inline-flex items-center gap-2 cursor-pointer disabled:opacity-60"
                      >
                        {busyBudget && <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />}
                        {busyBudget
                          ? "Running Deep Research..."
                          : `Run Deep Research (+$${approvalPrompt.estimated_cost_usd.toFixed(2)})`}
                      </button>
                      <button
                        type="button"
                        disabled={busyBudget}
                        onClick={() => handleBudgetDecision(false)}
                        className="btn-glass-pill h-10 px-5 rounded-full font-bold cursor-pointer disabled:opacity-50"
                      >
                        Cancel
                      </button>
                    </div>
                  </div>
                )}

                {activeVerdict ? (
                  <>
                    <VerdictBentoCard
                      verdict={activeVerdict}
                      cacheHit={cacheHit}
                      evidence={validateEvidence}
                      lastChallenge={lastChallenge}
                      challengeBusyDim={busyChallengeDim}
                      whatifBusy={busyWhatIf}
                      deepScoutBusy={busyDeepScout}
                      onChallenge={handleChallenge}
                      onApplyWhatIf={handleWhatIf}
                      onDeepScout={() => void handleDeepScoutFromCard()}
                    />
                    <EvidencePoolPanel
                      indexedEvidence={validateEvidence}
                      scoutEvidence={scoutEvidence}
                      scoutCounts={scoutCounts}
                    />
                  </>
                ) : (
                  <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
                    <GreenlightRadarMultipleChart
                      title="Pre-Flight Track Bias vs GO Floor"
                      description="Calibrated weight footprint before evidence scoring runs"
                      data={activeTrackMeta.weights.map((w) => ({
                        dimension: w.key.split(" ")[0],
                        primary: w.pct,
                        secondary: 20,
                      }))}
                      primaryName={activeTrackMeta.label.split(" ")[0]}
                      secondaryName="Balanced 20%"
                      primaryColor="#3b82f6"
                      secondaryColor="#34d399"
                      footerTitle={`Target threshold: ${activeTrackMeta.threshold}.0+ composite`}
                      footerSubtitle="All 4 hard gates enforced prior to verdict emission"
                      heightClass="h-52"
                      className="lg:col-span-5"
                    />
                    <GreenlightBarMultipleChart
                      title="Benchmark Evidence Density & Expected Confidence"
                      description="Typical citation coverage across grounded GO launches"
                      data={[
                        { name: "Demand", primary: 88, secondary: 82 },
                        { name: "Comp.", primary: 79, secondary: 85 },
                        { name: "Diff.", primary: 84, secondary: 80 },
                        { name: "Feasib.", primary: 92, secondary: 90 },
                        { name: "Risk", primary: 87, secondary: 89 },
                        { name: "Upside", primary: 83, secondary: 78 },
                      ]}
                      primaryLabel="GO Benchmark %"
                      secondaryLabel="Citation Conf %"
                      primaryColor="#2563eb"
                      secondaryColor="#34d399"
                      footerTitle="Click Run Market Validation above to populate live verdict scores"
                      footerSubtitle="Multi-platform retrieval across HN, GitHub, and YC Catalog"
                      heightClass="h-52"
                      className="lg:col-span-7"
                    />
                  </div>
                )}

                {renderPipelineTheater("validate")}
              </section>,
            )}
          />

          <Route
            path="/discover"
            element={wrapDashboard(
              <section className="space-y-6">
                {/* Adversarial Discovery Architecture Banner */}
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  {[
                    {
                      step: "01 · CLUSTER SCAN",
                      title: "Growth-Slope Indexing",
                      desc: "Ranks active demand pockets across HackerNews, GitHub issues, and Product Hunt launches.",
                    },
                    {
                      step: "02 · ADVERSARIAL FILTER",
                      title: "Bull vs. Bear Challenge",
                      desc: "Skeptic agents reject clones, thin wrappers, and oversized scopes before you invest build weeks.",
                    },
                    {
                      step: "03 · FIT MATCHING",
                      title: "Profile-Calibrated Rank",
                      desc: "Scores surviving gaps against your stack skills, hours/week bandwidth, and target launch track.",
                    },
                  ].map((b) => (
                    <div
                      key={b.step}
                      className="obsidian-card rounded-3xl p-5 space-y-1.5 hover:border-[var(--border-strong)] transition"
                    >
                      <div className="text-[10px] font-mono font-extrabold tracking-wider text-[#60a5fa]">
                        {b.step}
                      </div>
                      <div className="text-sm font-extrabold text-white">{b.title}</div>
                      <p className="text-xs text-[#8f96b8] leading-relaxed">{b.desc}</p>
                    </div>
                  ))}
                </div>

                <form
                  onSubmit={handleDiscover}
                  className="obsidian-card rounded-3xl p-6 sm:p-7 space-y-5"
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <h2 className="text-lg font-extrabold text-white flex items-center gap-2">
                        <Compass className="w-4 h-4 text-[var(--primary-glow)]" aria-hidden="true" />
                        Opportunity Finder
                      </h2>
                      <p className="text-xs text-[#8f96b8] mt-0.5">
                        Target an industry sector and watch opposing analysts surface grounded, feasible launch candidates.
                      </p>
                    </div>
                    <span className="px-3 py-1 rounded-full text-[11px] font-mono font-semibold bg-[#13162a] border border-[var(--border)] text-[#cbd0ee] inline-flex items-center gap-1.5">
                      <TrendingUp className="w-3.5 h-3.5 text-[var(--verdict-go)]" aria-hidden="true" />
                      {nicheClusters.length > 0 ? `${nicheClusters.length} live sectors indexed` : "6 core sectors ready"}
                    </span>
                  </div>

                  <div className="flex flex-wrap gap-2">
                    {SECTOR_PRESETS.map((sector) => (
                      <button
                        key={sector}
                        type="button"
                        onClick={() => setNicheWish(sector)}
                        className="px-3.5 py-1.5 rounded-full text-xs font-bold capitalize border transition cursor-pointer"
                        style={{
                          backgroundColor: nicheWish === sector ? "#2563eb" : "#070811",
                          borderColor: nicheWish === sector ? "#60a5fa" : "var(--border)",
                          color: nicheWish === sector ? "#ffffff" : "#969cb8",
                          boxShadow:
                            nicheWish === sector ? "0 0 14px -3px rgba(59,130,246,0.6)" : "none",
                        }}
                      >
                        {sector}
                      </button>
                    ))}
                  </div>

                  <div className="flex flex-wrap gap-3 items-center">
                    <input
                      placeholder="Custom market focus (e.g., devtools, edtech, healthcare)"
                      value={nicheWish}
                      onChange={(e) => setNicheWish(e.target.value)}
                      className="flex-1 min-w-[220px] h-11 px-3.5 rounded-xl border border-[var(--border)] bg-[#06070d] text-xs font-medium text-white placeholder:text-[#6f779c] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)]"
                    />
                    <button
                      type="submit"
                      disabled={busyDiscover}
                      className="btn-cobalt-glow h-11 px-6 rounded-full text-xs font-bold inline-flex items-center gap-2 cursor-pointer disabled:opacity-55"
                    >
                      {busyDiscover && <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />}
                      {busyDiscover ? "Stress-Testing Sectors..." : "Find Opportunities"}
                      {!busyDiscover && <ArrowRight className="w-4 h-4" aria-hidden="true" />}
                    </button>
                  </div>

                  {/* Interactive Trending Sector Momentum Strip */}
                  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 pt-1">
                    {(nicheClusters.length > 0
                      ? nicheClusters.slice(0, 4).map((c) => ({
                          slug: c.slug,
                          name: c.name,
                          stage: c.lifecycle_stage,
                          metric: `${c.size} signals · +${c.trend_slope.toFixed(1)}`,
                        }))
                      : [
                          { slug: "devtools", name: "DevOps & Cluster Tooling", stage: "growing", metric: "+38% signal slope" },
                          { slug: "aiops", name: "AI Observability & Guardrails", stage: "emerging", metric: "+44% signal slope" },
                          { slug: "privacy", name: "Local-First & Zero-Egress", stage: "emerging", metric: "+29% signal slope" },
                          { slug: "fintech", name: "SMB Audit & Reconciliation", stage: "steady", metric: "+21% signal slope" },
                        ]
                    ).map((sectorCard) => {
                      const active = nicheWish.toLowerCase() === sectorCard.slug.toLowerCase();
                      return (
                        <button
                          key={sectorCard.slug}
                          type="button"
                          onClick={() => setNicheWish(sectorCard.slug)}
                          className="p-3.5 rounded-2xl border text-left transition cursor-pointer hover:-translate-y-0.5"
                          style={{
                            backgroundColor: active ? "rgba(37,99,235,0.22)" : "#070811",
                            borderColor: active ? "#60a5fa" : "var(--border)",
                            boxShadow: active ? "0 0 16px -4px rgba(59,130,246,0.45)" : "none",
                          }}
                        >
                          <div className="flex items-center justify-between gap-2 text-[10px] font-mono uppercase">
                            <span className="text-[#60a5fa] font-bold">{sectorCard.slug}</span>
                            <span className="px-2 py-0.5 rounded-full bg-[#13162a] text-[#cbd0ee]">
                              {sectorCard.stage}
                            </span>
                          </div>
                          <div className="text-xs font-extrabold text-white mt-1.5 truncate">
                            {sectorCard.name}
                          </div>
                          <div className="text-[11px] font-mono text-[var(--verdict-go)] mt-1">
                            {sectorCard.metric}
                          </div>
                        </button>
                      );
                    })}
                  </div>
                </form>

                {/* M7 Selected Sector Monthly Trend Series & Identified Gaps (Area Chart - Axes) */}
                {(() => {
                  const selectedSector = nicheClusters.find(
                    (c) => c.slug.toLowerCase() === nicheWish.trim().toLowerCase(),
                  ) ??
                    nicheClusters[0] ?? {
                      slug: nicheWish || "devtools",
                      name: `${nicheWish || "DevTools"} Ecosystem`,
                      lifecycle_stage: "growing",
                      trend_slope: 0.34,
                      size: 142,
                      monthly_series: [
                        { month: "Jan", mentions: 28, complaints: 12 },
                        { month: "Feb", mentions: 36, complaints: 18 },
                        { month: "Mar", mentions: 33, complaints: 16 },
                        { month: "Apr", mentions: 45, complaints: 24 },
                        { month: "May", mentions: 48, complaints: 27 },
                        { month: "Jun", mentions: 54, complaints: 31 },
                      ],
                      gaps: [
                        {
                          gap_id: "gap_ci_debug",
                          title: "Ephemeral Staging Trace Diagnostics",
                          problem_summary:
                            "Engineers lose hours reproducing transient network & schema failures across ephemeral previews.",
                          severity: 0.84,
                        },
                        {
                          gap_id: "gap_audit_proxy",
                          title: "Zero-Egress Payload Compliance Proxy",
                          problem_summary:
                            "Teams need lightweight local PII redaction before telemetry leaves regulated VPCs.",
                          severity: 0.78,
                        },
                      ],
                    };
                  const series =
                    selectedSector.monthly_series && selectedSector.monthly_series.length > 0
                      ? selectedSector.monthly_series
                      : [
                          { month: "Jan", mentions: 28, complaints: 12 },
                          { month: "Feb", mentions: 36, complaints: 18 },
                          { month: "Mar", mentions: 33, complaints: 16 },
                          { month: "Apr", mentions: 45, complaints: 24 },
                          { month: "May", mentions: 48, complaints: 27 },
                          { month: "Jun", mentions: 54, complaints: 31 },
                        ];
                  const gaps =
                    selectedSector.gaps && selectedSector.gaps.length > 0
                      ? selectedSector.gaps
                      : [
                          {
                            gap_id: "gap_default_1",
                            title: `${selectedSector.name} Workflow Bottleneck`,
                            problem_summary:
                              "Recurring builder threads highlight slow manual triage and fragmented tooling.",
                            severity: 0.81,
                          },
                        ];
                  return (
                    <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
                      <div className="lg:col-span-7">
                        <GreenlightAreaAxesChart
                          title={`${selectedSector.name} · Monthly Launch & Complaint Trend`}
                          description={`Stage: ${selectedSector.lifecycle_stage} · Slope ${
                            selectedSector.trend_slope >= 0 ? "+" : ""
                          }${selectedSector.trend_slope.toFixed(2)}`}
                          badge={
                            <span className="px-2.5 py-0.5 rounded-full text-[10px] font-mono bg-[#14172b] border border-[var(--border)] text-[#cbd0ee]">
                              {selectedSector.size} cards
                            </span>
                          }
                          data={series.map((pt) => ({
                            label: pt.month,
                            primary: pt.mentions,
                            secondary: pt.complaints,
                          }))}
                          primaryLabel="Mentions"
                          secondaryLabel="Pain Complaints"
                          primaryColor="#3b82f6"
                          secondaryColor="#34d399"
                          heightClass="h-44"
                        />
                      </div>
                      <div className="lg:col-span-5 obsidian-card rounded-3xl p-6 space-y-3">
                        <div className="text-sm font-extrabold text-white">
                          M7 Identified Ecosystem Gaps ({selectedSector.slug})
                        </div>
                        <div className="space-y-2.5 max-h-52 overflow-y-auto pr-1">
                          {gaps.map((g) => (
                            <div
                              key={g.gap_id}
                              className="p-3 rounded-2xl bg-[#070811] border border-[var(--border)] space-y-1 text-xs"
                            >
                              <div className="flex items-center justify-between gap-2 font-bold text-white">
                                <span>{g.title}</span>
                                <span className="font-mono text-[10px] text-[var(--verdict-pivot)]">
                                  sev {(g.severity * 100).toFixed(0)}%
                                </span>
                              </div>
                              <p className="text-[11px] text-[#8f96b8] leading-relaxed">
                                {g.problem_summary}
                              </p>
                            </div>
                          ))}
                        </div>
                      </div>
                    </div>
                  );
                })()}

                {discoverList.length > 0 && (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                    {discoverList.map((item) => (
                      <article
                        key={item.idea_id || item.title}
                        className="obsidian-card rounded-3xl p-6 flex flex-col justify-between gap-4 hover:border-[var(--border-strong)] transition"
                      >
                        <div className="space-y-3">
                          <div className="flex items-start justify-between gap-2">
                            <h3 className="font-extrabold text-base text-white leading-snug">{item.title}</h3>
                            <span
                              className="font-mono font-extrabold text-xs px-3 py-1 rounded-full shrink-0"
                              style={{
                                backgroundColor:
                                  item.verdict.verdict === "GO"
                                    ? "var(--verdict-go-bg)"
                                    : "var(--verdict-pivot-bg)",
                                color:
                                  item.verdict.verdict === "GO"
                                    ? "var(--verdict-go)"
                                    : "var(--verdict-pivot)",
                              }}
                            >
                              {item.verdict.verdict} · {item.verdict.score}
                            </span>
                          </div>
                          <p className="text-xs text-[#8f96b8] leading-relaxed">{item.pitch_text}</p>
                          <div className="flex flex-wrap gap-2 text-[10px] font-mono text-[#cbd0ee]">
                            <span className="px-2.5 py-0.5 rounded-full bg-[#070811] border border-[var(--border)]">
                              {item.verdict.stability}
                            </span>
                            <span className="px-2.5 py-0.5 rounded-full bg-[#070811] border border-[var(--border)]">
                              {(item.verdict.confidence * 100).toFixed(0)}% confidence
                            </span>
                          </div>
                        </div>
                        <button
                          type="button"
                          onClick={() => {
                            setIdeaTitle(item.title);
                            setIdeaPitch(item.pitch_text);
                            setLastChallenge(null);
                            setRunContext({
                              activeIdeaId: item.idea_id,
                              activeVerdict: item.verdict,
                            });
                            void gatewayApi
                              .searchKb(item.title)
                              .then((kb) => setRunContext({ validateEvidence: kb.data }))
                              .catch(() => undefined);
                            navigate("/validate");
                          }}
                          className="btn-cobalt-glow h-10 px-5 rounded-full text-xs font-bold inline-flex items-center justify-center gap-1.5 cursor-pointer self-start"
                        >
                          Inspect Full Report
                          <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                        </button>
                      </article>
                    ))}
                  </div>
                )}

                {renderPipelineTheater("discover")}

                {debateLog.length > 0 && (
                  <div className="obsidian-card rounded-3xl p-5 space-y-3">
                    <div className="text-xs font-extrabold text-white flex items-center gap-2">
                      <MessageSquare className="w-3.5 h-3.5 text-[#60a5fa]" aria-hidden="true" />
                      3-Round Ideator vs. Skeptic &amp; Critic Debate Log
                    </div>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                      {debateLog.map((entry, idx) => (
                        <div
                          key={idx}
                          className="p-3 rounded-2xl bg-[#070811] border border-[var(--border)] text-xs space-y-1"
                        >
                          <div className="flex items-center justify-between gap-2 font-mono text-[10px]">
                            <span className="text-[#60a5fa] font-bold">
                              Round {String(entry.round ?? idx + 1)} · {String(entry.agent ?? "agent")}
                            </span>
                            <span
                              className="px-2 py-0.5 rounded-full uppercase font-bold"
                              style={{
                                backgroundColor:
                                  entry.action === "dropped"
                                    ? "var(--verdict-nogo-bg)"
                                    : "var(--verdict-go-bg)",
                                color:
                                  entry.action === "dropped"
                                    ? "var(--verdict-nogo)"
                                    : "var(--verdict-go)",
                              }}
                            >
                              {String(entry.action ?? "reviewed")}
                            </span>
                          </div>
                          <div className="font-bold text-white">{String(entry.idea ?? "")}</div>
                          <div className="text-[11px] text-[#8f96b8]">{String(entry.detail ?? "")}</div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {droppedIdeas.length > 0 && (
                  <div className="rounded-2xl p-4 border border-[var(--border)] bg-[#0c0e1d] text-xs text-[#cbd0ee] leading-relaxed">
                    <strong className="text-white">Eliminated during Adversarial Stress-Test:</strong>{" "}
                    {droppedIdeas.map((d) => `${d.title} (${d.reason})`).join(" · ")}
                  </div>
                )}
              </section>,
            )}
          />

          <Route
            path="/compare"
            element={wrapDashboard(
              <CompareWorkspaceView
                ideasHistory={ideasHistory}
                compareA={compareA}
                compareB={compareB}
                loadingVersionId={loadingVersionId}
                onInspectVersions={(ideaId, title) => void handleInspectIdeaVersions(ideaId, title)}
                onComparePair={(idA, idB) => void handleCompareTwoIdeas(idA, idB)}
                onLoadSampleComparison={(a, b) => setRunContext({ compareA: a, compareB: b })}
              />,
            )}
          />

          <Route
            path="/ops"
            element={wrapDashboard(
              <InsightsWorkspaceView
                opsSummary={opsSummary}
                runTrace={runTrace}
                busyAction={busyOpsAction}
                onRunEval={handleRunAgentOpsEval}
                onRunRagOpsEval={handleRunRagOpsEval}
                onComputeDrift={handleComputeDrift}
                onRefreshScouts={handleRefreshLiveScouts}
              />,
            )}
          />
        </Route>

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>

      <AuthModal
        open={authModalOpen && !isAuthenticated}
        initialMode={authInitialMode}
        notice={authNotice}
        onClose={() => {
          setAuthModalOpen(false);
          setAuthNotice("");
        }}
        onSuccess={(mode) => {
          setAuthModalOpen(false);
          setAuthNotice("");
          if (mode === "register") {
            navigate("/profile", { replace: true });
          } else {
            navigate(pendingPath, { replace: true });
          }
        }}
      />

      <ClarificationDialog
        open={clarifyDialogOpen}
        clarifications={clarifications}
        answers={clarifyAnswers}
        submittedRecord={clarificationRecord}
        busy={busyClarify}
        onChangeAnswer={(key, val) => setClarifyAnswers((prev) => ({ ...prev, [key]: val }))}
        onSubmit={handleAnswerSubmit}
        onClose={() => {
          setClarifyDialogOpen(false);
          if (clarifications.length > 0 && !busyClarify) {
            toast.info("Clarification paused — click Node 03 (Scope Clarifier) anytime to reopen.", {
              duration: 4500,
            });
          }
        }}
      />

      <Toaster />
      {isAuthenticated && <LiveAgentDock events={sseEvents} active={sseActive} />}
    </>
  );
}

export function App() {
  const inRouter = useInRouterContext();
  if (inRouter) {
    return <AppShell />;
  }
  return (
    <BrowserRouter>
      <AppShell />
    </BrowserRouter>
  );
}

export default App;
