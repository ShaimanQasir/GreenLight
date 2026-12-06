import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { clearAllClientState, gatewayApi } from "./api/client";
import { EvidencePoolPanel } from "./components/domain/EvidencePoolPanel";
import { VerdictBentoCard } from "./components/domain/VerdictBentoCard";
import { AgentWorkflowCanvas } from "./components/workflow/AgentWorkflowCanvas";
import { CompareWorkspaceView } from "./pages/CompareWorkspaceView";
import { DashboardOverview } from "./pages/DashboardOverview";
import { InsightsWorkspaceView } from "./pages/InsightsWorkspaceView";
import { ProfilePage } from "./pages/ProfilePage";
import { AUTH_STORAGE_KEY, useAuthStore } from "./store/authStore";
import { useWorkspaceStore } from "./store/workspaceStore";
import type { VerdictResult } from "./types/domain";

const MOCK_VERDICT: VerdictResult = {
  idea_id: "idea_1",
  version: 1,
  run_id: "run_1",
  verdict: "PIVOT",
  stability: "BORDERLINE",
  score: 69.9,
  confidence: 0.74,
  gates: { evidence: "pass", feasibility: "pass", risk: "pass", duplicate: "pass" },
  gate_details: [
    { gate: "evidence", passed: true, reason: "5 sources across 3 platforms" },
    { gate: "feasibility", passed: true, reason: "80h fits 120h available" },
    { gate: "risk", passed: true, reason: "Clean" },
    { gate: "duplicate", passed: true, reason: "Unique sub-segment" },
  ],
  weights: {
    demand_pain: 15,
    competition: 15,
    differentiation: 15,
    feasibility: 25,
    risk: 10,
    learning: 20,
  },
  thresholds: { T_go: 70, T_no: 50, floor: 1.5 },
  scores: [
    {
      dimension: "demand_pain",
      score: 3.5,
      confidence: 0.8,
      evidence_ids: ["card_8f21#c2"],
      features: {},
      reason: "Recurring complaints on HN and GitHub",
      rubric_version: "demand_pain@v1",
      model: "gemini",
    },
    {
      dimension: "competition",
      score: 2.0,
      confidence: 0.7,
      evidence_ids: ["card_77a1#c0"],
      features: {},
      reason: "Multiple generalist tools exist",
      rubric_version: "competition@v1",
      model: "gemini",
    },
  ],
  weakest_dimension: "competition",
  insufficiency_reason: null,
  what_would_make_go: [
    {
      change: "Narrow to enterprise DevOps policy debugging",
      target_dimension: "competition",
      current_score: 2.0,
      required_score: 3.0,
      new_score: 73.5,
      new_verdict: "GO",
      new_stability: "STABLE",
    },
  ],
  sensitivity: {
    runs: 14,
    flipped: 3,
    flip_triggers: [
      {
        perturbation: "weight_minus_20",
        target_dimension: "feasibility",
        perturbed_score: 69.9,
        perturbed_verdict: "PIVOT",
        flipped: true,
      },
    ],
  },
  versions: { engine: "m11@v1", rubrics: "r1" },
};

describe("Greenlight Dark Obsidian SaaS UI, Dashboard Sidebar & Auth Middleware", () => {
  beforeEach(() => {
    clearAllClientState();
    vi.restoreAllMocks();
  });

  afterEach(() => {
    clearAllClientState();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it("renders cosmic dark landing sections, switches calibration previews, and omits light-theme toggle", async () => {
    render(
      <MemoryRouter initialEntries={["/"]}>
        <App />
      </MemoryRouter>,
    );
    expect(await screen.findByRole("heading", { name: /Validate fast when ideas arise/i })).toBeInTheDocument();
    expect(screen.getByText(/Unified validation platform/i)).toBeInTheDocument();
    expect(screen.getByText(/Built on a solid foundation/i)).toBeInTheDocument();
    expect(screen.getAllByText(/Demand Patterns/i).length).toBeGreaterThanOrEqual(1);
    expect(screen.queryByText(/Workspace Plans/i)).not.toBeInTheDocument();
    expect(screen.getByText(/Frequently Asked Questions/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Toggle color theme/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("navigation", { name: /Workspace Sidebar Navigation/i })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /^startup$/i }));
    expect(screen.getByText("68.5")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /^course project$/i }));
    expect(screen.getByText("77.0")).toBeInTheDocument();
  });

  it("replays non-overlapping hanging tag tension drops on revisit and renders navbar, FAQ, and bottom showcase", async () => {
    let observerCb: ((entries: Array<{ isIntersecting: boolean }>) => void) | null = null;
    const MockIntersectionObserver = vi.fn((cb: (entries: Array<{ isIntersecting: boolean }>) => void) => {
      observerCb = cb;
      return {
        observe: vi.fn(),
        unobserve: vi.fn(),
        disconnect: vi.fn(),
      };
    });
    vi.stubGlobal("IntersectionObserver", MockIntersectionObserver);

    const { container } = render(
      <MemoryRouter initialEntries={["/"]}>
        <App />
      </MemoryRouter>,
    );

    expect(screen.getByRole("button", { name: /^Log in$/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Start Free/i })).toBeInTheDocument();
    expect(screen.getByText(/Build what the market/i)).toBeInTheDocument();
    expect(screen.getByText(/All Validation Engines Operational/i)).toBeInTheDocument();

    // Non-overlapping horizontal spacing across the 5 chandelier hanging wire slots
    const wireSlots = container.querySelectorAll("[style*='--wire-h']");
    expect(wireSlots.length).toBe(5);
    const parentLefts = Array.from(wireSlots).map((el) =>
      (el.parentElement?.parentElement as HTMLElement | null)?.style.left,
    );
    expect(parentLefts).toEqual(["12%", "31%", "50%", "69%", "88%"]);

    // Replay cycle when scrolling into view -> leaving -> revisiting
    const trigger = (isIntersecting: boolean) => {
      observerCb?.([{ isIntersecting }]);
    };

    const faqSecond = screen.getByRole("button", {
      name: /What happens when an idea gets a PIVOT or Insufficient Evidence verdict/i,
    });
    expect(faqSecond).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(faqSecond);
    expect(faqSecond).toHaveAttribute("aria-expanded", "true");

    await waitFor(() => {
      trigger(true);
      expect(container.querySelectorAll(".animate-heavy-drop").length).toBe(5);
      expect(container.querySelectorAll(".animate-string-pull").length).toBe(5);
    });

    await waitFor(() => {
      trigger(false);
      expect(container.querySelectorAll(".animate-heavy-drop").length).toBe(0);
    });

    await waitFor(() => {
      trigger(true);
      expect(container.querySelectorAll(".animate-heavy-drop").length).toBe(5);
      expect(container.querySelectorAll(".animate-tension-knot").length).toBe(5);
    });

    // Capabilities: Live trajectory calibration presets & animated 5-option rotating Quick issue resolution
    expect(screen.getByText(/\+24% Signal Lift/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Preview trajectory preset 2/i }));
    expect(screen.getByText(/\+31% Signal Lift/i)).toBeInTheDocument();
    expect(container.querySelectorAll(".animate-radar-beacon").length).toBeGreaterThanOrEqual(1);

    const resolutionCards = container.querySelectorAll("[data-resolution-slot]");
    expect(resolutionCards.length).toBe(5);
    expect(container.querySelector("[data-resolution-slot='top']")).toHaveTextContent(/Verified/i);
    expect(container.querySelector("[data-resolution-slot='bottom']")).toHaveTextContent(/Stress-Testing/i);

    fireEvent.click(screen.getByRole("button", { name: /Show resolution item 2: Stress-Testing/i }));
    expect(container.querySelector("[data-resolution-slot='top']")).toHaveTextContent(/Stress-Testing/i);
    expect(container.querySelector("[data-resolution-slot='bottom']")).toHaveTextContent(/Evidence Locked/i);

    // Foundation floating card wrappers & orbital beam overlays
    expect(container.querySelectorAll(".animate-foundation-float").length).toBe(5);

    // Navbar BrandMark curves left edge to match capsule navbar while keeping right-side radius
    const navBadge = container.querySelector("header [data-testid='brand-mark-badge']");
    expect(navBadge).not.toBeNull();
    expect(navBadge?.className).toContain("rounded-l-full");
    expect(navBadge?.className).toContain("rounded-r-xl");

    const footerBadge = container.querySelector("footer [data-testid='brand-mark-badge']");
    expect(footerBadge).not.toBeNull();
    expect(footerBadge?.className).toContain("rounded-xl");
    expect(footerBadge?.className).not.toContain("rounded-l-full");
  });

  it("blocks unauthenticated workspace navigation and provides Google SSO, password toggle, and quick demo fill", async () => {
    render(
      <MemoryRouter initialEntries={["/validate"]}>
        <App />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /Validate fast when ideas arise/i })).toBeInTheDocument();
      expect(screen.getByRole("dialog", { name: /Account Authentication/i })).toBeInTheDocument();
    });
    expect(screen.queryByText(/Product Concept Brief/i)).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Continue with Google/i }));
    expect(screen.getByText(/Google Single Sign-On activates/i)).toBeInTheDocument();

    const pwInput = screen.getByLabelText("Password");
    expect(pwInput).toHaveAttribute("type", "password");
    fireEvent.click(screen.getByRole("button", { name: /Show password/i }));
    expect(pwInput).toHaveAttribute("type", "text");

    fireEvent.click(screen.getByRole("button", { name: /Indie Builder · 10h\/wk/i }));
    expect(screen.getByPlaceholderText("Email")).toHaveValue("portfolio@greenlight.edu");

    // Auth dialog maintains identical compact screen-fitted height & width with zero scrollbars
    const authDialog = screen.getByRole("dialog", { name: /Account Authentication/i });
    expect(authDialog.className).toContain("overflow-hidden");
    expect(authDialog.className).not.toContain("overflow-y-auto");

    const dialogCard = authDialog.firstElementChild as HTMLElement;
    const loginCardClass = dialogCard.className;
    expect(loginCardClass).toContain("max-w-lg");
    expect(loginCardClass).toContain("h-[580px]");
    expect(loginCardClass).toContain("overflow-hidden");
    expect(dialogCard.querySelector(".overflow-y-auto")).toBeNull();

    fireEvent.click(screen.getByRole("tab", { name: /Create Account/i }));
    expect(screen.getByRole("heading", { name: /Create your account/i })).toBeInTheDocument();
    expect(dialogCard.className).toBe(loginCardClass);
    expect(screen.getByLabelText("Confirm Password")).toBeInTheDocument();
    expect(screen.queryByLabelText(/Full Name/i)).not.toBeInTheDocument();
    expect(screen.queryByLabelText(/Core Technical Skills/i)).not.toBeInTheDocument();
    expect(screen.queryByLabelText(/Primary Objective/i)).not.toBeInTheDocument();
    expect(screen.queryByLabelText(/Infrastructure Tier/i)).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: /Sign In/i }));
    expect(screen.getByRole("heading", { name: /Welcome back/i })).toBeInTheDocument();
    expect(dialogCard.className).toBe(loginCardClass);
  });

  it("validates confirm password on generic signup and routes new users directly to post-login profile setup", async () => {
    const mockFetch = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/auth/register")) {
        const body = JSON.parse(String(init?.body || "{}"));
        expect(body).toEqual({
          email: "founder.new@greenlight.dev",
          password: "StrongPassword99!",
        });
        return new Response(
          JSON.stringify({
            status: 201,
            success: true,
            message: "Registration successful",
            data: {
              access_token: "reg_access_v1",
              refresh_token: "reg_refresh_v1",
              token_type: "bearer",
              expires_in: 900,
              user: { id: "u_new", email: "founder.new@greenlight.dev", display_name: "Founder New" },
              profile_version_id: "pv_new_1",
              profile: {
                user_id: "u_new",
                profile_version: 1,
                skills: ["python", "react"],
                hours_per_week: 10,
                weeks_available: 12,
                team_size: 2,
                compute: "laptop",
                goal: "portfolio",
                interests: [],
              },
            },
          }),
          { status: 201, headers: { "Content-Type": "application/json" } },
        );
      }
      if (url.endsWith("/auth/me")) {
        return new Response(
          JSON.stringify({
            status: 200,
            success: true,
            message: "OK",
            data: {
              user: { id: "u_new", email: "founder.new@greenlight.dev", display_name: "Founder New" },
              profile_version_id: "pv_new_1",
              profile: useAuthStore.getState().profile,
            },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      return new Response(
        JSON.stringify({ status: 200, success: true, message: "OK", data: [] }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      );
    });
    vi.stubGlobal("fetch", mockFetch);

    render(
      <MemoryRouter initialEntries={["/"]}>
        <App />
      </MemoryRouter>,
    );

    fireEvent.click(await screen.findByRole("button", { name: /Start Free/i }));
    expect(screen.getByRole("heading", { name: /Create your account/i })).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/Work or Personal Email/i), {
      target: { value: "founder.new@greenlight.dev" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "StrongPassword99!" },
    });
    fireEvent.change(screen.getByLabelText("Confirm Password"), {
      target: { value: "MismatchPassword!" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Create Account & Continue/i }));
    expect(screen.getByRole("alert")).toHaveTextContent(/Passwords do not match/i);
    expect(mockFetch).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText("Confirm Password"), {
      target: { value: "StrongPassword99!" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Create Account & Continue/i }));

    await waitFor(() => {
      expect(screen.getByText(/Initial Profile Setup/i)).toBeInTheDocument();
      expect(screen.getByLabelText(/Workspace \/ Builder Name/i)).toBeInTheDocument();
    });
  });

  it("renders collapsible obsidian sidebar after login, rotates expired tokens via refresh, and clears all data on logout", async () => {
    const mockFetch = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const authHeader = new Headers(init?.headers).get("Authorization");

      if (url.endsWith("/auth/login")) {
        return new Response(
          JSON.stringify({
            status: 200,
            success: true,
            message: "Login successful",
            data: {
              access_token: "access_v1",
              refresh_token: "refresh_v1",
              token_type: "bearer",
              expires_in: 900,
              user: { id: "u1", email: "ali@nu.edu.pk", display_name: "Ali Raza" },
              profile_version_id: "pv1",
              profile: {
                user_id: "u1",
                profile_version: 2,
                skills: ["Python"],
                hours_per_week: 12,
                weeks_available: 12,
                team_size: 2,
                compute: "laptop",
                goal: "portfolio",
                interests: ["devtools"],
              },
            },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }

      if (url.endsWith("/auth/me")) {
        return new Response(
          JSON.stringify({
            status: 200,
            success: true,
            message: "Profile fetched",
            data: {
              user: { id: "u1", email: "ali@nu.edu.pk", display_name: "Ali Raza" },
              profile_version_id: "pv1",
              profile: useAuthStore.getState().profile,
            },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }

      if (url.endsWith("/ideas") && authHeader === "Bearer access_v1") {
        return new Response(
          JSON.stringify({
            status: 401,
            success: false,
            message: "Access token expired",
            data: [],
          }),
          { status: 401, headers: { "Content-Type": "application/json" } },
        );
      }

      if (url.endsWith("/auth/refresh")) {
        const body = JSON.parse(String(init?.body || "{}"));
        expect(body.refresh_token).toBe("refresh_v1");
        return new Response(
          JSON.stringify({
            status: 200,
            success: true,
            message: "Rotated",
            data: {
              access_token: "access_v2",
              refresh_token: "refresh_v2",
              token_type: "bearer",
              expires_in: 900,
              user: { id: "u1", email: "ali@nu.edu.pk", display_name: "Ali Raza" },
              profile_version_id: "pv1",
              profile: useAuthStore.getState().profile,
            },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }

      if (url.endsWith("/ideas") && authHeader === "Bearer access_v2") {
        return new Response(
          JSON.stringify({
            status: 200,
            success: true,
            message: "OK",
            data: [
              {
                id: "idea_42",
                title: "Policy Lens",
                origin: "validated",
                latest_version: 1,
                verdict: "GO",
                stability: "STABLE",
                score: 76.2,
                created_at: "2026-12-01",
              },
            ],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }

      if (url.endsWith("/agentops/summary") || url.endsWith("/niches")) {
        return new Response(
          JSON.stringify({ status: 200, success: true, message: "OK", data: [] }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }

      if (url.endsWith("/auth/logout")) {
        const body = JSON.parse(String(init?.body || "{}"));
        expect(authHeader).toBe("Bearer access_v2");
        expect(body.refresh_token).toBe("refresh_v2");
        return new Response(
          JSON.stringify({ status: 200, success: true, message: "Logged out", data: { revoked: true } }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }

      return new Response(JSON.stringify({ status: 404, success: false, message: "Not found", data: [] }), {
        status: 404,
        headers: { "Content-Type": "application/json" },
      });
    });

    vi.stubGlobal("fetch", mockFetch);

    const loginRes = await gatewayApi.login("ali@nu.edu.pk", "password1234");
    useAuthStore.getState().setSession(loginRes.data);
    useWorkspaceStore.getState().setRunContext({ activeVerdict: MOCK_VERDICT, activeIdeaId: "idea_1" });

    expect(localStorage.getItem(AUTH_STORAGE_KEY)).toContain("Ali Raza");

    const ideas = await gatewayApi.listIdeas();
    expect(ideas.data[0].title).toBe("Policy Lens");
    expect(useAuthStore.getState().accessToken).toBe("access_v2");

    render(
      <MemoryRouter initialEntries={["/validate"]}>
        <App />
      </MemoryRouter>,
    );

    const nav = await screen.findByRole("navigation", { name: /Workspace Sidebar Navigation/i });
    expect(nav).toBeInTheDocument();
    const breadcrumbNav = screen.getByRole("navigation", { name: /breadcrumb/i });
    expect(breadcrumbNav).toHaveTextContent(/Greenlight.*Workspace.*Core.*Idea Validator/i);

    const verdictCard = screen.getByTestId("verdict-bento-card");
    const nodeButton = screen.getByRole("button", { name: /Decision & Stress-Test Node 08/i });
    expect(verdictCard.compareDocumentPosition(nodeButton) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();

    const activeValidateLink = screen.getByRole("link", { name: /Idea Validator/i });
    expect(activeValidateLink).toHaveAttribute("aria-current", "page");
    expect(activeValidateLink.className).not.toContain("btn-cobalt-glow");
    const collapseBtn = screen.getByRole("button", { name: /Collapse sidebar/i });
    expect(collapseBtn).toHaveAttribute("aria-expanded", "true");
    fireEvent.click(collapseBtn);
    expect(screen.getByRole("button", { name: /Expand sidebar/i })).toHaveAttribute("aria-expanded", "false");

    const logoutBtn = await screen.findByRole("button", { name: /Log out/i });
    await waitFor(() => {
      expect(mockFetch).toHaveBeenCalledWith(expect.stringMatching(/\/auth\/me$/), expect.anything());
    });
    fireEvent.click(logoutBtn);

    await waitFor(() => {
      expect(useAuthStore.getState().isAuthenticated).toBe(false);
      expect(useAuthStore.getState().user).toBeNull();
      expect(useWorkspaceStore.getState().activeVerdict).toBeNull();
      expect(localStorage.getItem(AUTH_STORAGE_KEY)).toBeNull();
      expect(screen.getByRole("heading", { name: /Validate fast when ideas arise/i })).toBeInTheDocument();
    });
  });

  it("renders VerdictBentoCard gates, clickable citations, challenge and what-if simulation", () => {
    let challenged = "";
    let applied = "";
    render(
      <VerdictBentoCard
        verdict={MOCK_VERDICT}
        cacheHit={true}
        evidence={[
          {
            evidence_id: "card_8f21#c2",
            card_id: "card_8f21",
            quote: "Teams struggle debugging dropped NetworkPolicy traffic.",
            source: "github",
            url: "https://github.com/example/policy",
            retrieved_at: "2026-12-01",
          },
        ]}
        onChallenge={(dim) => {
          challenged = dim;
        }}
        onApplyWhatIf={(dim) => {
          applied = dim;
        }}
      />,
    );

    expect(screen.getByText(/PIVOT · BORDERLINE/i)).toBeInTheDocument();
    const citationBtn = screen.getByRole("button", { name: "[card_8f21#c2]" });
    expect(citationBtn).toBeInTheDocument();
    expect(screen.getByText(/INSTANT SNAPSHOT/i)).toBeInTheDocument();

    fireEvent.click(citationBtn);
    expect(
      screen.getByText(/Teams struggle debugging dropped NetworkPolicy traffic\./i),
    ).toBeInTheDocument();

    const challengeButtons = screen.getAllByRole("button", { name: /Challenge/i });
    fireEvent.click(challengeButtons[0]);
    expect(challenged).toBe("demand_pain");

    fireEvent.click(screen.getByRole("button", { name: /Apply & Compute v2/i }));
    expect(applied).toBe("competition");
  });

  it("renders transparent insufficient evidence guidance without guessing", () => {
    render(
      <VerdictBentoCard
        verdict={{
          ...MOCK_VERDICT,
          verdict: "INSUFFICIENT_EVIDENCE",
          score: 0,
          insufficiency_reason: "Found 2 sources on 1 platform; need >= 3 on 2+ platforms",
        }}
      />,
    );
    expect(screen.getByText(/Additional Market Proof Needed/i)).toBeInTheDocument();
    expect(screen.getByText(/Found 2 sources on 1 platform/i)).toBeInTheDocument();
  });

  it("renders spacious obsidian n8n node graph with SVG Bezier conduits, zoom controls, and inspector dialog", () => {
    const { container } = render(
      <AgentWorkflowCanvas
        mode="validate"
        profile={{
          user_id: "u1",
          profile_version: 2,
          skills: ["Python", "React"],
          hours_per_week: 12,
          weeks_available: 12,
          team_size: 2,
          compute: "laptop",
          goal: "portfolio",
          interests: ["devtools"],
        }}
        ideaTitle="Calico NetworkPolicy Debugger"
        ideaPitch="Visualize Kubernetes dropped packets live."
        targetUser="DevOps teams"
        estHours="80"
        nicheWish="devtools"
        activeRunId="run_1"
        activeVerdict={MOCK_VERDICT}
        validateEvidence={[
          {
            evidence_id: "card_8f21#c2",
            card_id: "card_8f21",
            quote: "Teams struggle debugging dropped NetworkPolicy traffic.",
            source: "github",
            url: "https://github.com/example/policy",
            retrieved_at: "2026-12-01",
          },
        ]}
        clarifications={[]}
        approvalPrompt={null}
        cacheHit={false}
        sseActive={false}
        sseEvents={["Completed: PIVOT (69.9)"]}
        discoverList={[]}
        droppedIdeas={[]}
        debateLog={[]}
        runTrace={{
          run_id: "run_1",
          summary: {
            tokens_in: 410,
            tokens_out: 180,
            cost_usd: 0.0012,
            latency_ms: 245,
            cache_hits: 0,
            fallbacks: 0,
            status: "ok",
          },
          steps: [
            {
              step_id: 3,
              parent_step: 2,
              agent: "m11_verdict_engine",
              kind: "decision",
              tool: null,
              tokens_in: 0,
              tokens_out: 0,
              cost_usd: 0,
              latency_ms: 4,
              model: "deterministic@v1",
              cache_hit: false,
              error: null,
              ts: "2026-12-02T08:00:00Z",
            },
          ],
        }}
        opsSummary={null}
        errorMsg=""
      />,
    );

    expect(container.querySelector(".overflow-x-auto")).toBeNull();

    const bezierEdges = container.querySelectorAll("svg path[d^='M ']");
    expect(bezierEdges.length).toBeGreaterThanOrEqual(10);

    expect(screen.getByText("88%")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Zoom out node canvas/i }));
    expect(screen.getByText("78%")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Fit graph overview/i }));
    expect(screen.getByText("88%")).toBeInTheDocument();

    const decisionBtn = screen.getByRole("button", { name: /Decision & Stress-Test Node 08/i });
    fireEvent.click(decisionBtn);

    const dialog = screen.getByRole("dialog");
    expect(dialog).toBeInTheDocument();
    expect(dialog).toHaveTextContent(/deterministic@v1/i);
    expect(dialog).toHaveTextContent(/4ms/i);
    expect(dialog).toHaveTextContent(/PIVOT · 69.9 \(BORDERLINE\)/i);

    fireEvent.click(screen.getByRole("button", { name: /Input \/ Output/i }));
    expect(dialog).toHaveTextContent(/"verdict": "PIVOT"/i);

    fireEvent.click(screen.getByRole("button", { name: /Previous/i }));
    expect(screen.getByRole("dialog")).toHaveTextContent(/Multi-Angle Scoring/i);

    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("renders rich Version Compare benchmark diff, Workspace Insights, and expanded Builder Profile controls", async () => {
    render(
      <CompareWorkspaceView
        ideasHistory={[]}
        compareA={null}
        compareB={null}
        loadingVersionId={null}
        onInspectVersions={vi.fn()}
        onLoadSampleComparison={vi.fn()}
      />,
    );
    expect(screen.getByText(/SAMPLE DIFF/i)).toBeInTheDocument();
    expect(screen.getByText(/Factor Delta Matrix \(v1 -> v2\)/i)).toBeInTheDocument();

    render(
      <InsightsWorkspaceView
        opsSummary={{
          total_runs: 12,
          avg_cost_per_verdict_usd: 0.0021,
          avg_latency_ms: 410,
          total_cache_hits: 5,
          total_fallbacks: 0,
          blocked_injections: 1,
          latest_eval: {
            accuracy: 0.94,
            false_go_on_nogo: 0,
            passed_baseline: true,
            confusion_matrix: {},
          },
        }}
        runTrace={{
          run_id: "run_99",
          summary: {
            tokens_in: 300,
            tokens_out: 140,
            cost_usd: 0.001,
            latency_ms: 210,
            cache_hits: 0,
            fallbacks: 0,
            status: "ok",
          },
          steps: [
            {
              step_id: 1,
              parent_step: null,
              agent: "m11_verdict_engine",
              kind: "decision",
              tool: null,
              tokens_in: 0,
              tokens_out: 0,
              cost_usd: 0,
              latency_ms: 6,
              model: "deterministic@v1",
              cache_hit: false,
              error: null,
              ts: "2026-12-02T08:00:00Z",
            },
          ],
        }}
      />,
    );
    expect(screen.getByText(/Signal & Gate Integrity/i)).toBeInTheDocument();
    expect(screen.getByText(/Reference Benchmark Suite/i)).toBeInTheDocument();
    expect(screen.getByText(/Verdict Engine/i)).toBeInTheDocument();
    expect(screen.queryByText(/m11_verdict_engine/i)).not.toBeInTheDocument();

    const updateSpy = vi.spyOn(gatewayApi, "updateProfile").mockResolvedValue({
      status: 200,
      success: true,
      message: "Updated",
      data: {
        profile_version_id: "pv_next",
        profile: {
          user_id: "u1",
          profile_version: 3,
          skills: ["Python", "React", "Docker", "Rust"],
          hours_per_week: 10,
          weeks_available: 12,
          team_size: 2,
          compute: "laptop",
          goal: "portfolio",
          interests: ["devtools", "fintech"],
        },
      },
    });

    useAuthStore.getState().setUserProfile({
      user: { id: "u1", email: "demo@greenlight.edu", display_name: "Demo Builder" },
      profileVersionId: "pv_2",
      profile: {
        user_id: "u1",
        profile_version: 2,
        skills: ["Python", "React", "Docker"],
        hours_per_week: 10,
        weeks_available: 12,
        team_size: 2,
        compute: "laptop",
        goal: "portfolio",
        interests: ["devtools"],
      },
    });

    render(<ProfilePage />);
    fireEvent.change(screen.getByPlaceholderText(/Add custom skill/i), {
      target: { value: "Rust" },
    });
    fireEvent.click(screen.getAllByRole("button", { name: /^Add$/i })[0]);
    fireEvent.click(screen.getByRole("button", { name: /^fintech$/i }));
    fireEvent.click(screen.getByRole("button", { name: /Save Precision Profile/i }));

    await waitFor(() => {
      expect(updateSpy).toHaveBeenCalledWith(
        expect.objectContaining({
          skills: expect.arrayContaining(["Python", "React", "Docker", "Rust"]),
          interests: expect.arrayContaining(["devtools", "fintech"]),
        }),
      );
    });
  });

  it("exchanges Google OAuth redirect hash via POST /auth/google and navigates to dashboard", async () => {
    window.history.replaceState(null, "", "/#access_token=google_oauth_token_987654321");

    const mockFetch = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/auth/google")) {
        return new Response(
          JSON.stringify({
            status: 200,
            success: true,
            message: "Google authentication successful",
            data: {
              access_token: "gl_access_oauth",
              refresh_token: "gl_refresh_oauth",
              token_type: "bearer",
              expires_in: 900,
              user: { id: "u_oauth", email: "oauth@example.com", display_name: "OAuth Builder" },
              profile_version_id: "pv_oauth",
              profile: {
                user_id: "u_oauth",
                profile_version: 1,
                skills: ["Python", "React"],
                hours_per_week: 10,
                weeks_available: 12,
                team_size: 2,
                compute: "laptop",
                goal: "portfolio",
                interests: [],
              },
            },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      if (url.endsWith("/auth/me") || url.endsWith("/profile")) {
        return new Response(
          JSON.stringify({
            status: 200,
            success: true,
            message: "OK",
            data: {
              user: { id: "u_oauth", email: "oauth@example.com", display_name: "OAuth Builder" },
              profile_version_id: "pv_oauth",
              profile: {
                user_id: "u_oauth",
                profile_version: 1,
                skills: ["Python", "React"],
                hours_per_week: 10,
                weeks_available: 12,
                team_size: 2,
                compute: "laptop",
                goal: "portfolio",
                interests: [],
              },
            },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      return new Response(
        JSON.stringify({ status: 200, success: true, message: "OK", data: [] }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      );
    });
    vi.stubGlobal("fetch", mockFetch);

    render(
      <MemoryRouter initialEntries={["/"]}>
        <App />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(mockFetch).toHaveBeenCalledWith(
        expect.stringMatching(/\/auth\/google$/),
        expect.objectContaining({ method: "POST" }),
      );
      expect(useAuthStore.getState().isAuthenticated).toBe(true);
      expect(useAuthStore.getState().user?.email).toBe("oauth@example.com");
    });
  });

  it("renders two-idea side-by-side comparison selector in CompareWorkspaceView", () => {
    const onComparePair = vi.fn();
    render(
      <CompareWorkspaceView
        ideasHistory={[
          {
            id: "idea_a",
            title: "Policy Debugger",
            origin: "validated",
            latest_version: 1,
            verdict: "GO",
            stability: "STABLE",
            score: 79.4,
            created_at: "2026-12-01",
          },
          {
            id: "idea_b",
            title: "Generic Kanban Skin",
            origin: "validated",
            latest_version: 1,
            verdict: "PIVOT",
            stability: "BORDERLINE",
            score: 64.2,
            created_at: "2026-12-02",
          },
        ]}
        compareA={null}
        compareB={null}
        loadingVersionId={null}
        onInspectVersions={vi.fn()}
        onComparePair={onComparePair}
        onLoadSampleComparison={vi.fn()}
      />,
    );

    expect(screen.getByText(/Compare Two Saved Concepts/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Compare Selected Ideas/i }));
    expect(onComparePair).toHaveBeenCalledWith("idea_a", "idea_b");
  });

  it("renders M10t benchmark table, confusion matrix, interactive ops controls, and critic challenge banner", () => {
    const onRunEval = vi.fn();
    const onDeepScout = vi.fn();
    render(
      <InsightsWorkspaceView
        opsSummary={{
          total_runs: 4,
          avg_cost_per_verdict_usd: 0.0,
          avg_latency_ms: 480,
          total_cache_hits: 1,
          total_fallbacks: 0,
          blocked_injections: 2,
          latest_eval: {
            accuracy: 1.0,
            false_go_on_nogo: 0,
            retrieval_recall_at_5: 1.0,
            injection_block_rate: 1.0,
            passed_baseline: true,
            confusion_matrix: {
              GO: { GO: 11, PIVOT: 0, "NO-GO": 0, INSUFFICIENT_EVIDENCE: 0 },
              PIVOT: { GO: 0, PIVOT: 10, "NO-GO": 0, INSUFFICIENT_EVIDENCE: 0 },
            },
          },
          latest_drift: {
            median_freshness_days: 1.5,
            niche_coverage_pct: 99.2,
            kl_divergence: 0.08,
            drift_alert: false,
          },
        }}
        runTrace={null}
        onRunEval={onRunEval}
      />,
    );

    expect(screen.getByText(/M10t QLoRA Model Benchmark/i)).toBeInTheDocument();
    expect(screen.getByText(/Hosted \(Gemini\)/i)).toBeInTheDocument();
    expect(screen.getByText(/0\.0185/)).toBeInTheDocument();
    expect(screen.getByText(/0\.8750/)).toBeInTheDocument();
    expect(screen.getByText(/61\.1%/)).toBeInTheDocument();
    expect(screen.getByText(/0 FALSE-GO/i)).toBeInTheDocument();
    expect(screen.getByText(/Hybrid Knowledge Base Signal Explorer/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Run Verdict Eval/i }));
    expect(onRunEval).toHaveBeenCalledTimes(1);

    render(
      <VerdictBentoCard
        verdict={{
          ...MOCK_VERDICT,
          verdict: "INSUFFICIENT_EVIDENCE",
          score: 0,
          insufficiency_reason: "Need >= 3 sources",
        }}
        lastChallenge={{
          dimension: "demand_pain",
          critic_decision: "penalized",
          score_delta: -0.5,
          skeptic_argument: "Counter-evidence in hn: slow workflow complaint disputed.",
          critic_rationale: "Supported by verified KB chunk(s): card_8f21#c2",
        }}
        onDeepScout={onDeepScout}
      />,
    );

    expect(screen.getByTestId("challenge-ruling-banner")).toHaveTextContent(/PENALIZED \(-0\.5\)/i);
    fireEvent.click(screen.getByRole("button", { name: /Run Deep Market Research/i }));
    expect(onDeepScout).toHaveBeenCalledTimes(1);
  });

  it("renders all 7 telemetry chart variants across DashboardOverview, Insights, Compare and switches styled ObsidianSelect dropdowns", () => {
    render(
      <MemoryRouter initialEntries={["/dashboard"]}>
        <DashboardOverview />
      </MemoryRouter>,
    );

    expect(screen.getByText(/Ecosystem Signal Momentum/i)).toBeInTheDocument();
    expect(screen.getByText(/Workspace Viability Readiness/i)).toBeInTheDocument();
    expect(screen.getByText(/Indexed Market Signal Split/i)).toBeInTheDocument();
    expect(screen.getByText(/Monthly Verdict Throughput/i)).toBeInTheDocument();

    const sectorSelect = screen.getByRole("combobox", { name: /Select ecosystem sector/i });
    fireEvent.click(sectorSelect);
    fireEvent.click(screen.getByRole("option", { name: /AIOps/i }));
    expect(screen.getByText(/AIOps: 365 Signals/i)).toBeInTheDocument();

    const onComparePair = vi.fn();
    render(
      <CompareWorkspaceView
        ideasHistory={[
          {
            id: "idea_1",
            title: "Alpha Debugger",
            origin: "validated",
            latest_version: 1,
            verdict: "GO",
            stability: "STABLE",
            score: 79.4,
            created_at: "2026-12-01",
          },
          {
            id: "idea_2",
            title: "Beta Scrubber",
            origin: "validated",
            latest_version: 1,
            verdict: "PIVOT",
            stability: "BORDERLINE",
            score: 64.2,
            created_at: "2026-12-02",
          },
        ]}
        compareA={null}
        compareB={null}
        loadingVersionId={null}
        onInspectVersions={vi.fn()}
        onComparePair={onComparePair}
        onLoadSampleComparison={vi.fn()}
      />,
    );

    expect(screen.getByText(/Score Shift Delta by Dimension/i)).toBeInTheDocument();
    const conceptACombo = screen.getByRole("combobox", { name: /Concept A/i });
    fireEvent.click(conceptACombo);
    fireEvent.click(screen.getByRole("option", { name: /Beta Scrubber/i }));
    const conceptBCombo = screen.getByRole("combobox", { name: /Concept B/i });
    fireEvent.click(conceptBCombo);
    fireEvent.click(screen.getByRole("option", { name: /Alpha Debugger/i }));
    fireEvent.click(screen.getByRole("button", { name: /Compare Selected Ideas/i }));
    expect(onComparePair).toHaveBeenCalledWith("idea_2", "idea_1");
  });

  it("renders pre-flight graphs above node workflow graph on /validate and displays Sonner toasts + breadcrumbs", async () => {
    useAuthStore.getState().setSession({
      access_token: "tok_v1",
      refresh_token: "ref_v1",
      token_type: "bearer",
      expires_in: 900,
      user: { id: "u_toast", email: "builder@greenlight.dev", display_name: "Builder One" },
      profile_version_id: "pv_1",
      profile: {
        user_id: "u_toast",
        profile_version: 2,
        skills: ["Python", "React"],
        hours_per_week: 14,
        weeks_available: 12,
        team_size: 2,
        compute: "laptop",
        goal: "startup",
        interests: ["devtools"],
      },
    });
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        new Response(JSON.stringify({ status: 200, success: true, message: "OK", data: [] }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      ),
    );

    render(
      <MemoryRouter initialEntries={["/validate"]}>
        <App />
      </MemoryRouter>,
    );

    const preflightRadar = await screen.findByText(/Pre-Flight Track Bias vs GO Floor/i);
    const benchmarkDensity = screen.getByText(/Benchmark Evidence Density & Expected Confidence/i);
    const workflowNode = screen.getByRole("button", { name: /Decision & Stress-Test Node 08/i });
    expect(preflightRadar.compareDocumentPosition(workflowNode) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(benchmarkDensity.compareDocumentPosition(workflowNode) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();

    useWorkspaceStore.getState().setStatusMsg("Validation snapshot cached cleanly");
    expect(await screen.findByText(/Validation snapshot cached cleanly/i)).toBeInTheDocument();
  });

  it("normalizes flat M2 version rows cleanly when comparing saved ideas on /compare", async () => {
    useAuthStore.getState().setSession({
      access_token: "tok_cmp",
      refresh_token: "ref_cmp",
      token_type: "bearer",
      expires_in: 900,
      user: { id: "u_cmp", email: "cmp@greenlight.dev", display_name: "Compare QA" },
      profile_version_id: "pv_cmp",
      profile: {
        user_id: "u_cmp",
        profile_version: 2,
        skills: ["Python", "React"],
        hours_per_week: 16,
        weeks_available: 12,
        team_size: 2,
        compute: "laptop",
        goal: "startup",
        interests: ["devtools"],
      },
    });
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/ideas") && !url.includes("/versions")) {
          return new Response(
            JSON.stringify({
              status: 200,
              success: true,
              message: "OK",
              data: [
                {
                  id: "idea_a",
                  title: "Microservice Mapper",
                  origin: "discovered",
                  latest_version: 1,
                  verdict: "GO",
                  stability: "STABLE",
                  score: 74.0,
                  created_at: "2026-12-05",
                },
                {
                  id: "idea_b",
                  title: "Preview Envs",
                  origin: "discovered",
                  latest_version: 1,
                  verdict: "PIVOT",
                  stability: "BORDERLINE",
                  score: 67.0,
                  created_at: "2026-12-05",
                },
              ],
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          );
        }
        if (url.includes("/compare")) {
          return new Response(
            JSON.stringify({
              status: 200,
              success: true,
              message: "Ideas compared",
              data: {
                idea_a: {
                  idea_id: "idea_a",
                  latest: {
                    version_id: "va_1",
                    version_num: 1,
                    verdict: "GO",
                    stability: "STABLE",
                    score: 74.0,
                    confidence: 0.88,
                    dimensions: [
                      { dimension: "demand_pain", score: 4.0, confidence: 0.84, reason: "Strong demand" },
                      { dimension: "competition", score: 4.0, confidence: 0.82, reason: "Open gap" },
                    ],
                  },
                },
                idea_b: {
                  idea_id: "idea_b",
                  latest: {
                    version_id: "vb_1",
                    version_num: 1,
                    verdict: "PIVOT",
                    stability: "BORDERLINE",
                    score: 67.0,
                    confidence: 0.85,
                    dimensions: [
                      { dimension: "demand_pain", score: 3.0, confidence: 0.8, reason: "Moderate demand" },
                      { dimension: "competition", score: 3.0, confidence: 0.8, reason: "Some competition" },
                    ],
                  },
                },
              },
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          );
        }
        return new Response(JSON.stringify({ status: 200, success: true, message: "OK", data: {} }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }),
    );

    render(
      <MemoryRouter initialEntries={["/compare"]}>
        <App />
      </MemoryRouter>,
    );

    const compareBtn = await screen.findByRole("button", { name: /Compare Selected Ideas/i });
    await waitFor(() => expect(compareBtn).toBeEnabled());
    fireEvent.click(compareBtn);
    expect(await screen.findByText(/Comparing "Microservice Mapper" \(74\.0\) vs "Preview Envs" \(67\.0\)/i)).toBeInTheDocument();
    expect(screen.getAllByText(/v1 \(74\.0\)/i).length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText(/-7\.0/i).length).toBeGreaterThanOrEqual(1);
  });

  it("opens ClarificationDialog on pause, closes and reopens via Node 03, shows live toasts on submit, and repeats profile save toasts", async () => {
    useAuthStore.getState().setSession({
      access_token: "tok_clar",
      refresh_token: "ref_clar",
      token_type: "bearer",
      expires_in: 900,
      user: { id: "u_clar", email: "clar@greenlight.dev", display_name: "Clarify Tester" },
      profile_version_id: "pv_clar",
      profile: {
        user_id: "u_clar",
        profile_version: 2,
        skills: ["Python", "React"],
        hours_per_week: 16,
        weeks_available: 12,
        team_size: 2,
        compute: "laptop",
        goal: "startup",
        interests: ["devtools"],
      },
    });

    let rev = 2;
    let resolveAnswer!: (val: Response) => void;
    vi.stubGlobal(
      "fetch",
      vi.fn((input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/validate")) {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                status: 200,
                success: true,
                message: "Validate paused",
                data: {
                  run_id: "run_clar_1",
                  status: "awaiting_clarification",
                  clarifications: [
                    {
                      key: "target_user",
                      question: "Who is the exact target user?",
                      dimension: "demand_pain",
                      rationale: "Needed to evaluate demand fit.",
                    },
                    {
                      key: "estimated_hours",
                      question: "Estimated MVP build hours?",
                      dimension: "feasibility",
                      rationale: "Needed to check bandwidth margin.",
                    },
                  ],
                },
              }),
              { status: 200, headers: { "Content-Type": "application/json" } },
            ),
          );
        }
        if (url.includes("/runs/run_clar_1/answer")) {
          return new Promise<Response>((res) => {
            resolveAnswer = res;
          });
        }
        if (url.includes("/profile") && !url.includes("/ideas")) {
          rev += 1;
          return Promise.resolve(
            new Response(
              JSON.stringify({
                status: 200,
                success: true,
                message: "Profile updated",
                data: {
                  user: { id: "u_clar", email: "clar@greenlight.dev", display_name: "Clarify Tester" },
                  profile_version_id: `pv_${rev}`,
                  profile: {
                    user_id: "u_clar",
                    profile_version: rev,
                    skills: ["Python", "React"],
                    hours_per_week: 16,
                    weeks_available: 12,
                    team_size: 2,
                    compute: "laptop",
                    goal: "startup",
                    interests: ["devtools"],
                  },
                },
              }),
              { status: 200, headers: { "Content-Type": "application/json" } },
            ),
          );
        }
        return Promise.resolve(
          new Response(JSON.stringify({ status: 200, success: true, message: "OK", data: [] }), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }),
    );

    render(
      <MemoryRouter initialEntries={["/profile"]}>
        <App />
      </MemoryRouter>,
    );

    const saveProfileBtn = screen.getByRole("button", { name: /Save Precision Profile/i });
    fireEvent.click(saveProfileBtn);
    expect(await screen.findByText(/Builder calibration saved \(Revision 3\)/i)).toBeInTheDocument();

    fireEvent.click(saveProfileBtn);
    expect(await screen.findByText(/Builder calibration saved \(Revision 4\)/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("link", { name: /Idea Validator/i }));
    fireEvent.change(await screen.findByLabelText(/Product Name or Working Title/i), {
      target: { value: "CS Lab Pytest Helper" },
    });
    fireEvent.change(screen.getByLabelText(/Target Customer/i), { target: { value: "" } });
    fireEvent.change(screen.getByLabelText(/Estimated MVP Build Hours/i), { target: { value: "" } });
    fireEvent.change(screen.getByLabelText(/Problem, Workflow & Differentiation/i), {
      target: { value: "Automated pytest grading assistant for CS lab assignments." },
    });
    fireEvent.click(screen.getByRole("button", { name: /Run Market Validation/i }));

    const clarDialog = await screen.findByRole("dialog", { name: /Quick Scope Clarification/i });
    expect(clarDialog).toBeInTheDocument();

    fireEvent.change(screen.getByPlaceholderText(/Enter target user/i), {
      target: { value: "CS DevOps students" },
    });
    fireEvent.change(screen.getByPlaceholderText(/Enter estimated hours/i), {
      target: { value: "60" },
    });

    // Close dialog via Close button and reopen from Node 03 retaining draft values
    fireEvent.click(screen.getByRole("button", { name: /Close clarification dialog/i }));
    expect(screen.queryByRole("dialog", { name: /Quick Scope Clarification/i })).not.toBeInTheDocument();

    const node3Btn = screen.getByRole("button", { name: /Scope Clarifier Node 03/i });
    fireEvent.click(node3Btn);
    expect(await screen.findByRole("dialog", { name: /Quick Scope Clarification/i })).toBeInTheDocument();
    expect(screen.getByPlaceholderText(/Enter target user/i)).toHaveValue("CS DevOps students");
    expect(screen.getByPlaceholderText(/Enter estimated hours/i)).toHaveValue("60");

    // Submit Save & Continue Validation and verify immediate loading feedback before response arrives
    fireEvent.click(screen.getByRole("button", { name: /Save & Continue Validation/i }));
    expect(await screen.findByText(/Scope Clarification Applied — Resuming Pipeline/i)).toBeInTheDocument();

    resolveAnswer(
      new Response(
        JSON.stringify({
          status: 200,
          success: true,
          message: "Completed",
          data: {
            run_id: "run_clar_1",
            idea_id: "idea_clar_1",
            verdict: { ...MOCK_VERDICT, idea_id: "idea_clar_1", verdict: "GO", score: 76.2 },
            evidence: [],
          },
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );

    expect(await screen.findByText(/Validation complete: GO \(76\.2\)/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Scope Clarifier Node 03/i }));
    const nodeDialog = await screen.findByRole("dialog", { name: /Scope Clarifier/i });
    expect(nodeDialog).toHaveTextContent(/CS DevOps students/i);
    fireEvent.click(screen.getByRole("button", { name: /Reopen Scope Clarification Q&A/i }));
    expect(await screen.findByRole("dialog", { name: /Quick Scope Clarification/i })).toHaveTextContent(/RESOLVED/i);
  });

  it("keeps canonical 6-factor order after Challenge and renders Multi-Factor Lift when 0 single-factor levers reach GO", () => {
    let challengedDim = "";
    let appliedDim = "";
    const shuffledScores = [
      MOCK_VERDICT.scores[1], // competition out of order first
      {
        ...MOCK_VERDICT.scores[0],
        score: 4.0,
        confidence: 0.62,
        reason: "8 source(s) across 2 platform(s) show demand signal (complaints=8, growth=0.044, confidence=0.92).",
      },
      { ...MOCK_VERDICT.scores[1], dimension: "feasibility" as const, score: 2.0 },
      { ...MOCK_VERDICT.scores[0], dimension: "differentiation" as const, score: 4.0 },
      { ...MOCK_VERDICT.scores[1], dimension: "learning" as const, score: 2.0 },
      { ...MOCK_VERDICT.scores[1], dimension: "risk" as const, score: 2.0 },
    ];
    render(
      <VerdictBentoCard
        verdict={{
          ...MOCK_VERDICT,
          score: 52.0,
          verdict: "PIVOT",
          what_would_make_go: [],
          scores: shuffledScores,
        }}
        lastChallenge={{
          dimension: "demand_pain",
          critic_decision: "penalized",
          score_delta: -0.5,
          skeptic_argument: "Counter-evidence found",
          critic_rationale: "Supported by verified KB excerpt",
        }}
        onChallenge={(dim) => {
          challengedDim = dim;
        }}
        onApplyWhatIf={(dim) => {
          appliedDim = dim;
        }}
      />,
    );

    expect(screen.getByText(/Multi-Factor Lift Required/i)).toBeInTheDocument();
    expect(screen.queryByText(/Gate Clearance Required First/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/confidence=0\.92/i)).not.toBeInTheDocument();
    expect(screen.getByText(/62% conf/i)).toBeInTheDocument();

    fireEvent.click(screen.getAllByRole("button", { name: /Challenge/i })[0]);
    expect(challengedDim).toBe("demand_pain");

    fireEvent.click(screen.getByRole("button", { name: /Apply Lift & Compute v2/i }));
    expect(appliedDim).toBe("feasibility");
  });

  it("displays Deep Web Research live evidence inside EvidencePoolPanel and Node 05 inspector", () => {
    const scoutItems = [
      {
        evidence_id: "hn_991",
        card_id: "hn_991",
        source: "hackernews",
        title: "Ask HN: Redacting PII logs before Datadog ingestion",
        quote: "Teams struggle stripping JWTs and emails from noisy reverse proxies.",
        url: "https://news.ycombinator.com/item?id=991",
        retrieved_at: "2026-12-05T12:00:00Z",
      },
      {
        evidence_id: "gh_442",
        card_id: "gh_442",
        source: "github",
        title: "open-telemetry/pii-scrubber-proxy",
        quote: "Zero-egress regex and NER middleware for HTTP log pipelines.",
        url: "https://github.com/open-telemetry/pii-scrubber-proxy",
        retrieved_at: "2026-12-05T12:00:00Z",
      },
    ];

    render(
      <EvidencePoolPanel
        indexedEvidence={[
          {
            evidence_id: "card_kb1#c0",
            card_id: "card_kb1",
            source: "yc_directory",
            quote: "Compliance startups emphasize zero-egress redaction.",
            url: "https://www.ycombinator.com/companies",
            retrieved_at: "2026-12-01",
          },
        ]}
        scoutEvidence={scoutItems}
        scoutCounts={{ hn: 1, github: 1, yc: 0 }}
      />,
    );

    expect(screen.getByText(/Deep Search & Market Evidence Pool/i)).toBeInTheDocument();
    expect(screen.getByText(/\+2 LIVE WEB RESULTS/i)).toBeInTheDocument();
    expect(screen.getByText(/Ask HN: Redacting PII logs before Datadog ingestion/i)).toBeInTheDocument();

    render(
      <AgentWorkflowCanvas
        mode="validate"
        profile={null}
        ideaTitle="Zero-Egress PII Log Scrubber"
        ideaPitch="Streaming reverse proxy that masks PII."
        targetUser="Compliance engineers"
        estHours="85"
        nicheWish="privacy"
        activeRunId="run_scout_1"
        activeVerdict={MOCK_VERDICT}
        validateEvidence={[]}
        scoutEvidence={scoutItems}
        scoutCounts={{ hn: 1, github: 1 }}
        clarifications={[]}
        approvalPrompt={null}
        cacheHit={false}
        sseActive={false}
        sseEvents={["NODE 05 · Deep Scout approved"]}
        discoverList={[]}
        droppedIdeas={[]}
        debateLog={[]}
        runTrace={null}
        opsSummary={null}
        errorMsg=""
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: /Live Web Research Node 05/i }));
    const node5Dialog = screen.getByRole("dialog");
    expect(node5Dialog).toHaveTextContent(/Fetched 2 live HN, GitHub & YC items/i);
    expect(node5Dialog).toHaveTextContent(/open-telemetry\/pii-scrubber-proxy/i);
    expect(node5Dialog).toHaveTextContent(/Open live source/i);
  });
});
