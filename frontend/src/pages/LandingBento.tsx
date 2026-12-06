import { useEffect, useRef, useState } from "react";
import {
  Activity,
  ArrowDown,
  ArrowRight,
  BarChart3,
  CheckCircle2,
  Database,
  FileText,
  Layers,
  Menu,
  Plus,
  ShieldCheck,
  TrendingUp,
  Workflow,
  X,
} from "lucide-react";
import type { GoalType } from "../types/domain";
import { BrandMark } from "../components/brand/BrandMark";

interface LandingBentoProps {
  isAuthenticated: boolean;
  onOpenAuth: (mode?: "login" | "register") => void;
  onProtectedAction: (path: "/dashboard" | "/discover" | "/validate") => void;
}

const GOAL_DEMOS: Record<
  GoalType,
  {
    label: string;
    score: string;
    verdict: "GO" | "PIVOT";
    statusBadge: string;
    note: string;
    delta: string;
    gates: number;
    signals: number;
    hoursPct: number;
  }
> = {
  startup: {
    label: "SaaS Startup",
    score: "68.5",
    verdict: "PIVOT",
    statusBadge: "PIVOT · NARROW ICP",
    note: "Commercial tracks weight Demand Urgency (25%) and Market White Space (20%) highest.",
    delta: "+14%",
    gates: 38,
    signals: 124,
    hoursPct: 24,
  },
  portfolio: {
    label: "Portfolio Launch",
    score: "73.5",
    verdict: "GO",
    statusBadge: "GO · STABLE",
    note: "Builder tracks balance Shippable Scope (25%) with Engineering Depth (20%).",
    delta: "+24%",
    gates: 42,
    signals: 186,
    hoursPct: 32,
  },
  course_project: {
    label: "Sprint MVP",
    score: "77.0",
    verdict: "GO",
    statusBadge: "GO · STABLE",
    note: "Fixed-deadline sprints prioritize Delivery Feasibility (35%) to finish inside 10 weeks.",
    delta: "+31%",
    gates: 46,
    signals: 210,
    hoursPct: 28,
  },
};

const STARS = [
  { top: "6%", left: "12%", delay: "0s", size: 2 },
  { top: "14%", left: "24%", delay: "0.7s", size: 3 },
  { top: "10%", left: "78%", delay: "1.4s", size: 2 },
  { top: "21%", left: "88%", delay: "0.3s", size: 3 },
  { top: "29%", left: "8%", delay: "1.1s", size: 2 },
  { top: "33%", left: "72%", delay: "2.1s", size: 2 },
  { top: "11%", left: "58%", delay: "1.8s", size: 2 },
  { top: "25%", left: "36%", delay: "0.9s", size: 3 },
  { top: "17%", left: "44%", delay: "2.4s", size: 2 },
  { top: "8%", left: "92%", delay: "0.5s", size: 2 },
];

const HANGING_PILLS = [
  { text: "Proof or it's not real", left: "12%", height: 52, rotate: "-2.5deg", delay: "0ms", highlight: false },
  { text: "Scope fits timeline", left: "31%", height: 146, rotate: "2deg", delay: "130ms", highlight: false },
  { text: "All gates verified", left: "50%", height: 224, rotate: "-1.5deg", delay: "250ms", highlight: true },
  { text: "Pivot simulated", left: "69%", height: 134, rotate: "2.2deg", delay: "180ms", highlight: false },
  { text: "Perfect rhythm", left: "88%", height: 58, rotate: "-2deg", delay: "90ms", highlight: false },
];

type FoundationKind = "insights" | "catalog" | "integrations" | "workflows" | "ai";

const FOUNDATION_CARDS: Array<{
  kind: FoundationKind;
  code: string;
  tag: string;
  pill: string;
  title: string;
  desc: string;
  cobalt?: boolean;
  before: { x: number; y: number; rot: number };
  after: { x: number; y: number; rot: number };
}> = [
  {
    kind: "insights",
    code: "01",
    tag: "SIGNALS",
    pill: "Demand Patterns",
    title: "Insights",
    desc: "Identify patterns, cut noise, and validate real demand fast.",
    before: { x: 266, y: 64, rot: -7 },
    after: { x: 120, y: 12, rot: -1 },
  },
  {
    kind: "catalog",
    code: "02",
    tag: "1.5K+ DATA",
    pill: "Indexed Records",
    title: "Catalog",
    desc: "Access 1,500+ grounded launches and relevant excerpts instantly.",
    before: { x: 486, y: 68, rot: 6 },
    after: { x: 642, y: 12, rot: 1 },
  },
  {
    kind: "integrations",
    code: "03",
    tag: "5 SOURCES",
    pill: "Unified Streams",
    title: "Integrations",
    desc: "Bring together the signals you trust and act from one studio.",
    cobalt: true,
    before: { x: 188, y: 204, rot: -5 },
    after: { x: 12, y: 298, rot: 0 },
  },
  {
    kind: "workflows",
    code: "04",
    tag: "14 CHECKS",
    pill: "Stability Rules",
    title: "Workflows",
    desc: "Automate multi-round scoring and keep consistency at scale.",
    before: { x: 381, y: 196, rot: -1.5 },
    after: { x: 381, y: 244, rot: 0 },
  },
  {
    kind: "ai",
    code: "05",
    tag: "VERIFIED",
    pill: "Proof Synthesis",
    title: "AI",
    desc: "Intelligence, citation proof, and gates at the heart of every verdict.",
    before: { x: 572, y: 200, rot: 5 },
    after: { x: 750, y: 298, rot: 0 },
  },
];

/**
 * Repeats the heavy drop & elastic string pull animation EVERY time the user
 * enters the section from either scroll direction (resets cleanly on exit).
 */
function useSectionDropTrigger(ref: React.RefObject<HTMLElement | null>): {
  visible: boolean;
  cycle: number;
} {
  const [state, setState] = useState<{ visible: boolean; cycle: number }>({
    visible: typeof IntersectionObserver === "undefined",
    cycle: 1,
  });

  useEffect(() => {
    if (typeof window === "undefined") return;
    if (typeof IntersectionObserver === "undefined") {
      setState({ visible: true, cycle: 1 });
      return;
    }
    const el = ref.current;
    if (!el) return;

    let wasIntersecting = false;
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) {
            if (!wasIntersecting) {
              wasIntersecting = true;
              setState((prev) => ({ visible: true, cycle: prev.cycle + 1 }));
            }
          } else if (wasIntersecting) {
            wasIntersecting = false;
            setState((prev) => ({ visible: false, cycle: prev.cycle }));
          }
        }
      },
      { threshold: [0, 0.18] },
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, [ref]);

  return state;
}

const FAQ_ITEMS = [
  {
    q: "How does this differ from asking a generic chatbot to validate my idea?",
    a: "Generic chatbots guess without live market proof. Greenlight pulls grounded excerpts across Hacker News, GitHub, Reddit, Y Combinator, and Product Hunt, maps your real schedule bandwidth, enforces citation links on every score, and abstains whenever evidence is insufficient.",
  },
  {
    q: "What happens when an idea gets a PIVOT or Insufficient Evidence verdict?",
    a: "You get concrete next moves: trigger targeted deep web research when signals are sparse, or preview exact score lifts with the Scope Pivot Simulator to test a sharper customer niche as v2.",
  },
  {
    q: "How often is the ecosystem signal catalog refreshed?",
    a: "Indexed ecosystem records across Hacker News, GitHub issues, Y Combinator batches, and Product Hunt launches update continuously, and deep on-demand web scouts run live checks whenever sparse niches need fresher citations.",
  },
  {
    q: "Can I compare versions across iterations?",
    a: "Yes. Every What-If refinement creates a versioned report so you can overlay v1, v2, and competing niches side by side on the 6-factor radar chart.",
  },
  {
    q: "Can I test the full platform immediately without a long onboarding form?",
    a: "Yes. Click Log in in the top navigation bar and choose any of the 1-click Instant Demo Workspaces to explore validation, discovery, and radar comparisons in seconds.",
  },
];

const TRAJECTORY_SNAPSHOTS = [
  {
    title: "Welcome in, Founder",
    lift: "+24% Signal Lift",
    badge: "73.5 · GO",
    dotX: 146,
    dotY: 32,
    bluePath: "M 8 56 C 48 24, 96 62, 146 32 C 194 12, 232 54, 270 18",
    rosePath: "M 8 44 C 54 62, 98 20, 146 46 C 192 68, 230 22, 270 42",
    metrics: [
      { label: "Demand", score: 4.4 },
      { label: "Feasibility", score: 4.6 },
      { label: "White Space", score: 3.9 },
    ],
  },
  {
    title: "Narrowed ICP · v2",
    lift: "+31% Signal Lift",
    badge: "78.2 · GO",
    dotX: 196,
    dotY: 18,
    bluePath: "M 8 52 C 56 38, 112 46, 152 28 C 186 14, 224 28, 270 12",
    rosePath: "M 8 40 C 60 54, 108 32, 154 50 C 202 64, 238 40, 270 48",
    metrics: [
      { label: "Demand", score: 4.7 },
      { label: "Feasibility", score: 4.8 },
      { label: "White Space", score: 4.4 },
    ],
  },
  {
    title: "Verified Sprint · 75h",
    lift: "+38% Signal Lift",
    badge: "81.4 · STABLE",
    dotX: 236,
    dotY: 16,
    bluePath: "M 8 58 C 52 46, 98 34, 152 24 C 198 16, 232 16, 270 10",
    rosePath: "M 8 46 C 58 64, 104 38, 154 54 C 196 68, 234 50, 270 52",
    metrics: [
      { label: "Demand", score: 4.9 },
      { label: "Feasibility", score: 4.5 },
      { label: "White Space", score: 4.8 },
    ],
  },
];

const RESOLUTION_QUEUE = [
  {
    badge: "Verified",
    meta: "v2 Scope",
    badgeCls: "bg-white text-[#080912]",
    text: "Narrowed target buyer to DevOps engineers — feasibility gate passed cleanly.",
  },
  {
    badge: "Stress-Testing",
    meta: "76.4 GO",
    badgeCls: "bg-[#2563eb] text-white border border-[#93c5fd]/45 shadow-[0_0_12px_-3px_rgba(59,130,246,0.6)]",
    text: "Cross-checked 5 live ecosystems and zero duplicate incumbents found.",
  },
  {
    badge: "Evidence Locked",
    meta: "6 Citations",
    badgeCls: "bg-[#10b981]/20 text-[#34d399] border border-[#34d399]/35",
    text: "Anchored demand urgency directly to verified Hacker News & GitHub threads.",
  },
  {
    badge: "Schedule Fit",
    meta: "75h / 120h",
    badgeCls: "bg-white text-[#080912]",
    text: "Confirmed MVP build effort leaves a 45-hour buffer inside your sprint window.",
  },
  {
    badge: "Pivot Applied",
    meta: "+11.2 Lift",
    badgeCls: "bg-[#2563eb] text-white border border-[#93c5fd]/45 shadow-[0_0_12px_-3px_rgba(59,130,246,0.6)]",
    text: "Eliminated broad consumer overlap to push competitive moat above GO floor.",
  },
];

/**
 * Computes continuous 0 -> 1 scroll progress for a section so the Foundation cards
 * start clustered and tilted when entering the viewport (Before screenshot) and smoothly
 * spread apart & level out to 0deg as the user scrolls through (After screenshot).
 */
function useSectionScrollProgress(ref: React.RefObject<HTMLElement | null>): number {
  const [progress, setProgress] = useState(0);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const reduced = window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;
    if (reduced) {
      setProgress(1);
      return;
    }

    let rafId = 0;
    const compute = () => {
      const el = ref.current;
      if (!el) return;
      const rect = el.getBoundingClientRect();
      const vh = window.innerHeight || 900;
      // 0 when section top enters near 85% viewport height; 1 once top reaches 30% viewport height
      const raw = (vh * 0.85 - rect.top) / (vh * 0.55);
      const clamped = Math.max(0, Math.min(1, raw));
      setProgress(clamped);
    };

    const onScroll = () => {
      if (rafId) cancelAnimationFrame(rafId);
      rafId = requestAnimationFrame(compute);
    };

    compute();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll, { passive: true });
    return () => {
      if (rafId) cancelAnimationFrame(rafId);
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
    };
  }, [ref]);

  return progress;
}

function FoundationDualIcon({ kind, cobalt }: { kind: "insights" | "catalog" | "integrations" | "workflows" | "ai"; cobalt?: boolean }) {
  return (
    <div className="relative w-14 h-14 flex items-center justify-center mx-auto">
      {/* Tilted back frosted/cobalt tile */}
      <div
        aria-hidden="true"
        className="absolute w-11 h-11 rounded-2xl transition-transform duration-500 group-hover:rotate-[18deg]"
        style={{
          transform: "translate(5px, -4px) rotate(12deg)",
          background: cobalt
            ? "linear-gradient(135deg, rgba(255,255,255,0.45), rgba(196,204,255,0.22))"
            : "linear-gradient(135deg, rgba(164,174,255,0.85), rgba(88,96,250,0.45))",
        }}
      />
      {/* Front obsidian glossy squircle */}
      <div
        className="relative w-11 h-11 rounded-2xl flex items-center justify-center border shadow-xl"
        style={{
          transform: "translate(-3px, 3px) rotate(-6deg)",
          background: cobalt
            ? "linear-gradient(145deg, #101538, #07091c)"
            : "linear-gradient(145deg, #2d3478, #0f122a)",
          borderColor: "rgba(214,220,255,0.28)",
          color: "#ffffff",
          boxShadow: "0 12px 24px -8px rgba(0,0,0,0.75)",
        }}
      >
        {kind === "insights" && <BarChart3 className="w-5 h-5" aria-hidden="true" />}
        {kind === "catalog" && <FileText className="w-5 h-5" aria-hidden="true" />}
        {kind === "integrations" && <ArrowDown className="w-5 h-5" aria-hidden="true" />}
        {kind === "workflows" && <Workflow className="w-5 h-5" aria-hidden="true" />}
        {kind === "ai" && (
          <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
            <path d="M12 2L14.4 9.6L22 12L14.4 14.4L12 22L9.6 14.4L2 12L9.6 9.6L12 2Z" />
          </svg>
        )}
      </div>
    </div>
  );
}

export function LandingBento({
  isAuthenticated,
  onOpenAuth,
  onProtectedAction,
}: LandingBentoProps) {
  const [goal, setGoal] = useState<GoalType>("portfolio");
  const [openFaq, setOpenFaq] = useState<number | null>(0);
  const [scrolled, setScrolled] = useState(false);
  const [activeNav, setActiveNav] = useState<string>("capabilities");
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [trajIdx, setTrajIdx] = useState(0);
  const [trajPaused, setTrajPaused] = useState(false);
  const [resolutionIdx, setResolutionIdx] = useState(0);
  const uncertaintyRef = useRef<HTMLElement | null>(null);
  const uncertaintyState = useSectionDropTrigger(uncertaintyRef);
  const foundationRef = useRef<HTMLElement | null>(null);
  const scrollP = useSectionScrollProgress(foundationRef);
  const active = GOAL_DEMOS[goal];
  const trajSnapshot = TRAJECTORY_SNAPSHOTS[trajIdx];

  useEffect(() => {
    if (typeof window === "undefined") return;
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches) return;
    if (trajPaused) return;
    const timer = window.setInterval(() => {
      setTrajIdx((i) => (i + 1) % TRAJECTORY_SNAPSHOTS.length);
    }, 3100);
    return () => window.clearInterval(timer);
  }, [trajPaused]);

  useEffect(() => {
    if (typeof window === "undefined") return;
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches) return;
    const timer = window.setTimeout(() => {
      setResolutionIdx((i) => (i + 1) % RESOLUTION_QUEUE.length);
    }, 2500);
    return () => window.clearTimeout(timer);
  }, [resolutionIdx]);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const onScroll = () => {
      setScrolled(window.scrollY > 24);
      const sectionIds = ["capabilities", "engine", "foundation", "faq"];
      for (const id of [...sectionIds].reverse()) {
        const node = document.getElementById(id);
        if (node && node.getBoundingClientRect().top <= 240) {
          setActiveNav(id);
          break;
        }
      }
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  // Scroll interpolation helper: staggered spring overshoot curve per Foundation card
  const getFoundationProgress = (idx: number) => {
    const raw = Math.max(0, Math.min(1, (scrollP - idx * 0.045) / 0.82));
    const c1 = 1.45;
    const c3 = c1 + 1;
    const eased = raw === 0 ? 0 : raw === 1 ? 1 : 1 + c3 * Math.pow(raw - 1, 3) + c1 * Math.pow(raw - 1, 2);
    return { raw, eased };
  };
  const lerp = (start: number, end: number, p = scrollP) => start + (end - start) * p;

  const navLinks = [
    { id: "capabilities", href: "#capabilities", label: "Capabilities" },
    { id: "engine", href: "#engine", label: "Engine" },
    { id: "foundation", href: "#foundation", label: "Foundation" },
    { id: "faq", href: "#faq", label: "FAQ" },
  ];

  return (
    <div className="min-h-screen flex flex-col bg-[#030307] text-[#f4f6ff] relative overflow-x-hidden">
      {/* Flagship Scroll-Reactive Specular Capsule Navbar */}
      <header className="fixed top-4 inset-x-0 z-50 px-4 pointer-events-none">
        <div
          className={`pointer-events-auto max-w-5xl mx-auto rounded-full p-[1px] transition-all duration-300 ${
            scrolled
              ? "bg-gradient-to-r from-[#60a5fa]/50 via-white/25 to-[#2563eb]/50 shadow-[0_18px_50px_-14px_rgba(0,0,0,0.95)]"
              : "bg-gradient-to-r from-white/15 via-white/10 to-[#60a5fa]/28 shadow-[0_12px_36px_-14px_rgba(0,0,0,0.8)]"
          }`}
        >
          <div
            className={`h-12 pl-1.5 pr-2.5 sm:pl-1.5 sm:pr-3.5 rounded-full backdrop-blur-2xl flex items-center justify-between gap-3 transition-colors duration-300 ${
              scrolled ? "bg-[#080a16]/88" : "bg-[#0b0d1b]/68"
            }`}
          >
            <a
              href="#top"
              className="inline-flex items-center gap-2.5 rounded-l-full rounded-r-xl pr-1 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)] group"
            >
              <BrandMark compact size="sm" navCurved />
              <span className="font-extrabold text-sm tracking-tight text-white">Greenlight</span>
              <span className="hidden lg:inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[9px] font-mono font-bold uppercase tracking-wider bg-[#2563eb]/25 border border-[#60a5fa]/45 text-[#bfdbfe]">
                v2.4
              </span>
            </a>

            {/* Segmented Frosted Section Switcher */}
            <nav
              aria-label="Landing Navigation"
              className="hidden md:flex items-center gap-0.5 p-1 rounded-full bg-white/[0.03] border border-white/[0.06] text-xs font-medium"
            >
              {navLinks.map((item) => {
                const isActive = scrolled && activeNav === item.id;
                return (
                  <a
                    key={item.href}
                    href={item.href}
                    onClick={() => setActiveNav(item.id)}
                    className={`relative px-3.5 py-1.5 rounded-full transition-all duration-200 ${
                      isActive
                        ? "text-white bg-[#2563eb]/28 border border-[#60a5fa]/52 shadow-[0_0_14px_-3px_rgba(59,130,246,0.5)]"
                        : "text-[#aeb5d6] border border-transparent hover:text-white hover:bg-white/[0.06]"
                    }`}
                  >
                    {item.label}
                  </a>
                );
              })}
            </nav>

            <div className="flex items-center gap-1.5 sm:gap-2">
              {isAuthenticated ? (
                <button
                  type="button"
                  onClick={() => onProtectedAction("/dashboard")}
                  className="group btn-cobalt-glow h-8 px-4 rounded-full text-xs font-bold inline-flex items-center gap-1.5 cursor-pointer"
                >
                  <span>Open Studio</span>
                  <ArrowRight className="w-3.5 h-3.5 transition-transform duration-200 group-hover:translate-x-0.5" aria-hidden="true" />
                </button>
              ) : (
                <>
                  <button
                    type="button"
                    onClick={() => onOpenAuth("login")}
                    className="h-8 px-3.5 rounded-full text-xs font-semibold text-[#cbd0ee] border border-transparent hover:border-white/[0.1] hover:text-white hover:bg-white/[0.06] active:scale-95 transition-all duration-200 cursor-pointer"
                  >
                    Log in
                  </button>
                  <button
                    type="button"
                    onClick={() => onOpenAuth("register")}
                    className="group btn-cobalt-glow h-8 px-4 rounded-full text-xs font-bold inline-flex items-center gap-1.5 cursor-pointer"
                  >
                    <span>Start Free</span>
                    <ArrowRight className="w-3.5 h-3.5 hidden sm:inline transition-transform duration-200 group-hover:translate-x-0.5" aria-hidden="true" />
                  </button>
                </>
              )}

              <button
                type="button"
                aria-label="Toggle navigation menu"
                aria-expanded={mobileMenuOpen}
                onClick={() => setMobileMenuOpen((v) => !v)}
                className="md:hidden w-8 h-8 rounded-full inline-flex items-center justify-center text-[#cbd0ee] hover:text-white hover:bg-white/[0.08] cursor-pointer"
              >
                {mobileMenuOpen ? <X className="w-4 h-4" /> : <Menu className="w-4 h-4" />}
              </button>
            </div>
          </div>
        </div>

        {/* Mobile Floating Dropdown */}
        {mobileMenuOpen && (
          <div className="pointer-events-auto md:hidden mt-2 max-w-sm mx-auto rounded-2xl p-2 bg-[#0a0c18]/95 backdrop-blur-2xl border border-white/[0.12] shadow-2xl space-y-1 animate-scale-in">
            {navLinks.map((item) => (
              <a
                key={item.href}
                href={item.href}
                onClick={() => setMobileMenuOpen(false)}
                className="block px-3.5 py-2 rounded-xl text-xs font-semibold text-[#cbd0ee] hover:text-white hover:bg-white/[0.06]"
              >
                {item.label}
              </a>
            ))}
          </div>
        )}
      </header>

      <main id="top" className="flex-1">
        {/* Hero Cosmic Section Starting From Top Edge (y=0) with Crisp Diagonal Beam */}
        <section className="relative bg-[#030307] pt-28 sm:pt-32 pb-20 overflow-hidden">
          {/* Deep Starfield Backdrop Radial Ambient Glow */}
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0"
            style={{
              backgroundImage:
                "radial-gradient(ellipse 62% 38% at 50% 62%, rgba(77, 85, 245, 0.24), transparent 72%)",
            }}
          />

          {/* Focused Sharp Diagonal Laser Ray Striking Preview Frame Top-Left Corner */}
          <div
            aria-hidden="true"
            className="animate-hero-beam pointer-events-none absolute -top-36 -left-24 w-[820px] h-[220px] rounded-full blur-[44px]"
            style={{
              background:
                "linear-gradient(90deg, rgba(205, 214, 255, 0.44) 0%, rgba(92, 102, 255, 0.28) 45%, transparent 88%)",
            }}
          />
          <div
            aria-hidden="true"
            className="pointer-events-none absolute -top-24 -left-16 w-[620px] h-[64px] rotate-[-32deg] blur-[18px] opacity-75"
            style={{
              background:
                "linear-gradient(90deg, rgba(235, 240, 255, 0.5) 0%, rgba(124, 134, 255, 0.28) 60%, transparent 100%)",
            }}
          />

          {/* Subtle Twinkling Star Field */}
          <div aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden">
            {STARS.map((s, idx) => (
              <span
                key={idx}
                className="animate-twinkle absolute rounded-full bg-white"
                style={{
                  top: s.top,
                  left: s.left,
                  width: `${s.size}px`,
                  height: `${s.size}px`,
                  animationDelay: s.delay,
                }}
              />
            ))}
          </div>

          <div className="relative max-w-6xl mx-auto px-4 sm:px-6 space-y-14">
            {/* Hero Headline & Dual Glowing Pill CTAs */}
            <div className="max-w-3xl mx-auto text-center space-y-5 animate-fade-up">
              <h1 className="text-4xl sm:text-5xl lg:text-[4rem] font-extrabold tracking-tight leading-[1.06]">
                <span
                  className="bg-clip-text text-transparent"
                  style={{
                    backgroundImage: "linear-gradient(90deg, #9fa6ff 0%, #b4bbff 50%, #ffffff 100%)",
                  }}
                >
                  Validate fast
                </span>{" "}
                <span className="text-white">when</span>
                <br />
                <span className="text-white">ideas arise</span>
              </h1>

              <p className="text-sm sm:text-base text-[#989fbb] max-w-xl mx-auto leading-relaxed">
                Complete market intelligence for startup validation, competitor white space, and feasibility calibration — tailored for builders who ship.
              </p>

              <div className="flex flex-wrap items-center justify-center gap-3.5 pt-2">
                <button
                  type="button"
                  onClick={() => onProtectedAction("/validate")}
                  className="group btn-cobalt-glow h-11 px-7 rounded-full text-xs font-bold inline-flex items-center gap-2 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary-glow)]"
                >
                  <span>{isAuthenticated ? "Validate Your Idea" : "Validate an Idea"}</span>
                  <ArrowRight className="w-3.5 h-3.5 transition-transform duration-200 group-hover:translate-x-0.5" aria-hidden="true" />
                </button>
                <button
                  type="button"
                  onClick={() => onProtectedAction("/discover")}
                  className="group btn-glass-pill h-11 px-7 rounded-full text-xs font-bold inline-flex items-center gap-2 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary-glow)]"
                >
                  <span>Try it free</span>
                </button>
              </div>
            </div>

            {/* Embedded Illuminated Dashboard Window + Subtle Laser Corner Flare */}
            <div className="relative mx-auto max-w-5xl animate-fade-up" style={{ animationDelay: "120ms" }}>
              {/* Soft Corner Impact Flare */}
              <div
                aria-hidden="true"
                className="pointer-events-none absolute -top-5 -left-5 w-28 h-28 rounded-full blur-2xl opacity-45"
                style={{
                  background: "radial-gradient(circle, rgba(200, 210, 255, 0.72) 0%, rgba(77,85,245,0.22) 48%, transparent 72%)",
                }}
              />
              <div
                className="relative rounded-[28px] p-1 border border-[rgba(145,158,255,0.26)] shadow-[0_24px_64px_-28px_rgba(77,85,245,0.28)]"
                style={{
                  background:
                    "linear-gradient(155deg, rgba(164, 174, 255, 0.42) 0%, rgba(28, 32, 68, 0.9) 28%, rgba(8, 9, 16, 1) 100%)",
                }}
              >
                <div className="rounded-[24px] bg-[#0a0b14] p-5 sm:p-7 space-y-6">
                  {/* Mockup Top Bar */}
                  <div className="flex flex-wrap items-center justify-between gap-4 pb-4 border-b border-[var(--border)]">
                    <BrandMark compact size="sm" />
                    <div className="flex flex-wrap items-center gap-1.5 bg-[#06070d] p-1 rounded-full border border-[var(--border)]">
                      {(["startup", "portfolio", "course_project"] as GoalType[]).map((g) => {
                        const selected = goal === g;
                        return (
                          <button
                            key={g}
                            type="button"
                            onClick={() => setGoal(g)}
                            className="px-3.5 py-1.5 rounded-full text-[11px] font-bold capitalize transition cursor-pointer"
                            style={{
                              backgroundColor: selected ? "rgba(77,85,245,0.28)" : "transparent",
                              color: selected ? "#ffffff" : "#8f96b8",
                              border: selected
                                ? "1px solid rgba(124,134,255,0.48)"
                                : "1px solid transparent",
                            }}
                          >
                            {g.replace("_", " ")}
                          </button>
                        );
                      })}
                    </div>
                    <span
                      className="px-3 py-1 rounded-full text-[10px] font-extrabold"
                      style={{
                        backgroundColor:
                          active.verdict === "PIVOT" ? "var(--verdict-pivot-bg)" : "var(--verdict-go-bg)",
                        color: active.verdict === "PIVOT" ? "var(--verdict-pivot)" : "var(--verdict-go)",
                      }}
                    >
                      {active.statusBadge}
                    </span>
                  </div>

                  {/* Mockup Greeting + Utilization Pills + KPIs */}
                  <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-center">
                    <div className="lg:col-span-6 space-y-3">
                      <div className="text-lg sm:text-xl font-bold text-[#9ca2c2]">
                        Welcome in, <span className="text-white">{active.label}</span>
                      </div>
                      <div className="grid grid-cols-4 gap-2 text-[10px] font-semibold">
                        <div className="space-y-1">
                          <div className="text-[#8f96b8]">Demand</div>
                          <div className="h-6 rounded-full bg-[#f43f5e] text-white px-2.5 flex items-center font-mono font-bold">
                            20%
                          </div>
                        </div>
                        <div className="space-y-1">
                          <div className="text-[#8f96b8]">Feasibility</div>
                          <div className="h-6 rounded-full bg-white text-[#0b0c16] px-2.5 flex items-center font-mono font-bold">
                            25%
                          </div>
                        </div>
                        <div className="space-y-1">
                          <div className="text-[#8f96b8]">Moat</div>
                          <div className="h-6 rounded-full bg-[#242742] text-white px-2.5 flex items-center font-mono font-bold">
                            40%
                          </div>
                        </div>
                        <div className="space-y-1">
                          <div className="text-[#8f96b8]">Buffer</div>
                          <div className="h-6 rounded-full hatched-bar border border-[var(--border)] text-[#c9cef0] px-2.5 flex items-center font-mono font-bold">
                            15%
                          </div>
                        </div>
                      </div>
                    </div>

                    <div className="lg:col-span-6 grid grid-cols-3 gap-4">
                      <div className="text-center">
                        <div className="flex items-center justify-center gap-1.5">
                          <span className="px-1.5 py-0.5 rounded-full text-[9px] font-mono font-bold bg-[#10b981]/20 text-[#34d399]">
                            {active.delta}
                          </span>
                          <span className="text-2xl sm:text-3xl font-black font-mono text-white">
                            {active.score}
                          </span>
                        </div>
                        <div className="text-[10px] text-[#8f96b8] mt-1">Viability Index</div>
                      </div>
                      <div className="text-center">
                        <div className="flex items-center justify-center gap-1.5">
                          <span className="px-1.5 py-0.5 rounded-full text-[9px] font-mono font-bold bg-[#2563eb]/28 border border-[#60a5fa]/40 text-[#93c5fd]">
                            4/4
                          </span>
                          <span className="text-2xl sm:text-3xl font-black font-mono text-white">
                            {active.gates}
                          </span>
                        </div>
                        <div className="text-[10px] text-[#8f96b8] mt-1">Signal Matches</div>
                      </div>
                      <div className="text-center">
                        <div className="flex items-center justify-center gap-1.5">
                          <span className="px-1.5 py-0.5 rounded-full text-[9px] font-mono font-bold bg-[#f43f5e]/20 text-[#fb7185]">
                            {active.hoursPct}h
                          </span>
                          <span className="text-2xl sm:text-3xl font-black font-mono text-white">
                            {active.signals}
                          </span>
                        </div>
                        <div className="text-[10px] text-[#8f96b8] mt-1">Weekly Citations</div>
                      </div>
                    </div>
                  </div>

                  {/* Mockup Bottom Bento Trio */}
                  <div className="grid grid-cols-1 md:grid-cols-12 gap-4">
                    <div className="md:col-span-3 rounded-2xl p-4 bg-[#111322] border border-[var(--border)] space-y-2.5">
                      <div className="text-xs font-bold text-white">Summary</div>
                      {[
                        { label: "Grounded Excerpts", count: active.signals, dot: "#6366f1" },
                        { label: "Gates Passed", count: "4 / 4", dot: "#34d399" },
                        { label: "Sensitivity Flips", count: active.verdict === "PIVOT" ? 3 : 0, dot: "#f43f5e" },
                      ].map((row) => (
                        <div
                          key={row.label}
                          className="px-3 py-2 rounded-xl bg-[#090a12] border border-[var(--border)] flex items-center justify-between text-[11px]"
                        >
                          <span className="inline-flex items-center gap-2 text-[#cbd0ee]">
                            <span className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: row.dot }} />
                            {row.label}
                          </span>
                          <span className="font-mono font-bold text-white">{row.count}</span>
                        </div>
                      ))}
                    </div>

                    <div className="md:col-span-6 rounded-2xl p-4 bg-[#111322] border border-[var(--border)] flex flex-col justify-between gap-2 relative overflow-hidden">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-bold text-white">Market Signal Velocity</span>
                        <span className="text-[10px] font-mono text-[#8f96b8]">Live 30-day pulse</span>
                      </div>
                      <div className="relative h-28">
                        <svg viewBox="0 0 420 120" className="w-full h-full overflow-visible" aria-hidden="true">
                          <defs>
                            <linearGradient id="cobaltLine" x1="0" y1="0" x2="1" y2="0">
                              <stop offset="0%" stopColor="#2563eb" />
                              <stop offset="100%" stopColor="#60a5fa" />
                            </linearGradient>
                            <linearGradient id="cobaltAreaFill" x1="0" y1="0" x2="0" y2="1">
                              <stop offset="0%" stopColor="#2563eb" stopOpacity="0.38" />
                              <stop offset="100%" stopColor="#2563eb" stopOpacity="0" />
                            </linearGradient>
                          </defs>
                          <path
                            d="M 10 88 C 70 40, 120 96, 175 56 C 230 16, 285 95, 345 48 C 375 26, 395 45, 410 38 L 410 120 L 10 120 Z"
                            fill="url(#cobaltAreaFill)"
                          />
                          <path
                            d="M 10 88 C 70 40, 120 96, 175 56 C 230 16, 285 95, 345 48 C 375 26, 395 45, 410 38"
                            fill="none"
                            stroke="url(#cobaltLine)"
                            strokeWidth="2.8"
                            strokeLinecap="round"
                          />
                          <path
                            d="M 10 74 C 65 92, 115 32, 175 68 C 235 104, 285 28, 345 70 C 380 94, 398 58, 410 54"
                            fill="none"
                            stroke="#f43f5e"
                            strokeWidth="2.2"
                            strokeLinecap="round"
                            opacity="0.88"
                          />
                          <circle cx="175" cy="56" r="5" fill="#6366f1" stroke="#ffffff" strokeWidth="2" />
                        </svg>
                        {/* Floating Glass Chart Callout (Inspiration Image 1) */}
                        <div className="absolute left-[44%] top-6 px-2.5 py-1.5 rounded-xl bg-[#181b33]/95 border border-[var(--border-strong)] shadow-xl text-[10px] font-mono">
                          <div className="text-[#8f96b8]">Peak Validation</div>
                          <div className="font-extrabold text-white">{active.signals} Citations</div>
                        </div>
                      </div>
                    </div>

                    <div className="md:col-span-3 cobalt-spotlight-card rounded-2xl p-4 flex flex-col justify-between gap-3 text-white">
                      <div>
                        <div className="text-xs font-extrabold">Scope Focus</div>
                        <p className="text-[11px] text-white/85 mt-1 leading-snug">
                          {active.note}
                        </p>
                      </div>
                      <div className="space-y-1.5">
                        <div className="px-3 py-2 rounded-xl bg-white text-[#12152b] text-[11px] font-extrabold flex items-center justify-between transform -rotate-2 shadow-md">
                          <span>Priority ICP</span>
                          <span className="font-mono">v2</span>
                        </div>
                        <div className="px-3 py-2 rounded-xl bg-white/18 border border-white/28 text-white text-[11px] font-bold flex items-center justify-between transform rotate-2">
                          <span>Verified Proof</span>
                          <span className="font-mono">{active.gates}</span>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Monochrome Signal Ecosystem Bar + Floating Filaments Bento (Inspiration Image 2) */}
        <section className="max-w-6xl mx-auto px-4 sm:px-6 py-12 space-y-12">
          <div className="flex flex-wrap items-center justify-center gap-8 sm:gap-14 text-sm font-extrabold tracking-tight text-[#8f95b2]">
            {["Hacker News", "GitHub", "Reddit", "Y Combinator", "Product Hunt"].map((source) => (
              <span key={source} className="inline-flex items-center gap-2 hover:text-white transition">
                <TrendingUp className="w-4 h-4 text-[var(--accent)]" aria-hidden="true" />
                {source}
              </span>
            ))}
          </div>

          <div
            ref={uncertaintyRef as React.RefObject<HTMLDivElement>}
            className="obsidian-card rounded-[28px] px-8 sm:px-12 py-8 lg:py-0 grid grid-cols-1 lg:grid-cols-12 gap-8 items-center relative overflow-hidden"
          >
            <div
              aria-hidden="true"
              className="pointer-events-none absolute right-0 top-0 bottom-0 w-1/2 opacity-45"
              style={{
                background:
                  "radial-gradient(circle at 70% 50%, rgba(77, 85, 245, 0.36), transparent 68%)",
              }}
            />
            <div className="lg:col-span-5 lg:py-14 space-y-4 relative z-10">
              <h2 className="text-3xl sm:text-4xl font-extrabold tracking-tight leading-tight text-white">
                Uncertainty arises every launch
              </h2>
              <p className="text-xs sm:text-sm text-[#989fbb] leading-relaxed">
                Market noise is constant, and generic guesses lead to wasted sprints. With grounded signals and objective gates, ambiguity disappears.
              </p>

              {/* Compact Mobile Pill Grid */}
              <div className="flex flex-wrap gap-2 pt-2 sm:hidden">
                {HANGING_PILLS.map((pill) => (
                  <span
                    key={pill.text}
                    className={`px-3 py-1.5 rounded-xl text-[11px] font-bold border ${
                      pill.highlight
                        ? "bg-[#2563eb] border-[#93c5fd]/70 text-white shadow-[0_0_16px_-4px_rgba(59,130,246,0.65)]"
                        : "bg-[#121527] border-[var(--border)] text-[#dce1ff]"
                    }`}
                  >
                    {pill.text}
                  </span>
                ))}
              </div>
            </div>

            {/* Synchronized Weighted Heavy-Drop + Elastic String Tension Stage (Replays Every Section Visit) */}
            <div className="lg:col-span-7 relative h-[320px] sm:h-[340px] hidden sm:block">
              {HANGING_PILLS.map((pill, idx) => {
                const animKey = `${pill.text}-${uncertaintyState.visible ? uncertaintyState.cycle : "idle"}`;
                return (
                  <div
                    key={animKey}
                    className="absolute top-0 bottom-0 -translate-x-1/2 group"
                    style={{ left: pill.left, zIndex: idx + 1 }}
                  >
                    {/* Ceiling Tension Bracket Pin Flush to Card Top Edge */}
                    <div
                      aria-hidden="true"
                      className="absolute top-0 left-1/2 -translate-x-1/2 w-3 h-1.5 rounded-b-full bg-[#a6b0ff]/80 shadow-[0_0_10px_rgba(166,176,255,0.85)] z-10"
                    />

                    {/* Stretching Neon Filament Locked Vertically to Heavy Tag Drop */}
                    <div
                      aria-hidden="true"
                      className={`mx-auto w-[1.75px] rounded-full ${
                        uncertaintyState.visible ? "animate-string-pull" : "opacity-0 scale-y-0"
                      }`}
                      style={{
                        height: `${pill.height}px`,
                        animationDelay: pill.delay,
                        background:
                          "linear-gradient(180deg, rgba(145,156,255,0.22) 0%, rgba(186,195,255,0.92) 76%, #ffffff 100%)",
                      }}
                    />

                    {/* Coupled Anchor Pin + Suspended Badge Assembly */}
                    <div
                      className="absolute left-1/2 -translate-x-1/2"
                      style={{ top: `${pill.height}px` }}
                    >
                      <div
                        className={`flex flex-col items-center transition-transform duration-300 group-hover:translate-y-2 ${
                          uncertaintyState.visible ? "animate-heavy-drop" : "opacity-0"
                        }`}
                        style={
                          {
                            animationDelay: pill.delay,
                            "--wire-h": `${pill.height}px`,
                            "--tag-rot": pill.rotate,
                          } as React.CSSProperties
                        }
                      >
                        <div
                          className={`w-2.5 h-2.5 rounded-full -mt-1 -mb-1 relative z-10 ${
                            uncertaintyState.visible ? "animate-tension-knot" : ""
                          }`}
                          style={{
                            animationDelay: pill.delay,
                            backgroundColor: "#d8deff",
                          }}
                        />
                        <div
                          className="px-3.5 py-2 rounded-xl text-[11px] font-bold whitespace-nowrap shadow-2xl border select-none"
                          style={{
                            background: pill.highlight
                              ? "linear-gradient(135deg, #434be8 0%, #636bff 100%)"
                              : "rgba(16, 19, 36, 0.96)",
                            borderColor: pill.highlight
                              ? "rgba(210, 216, 255, 0.65)"
                              : "rgba(124, 134, 255, 0.32)",
                            color: "#ffffff",
                          }}
                        >
                          {pill.text}
                        </div>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </section>

        {/* All-In-One Validation Capabilities (Inspiration Image 3 — Angled Dashboard + Chat Bubbles) */}
        <section id="capabilities" className="max-w-6xl mx-auto px-4 sm:px-6 py-16 space-y-12">
          <div className="text-center max-w-2xl mx-auto">
            <h2 className="text-3xl sm:text-5xl font-extrabold tracking-tight text-white">
              All-in-one platform capabilities
            </h2>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
            {/* Row 1 Left: Cobalt Card with Floating Stardust Particles */}
            <div className="lg:col-span-5 cobalt-spotlight-card rounded-3xl p-8 flex flex-col justify-between min-h-[290px] relative overflow-hidden">
              <div aria-hidden="true" className="pointer-events-none absolute inset-0">
                {[
                  { b: "18%", l: "62%", d: "0s" },
                  { b: "28%", l: "74%", d: "0.9s" },
                  { b: "12%", l: "82%", d: "1.5s" },
                  { b: "36%", l: "54%", d: "2.0s" },
                  { b: "22%", l: "42%", d: "0.4s" },
                ].map((dot, idx) => (
                  <span
                    key={idx}
                    className="animate-twinkle absolute w-1.5 h-1.5 rounded-full bg-white/80"
                    style={{ bottom: dot.b, left: dot.l, animationDelay: dot.d }}
                  />
                ))}
              </div>

              <div className="space-y-3 relative z-10 max-w-xs">
                <h3 className="text-2xl sm:text-3xl font-extrabold leading-tight text-white">
                  Your world, simplified in one dashboard.
                </h3>
                <p className="text-xs sm:text-sm text-white/85 leading-relaxed">
                  Gain instant visibility across customer pain, competition, and execution bandwidth with effortless control.
                </p>
              </div>
              <div className="relative z-10 flex items-center gap-2 text-[11px] font-mono font-bold text-white/95 pt-6">
                <ShieldCheck className="w-4 h-4" aria-hidden="true" />
                6-Factor Citation Locked
              </div>
            </div>

            {/* Row 1 Right: Wide Obsidian Card with Animated Trajectory & Live Constraint Calibration */}
            <div
              onMouseEnter={() => setTrajPaused(true)}
              onMouseLeave={() => setTrajPaused(false)}
              className="lg:col-span-7 obsidian-card rounded-3xl p-7 min-h-[300px] relative overflow-hidden group flex flex-col justify-between"
            >
              <div className="flex items-center justify-between gap-2 relative z-10">
                <div>
                  <span className="text-[11px] font-bold uppercase tracking-wider text-[var(--accent)]">
                    Interactive Signal Workspace
                  </span>
                  <h3 className="text-xl font-extrabold text-white mt-0.5">
                    Live viability trajectory &amp; constraint calibration
                  </h3>
                </div>
                <button
                  type="button"
                  onClick={() => onProtectedAction("/validate")}
                  className="btn-cobalt-glow px-4 py-2 rounded-full text-xs font-bold cursor-pointer shrink-0"
                >
                  Open Validator
                </button>
              </div>

              {/* Tilted Miniature Live UI Frame with Cycling Numbers, Bars & Glowing Trajectory */}
              <div className="relative mt-5 h-52">
                <div className="w-[106%] rounded-2xl border border-[rgba(140,152,255,0.28)] bg-[#0c0e1c] p-4 shadow-[0_18px_40px_-20px_rgba(77,85,245,0.26)] transition-transform duration-500 ease-[cubic-bezier(0.22,1,0.36,1)] -rotate-2 translate-y-1.5 group-hover:-rotate-1 group-hover:translate-y-0">
                  <div className="flex items-center justify-between gap-2 text-[11px] text-[#8f96b8] mb-3">
                    <span className="inline-flex items-center gap-2 font-bold text-white">
                      <span className="w-1.5 h-1.5 rounded-full bg-[#34d399] animate-pulse" />
                      {trajSnapshot.title}
                    </span>
                    <div className="flex items-center gap-2">
                      <span className="px-2.5 py-0.5 rounded-full bg-[#10b981]/20 border border-[#34d399]/30 text-[#34d399] font-mono font-bold transition-all duration-500">
                        {trajSnapshot.lift}
                      </span>
                      <div className="hidden sm:flex items-center gap-1">
                        {TRAJECTORY_SNAPSHOTS.map((snap, sIdx) => (
                          <button
                            key={snap.title}
                            type="button"
                            aria-label={`Preview trajectory preset ${sIdx + 1}`}
                            onClick={() => setTrajIdx(sIdx)}
                            className={`h-1.5 rounded-full transition-all duration-300 cursor-pointer ${
                              trajIdx === sIdx ? "w-4 bg-[#60a5fa] shadow-[0_0_8px_#60a5fa]" : "w-1.5 bg-white/20 hover:bg-white/40"
                            }`}
                          />
                        ))}
                      </div>
                    </div>
                  </div>

                  <div className="grid grid-cols-12 gap-3 items-stretch">
                    {/* Left 3 Animated Metric Calibration Bars */}
                    <div className="col-span-5 space-y-1.5 text-[10px]">
                      {trajSnapshot.metrics.map((m) => (
                        <div
                          key={m.label}
                          className="px-2.5 py-1.5 rounded-xl bg-[#070811] border border-[var(--border)] space-y-1"
                        >
                          <div className="flex items-center justify-between">
                            <span className="text-[#cbd0ee] font-semibold">{m.label}</span>
                            <span className="font-mono font-extrabold text-white tabular-nums">
                              {m.score.toFixed(1)}
                            </span>
                          </div>
                          <div className="h-1 rounded-full bg-[#161933] overflow-hidden">
                            <div
                              className="h-full rounded-full transition-all duration-700 ease-out"
                              style={{
                                width: `${Math.round((m.score / 5) * 100)}%`,
                                background: "linear-gradient(90deg, #2563eb, #60a5fa)",
                              }}
                            />
                          </div>
                        </div>
                      ))}
                    </div>

                    {/* Right Live Trajectory SVG Chart with Traveling Beacon & Morphing Curve */}
                    <div className="col-span-7 relative rounded-xl bg-[#070811] border border-[var(--border)] p-2.5 overflow-hidden flex items-center">
                      <span
                        className="absolute top-2 right-2.5 px-2 py-0.5 rounded-lg bg-[#141730]/95 border border-[var(--border-strong)] font-mono text-[9.5px] font-extrabold text-[#cbd0ee] transition-all duration-500"
                      >
                        {trajSnapshot.badge}
                      </span>
                      <svg viewBox="0 0 280 75" className="w-full h-24 overflow-visible" aria-hidden="true">
                        <line x1="8" y1="20" x2="270" y2="20" stroke="rgba(124,134,255,0.08)" strokeDasharray="3 4" />
                        <line x1="8" y1="44" x2="270" y2="44" stroke="rgba(124,134,255,0.08)" strokeDasharray="3 4" />
                        <path
                          d={trajSnapshot.bluePath}
                          fill="none"
                          stroke="#6366f1"
                          strokeWidth="2.4"
                          strokeLinecap="round"
                          style={{ transition: "d 700ms cubic-bezier(0.22,1,0.36,1)" }}
                        />
                        <path
                          d={trajSnapshot.bluePath}
                          fill="none"
                          stroke="#a5b4fc"
                          strokeWidth="2"
                          strokeLinecap="round"
                          className="pipeline-beam-flowing opacity-70"
                          style={{ transition: "d 700ms cubic-bezier(0.22,1,0.36,1)" }}
                        />
                        <path
                          d={trajSnapshot.rosePath}
                          fill="none"
                          stroke="#f43f5e"
                          strokeWidth="1.9"
                          strokeLinecap="round"
                          opacity="0.82"
                          style={{ transition: "d 700ms cubic-bezier(0.22,1,0.36,1)" }}
                        />
                        <circle
                          cx={trajSnapshot.dotX}
                          cy={trajSnapshot.dotY}
                          r="7"
                          fill="rgba(129,140,248,0.45)"
                          className="animate-radar-beacon"
                          style={{ transition: "all 700ms cubic-bezier(0.22,1,0.36,1)" }}
                        />
                        <circle
                          cx={trajSnapshot.dotX}
                          cy={trajSnapshot.dotY}
                          r="4"
                          fill="#ffffff"
                          stroke="#6366f1"
                          strokeWidth="2"
                          style={{ transition: "all 700ms cubic-bezier(0.22,1,0.36,1)" }}
                        />
                      </svg>
                    </div>
                  </div>
                </div>
              </div>
            </div>

            {/* Row 2 Left: Quick Issue Resolution — Continuous Auto-Rotating 5-Option Stack + Manual Dots */}
            <div className="lg:col-span-7 obsidian-card rounded-3xl p-7 grid grid-cols-1 sm:grid-cols-12 gap-6 items-center overflow-hidden">
              <div className="sm:col-span-5 space-y-3">
                <h3 className="text-2xl font-extrabold leading-tight text-white">
                  Quick issue resolution
                </h3>
                <p className="text-xs text-[#989fbb] leading-relaxed">
                  See exactly which claim weakens your score and verify scope fixes automatically across versions.
                </p>
                <div className="flex items-center gap-1.5 pt-1">
                  {RESOLUTION_QUEUE.map((item, rIdx) => (
                    <button
                      key={item.badge}
                      type="button"
                      aria-label={`Show resolution item ${rIdx + 1}: ${item.badge}`}
                      onClick={() => setResolutionIdx(rIdx)}
                      className={`h-1.5 rounded-full transition-all duration-300 cursor-pointer ${
                        resolutionIdx === rIdx
                          ? "w-5 bg-[#60a5fa] shadow-[0_0_8px_#60a5fa]"
                          : "w-1.5 bg-white/20 hover:bg-white/40"
                      }`}
                    />
                  ))}
                </div>
              </div>

              <div
                className="sm:col-span-7 relative h-[206px] overflow-hidden"
                style={{
                  maskImage:
                    "linear-gradient(180deg, transparent 0%, #000 7%, #000 90%, transparent 100%)",
                  WebkitMaskImage:
                    "linear-gradient(180deg, transparent 0%, #000 7%, #000 90%, transparent 100%)",
                }}
              >
                {RESOLUTION_QUEUE.map((item, idx) => {
                  const total = RESOLUTION_QUEUE.length;
                  const rel = (idx - resolutionIdx + total) % total;
                  const isResetWrap = rel === 3;
                  let transform = "translate3d(8px, 198px, 0) scale(0.95)";
                  let opacity = 0;
                  let zIndex = 5;

                  if (rel === 0) {
                    transform = "translate3d(0px, 4px, 0) scale(1)";
                    opacity = 1;
                    zIndex = 20;
                  } else if (rel === 1) {
                    transform = "translate3d(8px, 104px, 0) scale(1)";
                    opacity = 1;
                    zIndex = 20;
                  } else if (rel === 4) {
                    transform = "translate3d(0px, -96px, 0) scale(0.96)";
                    opacity = 0;
                    zIndex = 10;
                  } else if (rel === 2) {
                    transform = "translate3d(8px, 204px, 0) scale(0.95)";
                    opacity = 0;
                    zIndex = 10;
                  }

                  return (
                    <div
                      key={item.badge}
                      data-resolution-slot={rel === 0 ? "top" : rel === 1 ? "bottom" : "hidden"}
                      aria-hidden={rel !== 0 && rel !== 1}
                      className="absolute top-0 left-0 right-2.5 rounded-2xl p-3.5 bg-[#080912] border space-y-1.5 select-none"
                      style={{
                        borderColor:
                          rel === 1 ? "var(--border-strong)" : "var(--border)",
                        opacity,
                        transform,
                        zIndex,
                        pointerEvents: rel === 0 || rel === 1 ? "auto" : "none",
                        transitionProperty: isResetWrap ? "none" : "transform, opacity, border-color",
                        transitionDuration: isResetWrap ? "0ms" : "750ms",
                        transitionTimingFunction: "cubic-bezier(0.22, 1, 0.36, 1)",
                      }}
                    >
                      <div className="flex items-center justify-between text-[11px]">
                        <span
                          className={`px-2.5 py-0.5 rounded-full font-extrabold ${item.badgeCls}`}
                        >
                          {item.badge}
                        </span>
                        <span
                          className={`font-mono font-semibold ${
                            item.meta.includes("GO") || item.meta.includes("Lift")
                              ? "text-[var(--verdict-go)]"
                              : "text-[#8f96b8]"
                          }`}
                        >
                          {item.meta}
                        </span>
                      </div>
                      <p className="text-[11px] text-[#cbd0ee] line-clamp-2 leading-snug">
                        {item.text}
                      </p>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Row 2 Right: Autonomous Adversarial Card */}
            <div className="lg:col-span-5 obsidian-card rounded-3xl p-7 flex flex-col justify-between gap-5">
              <div className="space-y-2.5">
                <h3 className="text-2xl font-extrabold text-white leading-tight">
                  Adversarial analysts test every claim — automatically.
                </h3>
                <p className="text-xs text-[#989fbb] leading-relaxed">
                  Detects weak evidence, surfaces hidden competitors, and proposes exact point-lifting pivots.
                </p>
              </div>
              <div>
                <button
                  type="button"
                  onClick={() => onProtectedAction("/discover")}
                  className="btn-cobalt-glow px-6 py-2.5 rounded-full text-xs font-bold cursor-pointer"
                >
                  Discover
                </button>
              </div>
            </div>
          </div>
        </section>

        {/* Unified Validation Engine — EXACT Image 4 AI Connection Circuit & Animated Radiating PCB Traces */}
        <section id="engine" className="max-w-6xl mx-auto px-4 sm:px-6 py-20 space-y-12">
          <div className="text-center max-w-2xl mx-auto space-y-3">
            <h2 className="text-3xl sm:text-5xl font-extrabold tracking-tight text-white">
              Unified validation platform
            </h2>
            <p className="text-xs sm:text-sm text-[#989fbb] leading-relaxed">
              From raw idea brief to citation-locked decision, equip your team to validate fast, eliminate blind spots, and keep every launch grounded.
            </p>
          </div>

          <div className="relative rounded-[32px] p-6 sm:p-10 bg-[#05060c] border border-[var(--border)] overflow-hidden">
            {/* Soft radial indigo wash centered behind AI Core */}
            <div
              aria-hidden="true"
              className="pointer-events-none absolute right-0 top-1/2 -translate-y-1/2 w-[480px] h-[480px] rounded-full blur-3xl opacity-20"
              style={{
                background: "radial-gradient(circle, rgba(77, 85, 245, 0.36), transparent 68%)",
              }}
            />

            <div className="grid grid-cols-1 lg:grid-cols-12 items-center gap-6 relative z-10">
              {/* Left 2x2 Connected Modules */}
              <div className="lg:col-span-6 space-y-5">
                {/* Top Row Pair */}
                <div className="grid grid-cols-1 sm:grid-cols-11 items-center gap-2">
                  <div className="sm:col-span-5 obsidian-card rounded-2xl p-4 space-y-1">
                    <div className="text-sm font-extrabold text-white">Signal Intake</div>
                    <p className="text-[11px] text-[#8f96b8] leading-relaxed">
                      Pull real complaints &amp; launches across 5 sources
                    </p>
                  </div>
                  <div className="hidden sm:flex sm:col-span-1 items-center justify-center">
                    <div className="w-full h-2.5 bg-gradient-to-r from-[#222645] via-[#6366f1] to-[#222645] opacity-75 rounded-full" />
                  </div>
                  <div className="sm:col-span-5 obsidian-card rounded-2xl p-4 space-y-1">
                    <div className="text-sm font-extrabold text-white">Constraint Fit</div>
                    <p className="text-[11px] text-[#8f96b8] leading-relaxed">
                      Calibrate hours, skills &amp; team horizon
                    </p>
                  </div>
                </div>

                {/* Bottom Row Pair */}
                <div className="grid grid-cols-1 sm:grid-cols-11 items-center gap-2">
                  <div className="sm:col-span-5 obsidian-card rounded-2xl p-4 space-y-1">
                    <div className="text-sm font-extrabold text-white">Bull vs. Bear</div>
                    <p className="text-[11px] text-[#8f96b8] leading-relaxed">
                      Adversarial rounds prune fragile claims
                    </p>
                  </div>
                  <div className="hidden sm:flex sm:col-span-1 items-center justify-center">
                    <div className="w-full h-2.5 bg-gradient-to-r from-[#222645] via-[#6366f1] to-[#222645] opacity-75 rounded-full" />
                  </div>
                  <div className="sm:col-span-5 obsidian-card rounded-2xl p-4 space-y-1">
                    <div className="text-sm font-extrabold text-white">Viability Gates</div>
                    <p className="text-[11px] text-[#8f96b8] leading-relaxed">
                      Verify proof &amp; 14-point stability checks
                    </p>
                  </div>
                </div>
              </div>

              {/* Right Half: Dual Curved Conduit -> Radiant Cobalt AI Chip -> Animated Radiating PCB Traces */}
              <div className="lg:col-span-6 relative h-[300px] sm:h-[340px] flex items-center justify-center">
                <svg
                  viewBox="0 0 560 340"
                  className="w-full h-full overflow-visible"
                  aria-hidden="true"
                >
                  <defs>
                    <filter id="aiTraceGlow" x="-30%" y="-30%" width="160%" height="160%">
                      <feGaussianBlur stdDeviation="3" result="blur" />
                      <feMerge>
                        <feMergeNode in="blur" />
                        <feMergeNode in="SourceGraphic" />
                      </feMerge>
                    </filter>
                  </defs>

                  {/* Left Dual Input Conduits Merging Smoothly Into Center Trunk */}
                  <path
                    d="M 0 112 L 58 112 Q 86 112 86 144 L 86 170 L 210 170"
                    fill="none"
                    stroke="rgba(116,126,255,0.22)"
                    strokeWidth="12"
                    strokeLinecap="round"
                  />
                  <path
                    d="M 0 228 L 58 228 Q 86 228 86 196 L 86 170 L 210 170"
                    fill="none"
                    stroke="rgba(116,126,255,0.22)"
                    strokeWidth="12"
                    strokeLinecap="round"
                  />
                  <path
                    d="M 0 112 L 58 112 Q 86 112 86 144 L 86 170 L 210 170"
                    fill="none"
                    stroke="#60a5fa"
                    strokeWidth="2.5"
                    className="pipeline-beam-flowing"
                    filter="url(#aiTraceGlow)"
                  />
                  <path
                    d="M 0 228 L 58 228 Q 86 228 86 196 L 86 170 L 210 170"
                    fill="none"
                    stroke="#3b82f6"
                    strokeWidth="2.5"
                    className="pipeline-beam-flowing"
                    filter="url(#aiTraceGlow)"
                  />

                  {/* Top & Bottom PCB Circuit Tendrils Radiating Outward */}
                  {[
                    { d: "M 265 92 L 265 44 L 245 24", cx: 245, cy: 24, delay: "0s" },
                    { d: "M 290 92 L 290 36 L 312 16", cx: 312, cy: 16, delay: "0.6s" },
                    { d: "M 320 92 L 320 56 L 352 30", cx: 352, cy: 30, delay: "1.2s" },
                    { d: "M 265 248 L 265 294 L 246 314", cx: 246, cy: 314, delay: "0.4s" },
                    { d: "M 294 248 L 294 302 L 318 324", cx: 318, cy: 324, delay: "1.0s" },
                    { d: "M 324 248 L 324 282 L 356 306", cx: 356, cy: 306, delay: "1.6s" },
                    // Right Side Radiating PCB Branches
                    { d: "M 366 130 L 420 130 L 448 102 L 492 102", cx: 492, cy: 102, delay: "0.2s" },
                    { d: "M 366 146 L 446 146 L 472 130 L 520 130", cx: 520, cy: 130, delay: "0.8s" },
                    { d: "M 366 168 L 538 168", cx: 538, cy: 168, delay: "0.1s" },
                    { d: "M 366 188 L 442 188 L 470 206 L 522 206", cx: 522, cy: 206, delay: "1.1s" },
                    { d: "M 366 208 L 418 208 L 448 238 L 486 238", cx: 486, cy: 238, delay: "1.5s" },
                  ].map((trace, i) => (
                    <g key={i}>
                      <path
                        d={trace.d}
                        fill="none"
                        stroke="rgba(124,134,255,0.22)"
                        strokeWidth="1.6"
                      />
                      <path
                        d={trace.d}
                        fill="none"
                        stroke="#9ba4ff"
                        strokeWidth="1.8"
                        className="circuit-trace-animated"
                        style={{ animationDelay: trace.delay }}
                        filter="url(#aiTraceGlow)"
                      />
                      <circle
                        cx={trace.cx}
                        cy={trace.cy}
                        r="3"
                        fill="#60a5fa"
                        opacity="0.9"
                      />
                    </g>
                  ))}
                </svg>

                {/* Radiant Central Cobalt AI Processor Chip */}
                <div
                  className="animate-core-aura absolute left-1/2 -translate-x-[36%] w-36 h-36 sm:w-40 sm:h-40 rounded-[30px] cobalt-spotlight-card flex flex-col items-center justify-center text-white select-none overflow-hidden"
                >
                  <span className="animate-twinkle absolute bottom-4 left-5 w-1.5 h-1.5 rounded-full bg-white/80" />
                  <span
                    className="animate-twinkle absolute bottom-6 left-9 w-1 h-1 rounded-full bg-white/70"
                    style={{ animationDelay: "0.9s" }}
                  />
                  <span
                    className="animate-twinkle absolute top-5 right-6 w-1 h-1 rounded-full bg-white/75"
                    style={{ animationDelay: "1.4s" }}
                  />
                  <span className="text-4xl font-black tracking-tight">AI</span>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Built On A Solid Foundation — Spacious Architectural 5-Card Constellation */}
        <section
          ref={foundationRef}
          id="foundation"
          className="max-w-6xl mx-auto px-4 sm:px-6 py-24 space-y-12 overflow-visible"
        >
          <div className="text-center max-w-xl mx-auto space-y-3">
            <span className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-[10px] font-mono font-bold uppercase tracking-widest bg-[#2563eb]/20 border border-[#60a5fa]/45 text-[#bfdbfe] shadow-[0_0_14px_-4px_rgba(59,130,246,0.45)]">
              <span className="w-1.5 h-1.5 rounded-full bg-[#60a5fa] shadow-[0_0_6px_#60a5fa]" />
              Core Architecture
            </span>
            <h2 className="text-3xl sm:text-5xl font-extrabold tracking-tight text-white">
              Built on a solid foundation
            </h2>
            <p className="text-xs sm:text-sm text-[#989fbb] leading-relaxed">
              Five synchronized intelligence pillars that expand cleanly into every market validation run.
            </p>
          </div>

          {/* Desktop Precision 980x548 Wide Constellation Stage */}
          <div className="hidden lg:block relative mx-auto w-[980px] h-[548px] scale-[0.92] xl:scale-100 origin-top">
            {/* Scroll-Linked Geometric Constellation Lines + Flowing Light Packets */}
            <svg
              viewBox="0 0 980 548"
              aria-hidden="true"
              className="pointer-events-none absolute inset-0 w-full h-full transition-opacity duration-500"
              style={{ opacity: 0.14 + scrollP * 0.65 }}
            >
              <circle
                cx="490"
                cy="312"
                r={112 + scrollP * 116}
                fill="none"
                stroke="rgba(129, 140, 248, 0.16)"
                strokeWidth="1"
                strokeDasharray="6 8"
              />
              <circle
                cx="490"
                cy="353"
                r={46 + scrollP * 42}
                fill="none"
                stroke="rgba(129, 140, 248, 0.2)"
                strokeWidth="1"
              />
              {[
                "M 490 353 L 229 121",
                "M 490 353 L 751 121",
                "M 490 353 L 121 407",
                "M 490 353 L 859 407",
              ].map((d) => (
                <g key={d}>
                  <path
                    d={d}
                    fill="none"
                    stroke="rgba(129, 140, 248, 0.2)"
                    strokeWidth="1.25"
                    strokeDasharray="4 6"
                  />
                  <path
                    d={d}
                    fill="none"
                    stroke="rgba(165, 180, 252, 0.65)"
                    strokeWidth="1.6"
                    className="pipeline-beam-flowing"
                  />
                </g>
              ))}
              {[
                { cx: 229, cy: 121 },
                { cx: 751, cy: 121 },
                { cx: 121, cy: 407 },
                { cx: 859, cy: 407 },
                { cx: 490, cy: 353 },
              ].map((pt, pIdx) => (
                <circle
                  key={pIdx}
                  cx={pt.cx}
                  cy={pt.cy}
                  r="4"
                  fill="#60a5fa"
                  opacity={scrollP > 0.45 ? 0.75 : 0.2}
                />
              ))}
            </svg>

            {FOUNDATION_CARDS.map((card, idx) => {
              const { raw, eased } = getFoundationProgress(idx);
              const x = lerp(card.before.x, card.after.x, eased);
              const y = lerp(card.before.y, card.after.y, eased);
              const rot = lerp(card.before.rot, card.after.rot, eased);
              const scale = lerp(0.9, 1, eased);
              return (
                <div
                  key={card.title}
                  className={`group absolute w-[218px] h-[218px] rounded-[26px] p-4 flex flex-col justify-between text-center will-change-transform transition-[transform,opacity,box-shadow,border-color] duration-500 ease-[cubic-bezier(0.22,1,0.36,1)] hover:z-30 overflow-hidden ${
                    card.cobalt
                      ? "cobalt-spotlight-card"
                      : "obsidian-card hover:border-[rgba(96,165,250,0.58)]"
                  }`}
                  style={{
                    left: 0,
                    top: 0,
                    zIndex: idx + 1,
                    opacity: 0.8 + raw * 0.2,
                    transform: `translate3d(${x}px, ${y}px, 0) rotate(${rot}deg) scale(${scale})`,
                    backgroundImage: card.cobalt
                      ? undefined
                      : "radial-gradient(circle at 50% 0%, rgba(59,130,246,0.16), transparent 64%), linear-gradient(180deg, rgba(19, 21, 39, 0.94) 0%, rgba(8, 9, 17, 0.99) 100%)",
                  }}
                >
                  {/* Top Bevel Specular Crest */}
                  <span
                    aria-hidden="true"
                    className={`pointer-events-none absolute top-0 left-6 right-6 h-[1.5px] rounded-full bg-gradient-to-r from-transparent ${
                      card.cobalt ? "via-white/60" : "via-[#60a5fa]/65"
                    } to-transparent`}
                  />

                  {/* Subtle Hover Surface Sheen */}
                  <span
                    aria-hidden="true"
                    className="pointer-events-none absolute inset-0 -translate-x-full group-hover:translate-x-full transition-transform duration-700 bg-gradient-to-r from-transparent via-white/[0.06] to-transparent"
                  />

                  <div
                    className="animate-foundation-float flex flex-col justify-between h-full"
                    style={{ animationDelay: `${idx * 420}ms` }}
                  >
                    {/* Top Corner Metadata Header */}
                    <div className="relative z-10 flex items-center justify-between text-[9px] font-mono">
                      <span
                        className={`font-bold ${
                          card.cobalt ? "text-white/75" : "text-[#7a82a8]"
                        }`}
                      >
                        {card.code}
                      </span>
                      <span
                        className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full font-bold border ${
                          card.cobalt
                            ? "bg-white/15 border-white/25 text-white"
                            : "bg-[#0a0c18] border-[var(--border)] text-[#aeb5d6]"
                        }`}
                      >
                        <span
                          className={`w-1 h-1 rounded-full ${
                            card.cobalt ? "bg-[#a7f3d0]" : "bg-[#60a5fa]"
                          }`}
                        />
                        {card.tag}
                      </span>
                    </div>

                    {/* Center Decorated Medallion + Copy */}
                    <div className="relative z-10 space-y-2 my-auto">
                      <div className="transition-transform duration-300 group-hover:scale-105 group-hover:-translate-y-0.5">
                        <FoundationDualIcon kind={card.kind} cobalt={card.cobalt} />
                      </div>
                      <div className="space-y-1">
                        <h3 className="text-sm font-extrabold text-white tracking-tight">
                          {card.title}
                        </h3>
                        <p
                          className={`text-[10.5px] leading-snug line-clamp-2 ${
                            card.cobalt ? "text-white/85" : "text-[#989fbb]"
                          }`}
                        >
                          {card.desc}
                        </p>
                      </div>
                    </div>

                    {/* Bottom Capability Tag */}
                    <div
                      className={`relative z-10 pt-1.5 border-t text-[9.5px] font-semibold ${
                        card.cobalt
                          ? "border-white/20 text-white/90"
                          : "border-white/[0.07] text-[#60a5fa]"
                      }`}
                    >
                      {card.pill}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>

          {/* Responsive Decorated Grid Fallback (< lg) */}
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-5 lg:hidden">
            {FOUNDATION_CARDS.map((card) => (
              <div
                key={card.title}
                className={`group relative rounded-[26px] p-5 aspect-square max-w-[260px] mx-auto w-full flex flex-col justify-between text-center overflow-hidden ${
                  card.cobalt ? "cobalt-spotlight-card" : "obsidian-card"
                }`}
              >
                <div className="flex items-center justify-between text-[9px] font-mono">
                  <span className={card.cobalt ? "text-white/75" : "text-[#7a82a8]"}>
                    {card.code}
                  </span>
                  <span
                    className={`px-2 py-0.5 rounded-full font-bold border ${
                      card.cobalt
                        ? "bg-white/15 border-white/25 text-white"
                        : "bg-[#0a0c18] border-[var(--border)] text-[#aeb5d6]"
                    }`}
                  >
                    {card.tag}
                  </span>
                </div>
                <div className="space-y-2.5 my-auto">
                  <FoundationDualIcon kind={card.kind} cobalt={card.cobalt} />
                  <div className="space-y-1">
                    <h3 className="text-sm font-extrabold text-white">{card.title}</h3>
                    <p
                      className={`text-[11px] leading-relaxed ${
                        card.cobalt ? "text-white/85" : "text-[#989fbb]"
                      }`}
                    >
                      {card.desc}
                    </p>
                  </div>
                </div>
                <div
                  className={`pt-2 border-t text-[10px] font-semibold ${
                    card.cobalt
                      ? "border-white/20 text-white/90"
                      : "border-white/[0.07] text-[#60a5fa]"
                  }`}
                >
                  {card.pill}
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* Editorial 12-Col Architectural FAQ Studio */}
        <section id="faq" className="max-w-6xl mx-auto px-4 sm:px-6 py-24 relative">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute -top-10 left-1/2 -translate-x-1/2 w-[520px] h-[220px] rounded-full blur-[90px] opacity-25"
            style={{ background: "radial-gradient(circle, rgba(37,99,235,0.6), transparent 70%)" }}
          />

          <div className="relative grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-12 items-start">
            {/* Left 5-Col Sticky Studio Guide */}
            <div className="lg:col-span-5 lg:sticky lg:top-24 space-y-6">
              <div className="space-y-3">
                <span className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-[10px] font-mono font-bold uppercase tracking-widest bg-[#2563eb]/20 border border-[#60a5fa]/45 text-[#bfdbfe]">
                  <span className="w-1.5 h-1.5 rounded-full bg-[#60a5fa]" />
                  Answers &amp; Architecture
                </span>
                <h2 className="text-3xl sm:text-4xl font-extrabold tracking-tight leading-tight text-white">
                  Frequently Asked Questions
                </h2>
                <p className="text-xs sm:text-sm text-[#989fbb] leading-relaxed">
                  Clear answers on live multi-source evidence retrieval, feasibility gates, and versioned what-if simulations.
                </p>
              </div>

              <div className="obsidian-card rounded-3xl p-6 space-y-4">
                <div className="text-xs font-extrabold uppercase tracking-wider text-[#cbd0ee]">
                  Engine Guarantees
                </div>
                <div className="space-y-3 text-xs">
                  {[
                    {
                      title: "Citation-Locked Verdicts",
                      sub: "Every factor cites retrieved HN, GitHub, Reddit, YC & Product Hunt excerpts.",
                    },
                    {
                      title: "Honest Abstention",
                      sub: "Refuses to guess GO/NO-GO when independent cross-source proof is thin.",
                    },
                    {
                      title: "Schedule-Aware Scoring",
                      sub: "Benchmarks build complexity directly against your hours, team size & timeline.",
                    },
                  ].map((item) => (
                    <div key={item.title} className="flex items-start gap-2.5">
                      <CheckCircle2
                        className="w-4 h-4 text-[var(--verdict-go)] shrink-0 mt-0.5"
                        aria-hidden="true"
                      />
                      <div>
                        <div className="font-bold text-white">{item.title}</div>
                        <div className="text-[11px] text-[#8f96b8] leading-snug mt-0.5">
                          {item.sub}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
                <button
                  type="button"
                  onClick={() => onOpenAuth("login")}
                  className="btn-glass-pill w-full h-10 rounded-xl text-xs font-bold inline-flex items-center justify-center gap-2 cursor-pointer"
                >
                  Launch Instant Demo
                  <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                </button>
              </div>
            </div>

            {/* Right 7-Col Smooth Animated Obsidian Accordions */}
            <div className="lg:col-span-7 space-y-3.5">
              {FAQ_ITEMS.map((item, idx) => {
                const isOpen = openFaq === idx;
                const num = String(idx + 1).padStart(2, "0");
                return (
                  <div
                    key={item.q}
                    className={`rounded-2xl border transition-all duration-300 relative overflow-hidden ${
                      isOpen
                        ? "bg-gradient-to-b from-[#151833] to-[#0a0c18] border-[rgba(129,140,248,0.36)] shadow-[0_12px_28px_-18px_rgba(77,85,245,0.32)]"
                        : "obsidian-card hover:border-[var(--border-strong)]"
                    }`}
                  >
                    {isOpen && (
                      <div
                        aria-hidden="true"
                        className="pointer-events-none absolute top-0 inset-x-0 h-[1.5px] bg-gradient-to-r from-transparent via-[#60a5fa] to-transparent"
                      />
                    )}
                    <button
                      type="button"
                      aria-expanded={isOpen}
                      onClick={() => setOpenFaq(isOpen ? null : idx)}
                      className="w-full px-5 sm:px-6 py-4 sm:py-5 flex items-center justify-between gap-4 text-left cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)]"
                    >
                      <div className="flex items-start sm:items-center gap-3.5 min-w-0">
                        <span
                          className={`font-mono text-[11px] font-extrabold px-2 py-0.5 rounded-lg shrink-0 transition-colors ${
                            isOpen
                              ? "bg-[#2563eb] text-white shadow-[0_0_12px_-3px_rgba(59,130,246,0.7)]"
                              : "bg-[#14172b] text-[#60a5fa] border border-[var(--border)]"
                          }`}
                        >
                          {num}
                        </span>
                        <span className="text-sm font-bold text-white leading-snug">{item.q}</span>
                      </div>
                      <span
                        className={`w-7 h-7 rounded-full inline-flex items-center justify-center shrink-0 border transition-all duration-300 ${
                          isOpen
                            ? "bg-[#2563eb]/30 border-[#60a5fa]/70 text-white shadow-[0_0_12px_-3px_rgba(59,130,246,0.6)] rotate-45"
                            : "bg-[#0d0f1d] border-[var(--border)] text-[#8f96b8] rotate-0"
                        }`}
                        aria-hidden="true"
                      >
                        <Plus className="w-3.5 h-3.5" />
                      </span>
                    </button>

                    <div
                      className="grid transition-[grid-template-rows,opacity] duration-300 ease-[cubic-bezier(0.22,1,0.36,1)]"
                      style={{
                        gridTemplateRows: isOpen ? "1fr" : "0fr",
                        opacity: isOpen ? 1 : 0,
                      }}
                    >
                      <div className="overflow-hidden">
                        <div className="px-5 sm:px-6 pb-5 pt-1 pl-[3.6rem] text-xs sm:text-[13px] text-[#aeb5d6] leading-relaxed">
                          {item.a}
                        </div>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </section>

        {/* Bottom Architectural Cosmic Launch Showcase */}
        <section className="max-w-6xl mx-auto px-4 sm:px-6 pb-20">
          <div className="rounded-[34px] p-[1px] bg-gradient-to-br from-[#60a5fa]/48 via-[#2563eb]/24 to-white/[0.08] shadow-[0_24px_56px_-28px_rgba(37,99,235,0.42)]">
            <div className="relative rounded-[33px] overflow-hidden bg-[#070812] p-8 sm:p-12 lg:p-14 grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
              {/* Celestial Spotlights & Dot Grid Backdrop */}
              <div
                aria-hidden="true"
                className="pointer-events-none absolute inset-0 obsidian-node-grid opacity-45"
              />
              <div
                aria-hidden="true"
                className="pointer-events-none absolute -top-24 -left-24 w-[380px] h-[380px] rounded-full blur-[90px] opacity-25"
                style={{ background: "radial-gradient(circle, rgba(37,99,235,0.6), transparent 68%)" }}
              />
              <div
                aria-hidden="true"
                className="pointer-events-none absolute -bottom-24 right-0 w-[380px] h-[380px] rounded-full blur-[96px] opacity-22"
                style={{ background: "radial-gradient(circle, rgba(59,130,246,0.55), transparent 70%)" }}
              />

              {/* Left Showcase Pitch & Dual Actions */}
              <div className="lg:col-span-7 relative z-10 space-y-6">
                <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full text-[11px] font-mono font-bold uppercase tracking-wider bg-[#2563eb]/20 border border-[#60a5fa]/45 text-[#dbeafe]">
                  <span className="w-2 h-2 rounded-full bg-[#34d399] animate-pulse" />
                  <Layers className="w-3.5 h-3.5 text-[#60a5fa]" aria-hidden="true" />
                  Ready in 60 seconds
                </div>

                <div className="space-y-3">
                  <h2 className="text-3xl sm:text-4xl lg:text-[2.75rem] font-extrabold tracking-tight leading-[1.08] text-white">
                    Build what the market{" "}
                    <span
                      className="bg-clip-text text-transparent"
                      style={{
                        backgroundImage:
                          "linear-gradient(90deg, #9fa6ff 0%, #c7ceff 50%, #ffffff 100%)",
                      }}
                    >
                      actually proves.
                    </span>
                  </h2>
                  <p className="text-xs sm:text-sm text-[#a6add0] max-w-xl leading-relaxed">
                    Stop burning months on intuition. Lock down multi-source citations, schedule feasibility, and winning differentiation pivots before you write production code.
                  </p>
                </div>

                {/* Live Telemetry Strip */}
                <div className="grid grid-cols-3 gap-3 max-w-lg pt-1">
                  {[
                    { value: "5 Sources", label: "Live Cross-Check" },
                    { value: "14 Runs", label: "Sensitivity Stress" },
                    { value: "1-Click", label: "Demo Workspace" },
                  ].map((stat) => (
                    <div
                      key={stat.label}
                      className="rounded-2xl px-3.5 py-2.5 bg-white/[0.04] border border-white/[0.09] backdrop-blur-md"
                    >
                      <div className="text-sm font-black font-mono text-white">{stat.value}</div>
                      <div className="text-[10px] text-[#8f96b8] mt-0.5">{stat.label}</div>
                    </div>
                  ))}
                </div>

                <div className="flex flex-wrap items-center gap-3 pt-1">
                  <button
                    type="button"
                    onClick={() => onProtectedAction("/validate")}
                    className="group h-12 px-7 rounded-full text-xs font-extrabold bg-white text-[#0b0d1f] hover:bg-[#eef0ff] inline-flex items-center gap-2 shadow-[0_12px_26px_-10px_rgba(255,255,255,0.3)] transition-all duration-250 hover:-translate-y-0.5 active:scale-95 cursor-pointer"
                  >
                    <span>{isAuthenticated ? "Open Idea Validator" : "Sign In & Validate"}</span>
                    <ArrowRight className="w-4 h-4 transition-transform duration-200 group-hover:translate-x-1" aria-hidden="true" />
                  </button>
                  <button
                    type="button"
                    onClick={() => onProtectedAction("/discover")}
                    className="group btn-glass-pill h-12 px-6 rounded-full text-xs font-bold inline-flex items-center gap-2 cursor-pointer"
                  >
                    <span>Explore Discovery</span>
                  </button>
                </div>
              </div>

              {/* Right 3D Sculpted Decision Preview Stack */}
              <div className="lg:col-span-5 relative z-10 hidden sm:flex flex-col gap-3.5 items-stretch">
                <div className="cobalt-spotlight-card rounded-3xl p-5 space-y-3 transform rotate-1 hover:rotate-0 transition-transform duration-300 shadow-xl">
                  <div className="flex items-center justify-between text-[11px] font-mono">
                    <span className="px-2.5 py-0.5 rounded-full bg-white text-[#0b0d1f] font-extrabold">
                      GO · STABLE
                    </span>
                    <span className="text-white/85">v2 Refined Concept</span>
                  </div>
                  <div className="flex items-baseline justify-between">
                    <div>
                      <div className="text-[10px] uppercase tracking-wider text-white/75">
                        Opportunity Index
                      </div>
                      <div className="text-3xl font-black font-mono text-white">76.4</div>
                    </div>
                    <div className="text-right font-mono text-xs text-white/90">
                      <div className="font-bold text-[#a7f3d0]">+11.2 pt lift</div>
                      <div className="text-[10px] text-white/75">0 sensitivity flips</div>
                    </div>
                  </div>
                </div>

                <div className="obsidian-card rounded-2xl p-4 transform -rotate-1 hover:rotate-0 transition-transform duration-300 flex items-center justify-between gap-3">
                  <div className="flex items-center gap-2.5">
                    <span className="w-8 h-8 rounded-xl bg-[#10b981]/20 border border-[#34d399]/35 inline-flex items-center justify-center text-[#34d399]">
                      <ShieldCheck className="w-4 h-4" aria-hidden="true" />
                    </span>
                    <div>
                      <div className="text-xs font-extrabold text-white">All 4 Viability Gates Clear</div>
                      <div className="text-[10px] text-[#8f96b8]">Verified proof · 75h fits 120h sprint</div>
                    </div>
                  </div>
                  <span className="px-2 py-0.5 rounded-full font-mono text-[10px] font-bold bg-[#10b981]/20 text-[#34d399]">
                    PASS
                  </span>
                </div>
              </div>
            </div>
          </div>
        </section>
      </main>

      {/* Cosmic Horizon Obsidian Footer */}
      <footer className="relative bg-[#05060c] pt-14 pb-10 overflow-hidden">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute top-0 inset-x-0 h-[1px] bg-gradient-to-r from-transparent via-[#60a5fa]/60 to-transparent"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -top-24 left-1/2 -translate-x-1/2 w-[560px] h-[120px] blur-3xl opacity-25"
          style={{ background: "radial-gradient(circle, rgba(77,85,245,0.6), transparent 70%)" }}
        />

        <div className="relative max-w-6xl mx-auto px-4 sm:px-6 grid grid-cols-1 md:grid-cols-12 gap-8 text-xs">
          <div className="space-y-4 md:col-span-5">
            <BrandMark />
            <p className="text-[#8f96b8] max-w-sm leading-relaxed">
              Evidence-first product validation, competitor intelligence, and schedule calibration for builders who ship.
            </p>
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[#0c0e1d] border border-[var(--border)] text-[11px] font-mono text-[#cbd0ee]">
              <span className="w-2 h-2 rounded-full bg-[#34d399] animate-pulse" />
              All Validation Engines Operational
            </div>
          </div>

          <div className="space-y-2.5 md:col-span-2">
            <div className="font-bold text-white uppercase tracking-wider text-[10px]">Product</div>
            <ul className="space-y-2 text-[#8f96b8]">
              <li><a href="#capabilities" className="hover:text-white transition">Capabilities</a></li>
              <li><a href="#engine" className="hover:text-white transition">Engine</a></li>
              <li><a href="#foundation" className="hover:text-white transition">Foundation</a></li>
              <li><a href="#faq" className="hover:text-white transition">FAQ</a></li>
            </ul>
          </div>

          <div className="space-y-2.5 md:col-span-3">
            <div className="font-bold text-white uppercase tracking-wider text-[10px]">Signal Sources</div>
            <ul className="space-y-2 text-[#8f96b8]">
              <li>Hacker News &amp; GitHub Issues</li>
              <li>Reddit Community Threads</li>
              <li>Y Combinator Directory</li>
              <li>Product Hunt Launches</li>
            </ul>
          </div>

          <div className="space-y-2.5 md:col-span-2">
            <div className="font-bold text-white uppercase tracking-wider text-[10px]">Workspace</div>
            <ul className="space-y-2 text-[#8f96b8]">
              <li>
                <button
                  type="button"
                  onClick={() => onProtectedAction("/validate")}
                  className="hover:text-white transition cursor-pointer"
                >
                  Idea Validator
                </button>
              </li>
              <li>
                <button
                  type="button"
                  onClick={() => onProtectedAction("/discover")}
                  className="hover:text-white transition cursor-pointer"
                >
                  Opportunity Finder
                </button>
              </li>
              <li>
                <button
                  type="button"
                  onClick={() => onOpenAuth("login")}
                  className="hover:text-white transition cursor-pointer"
                >
                  Instant Demo Login
                </button>
              </li>
            </ul>
          </div>
        </div>

        <div className="relative max-w-6xl mx-auto px-4 sm:px-6 pt-8 mt-10 border-t border-[var(--border)] flex flex-wrap items-center justify-between gap-4 text-[11px] text-[#7e85a8]">
          <span>Greenlight Venture Intelligence</span>
          <span className="inline-flex items-center gap-2">
            <Database className="w-3.5 h-3.5 text-[var(--accent)]" aria-hidden="true" />
            <Activity className="w-3.5 h-3.5 text-[var(--accent)]" aria-hidden="true" />
            Citation-grounded · Dark Obsidian Studio
          </span>
        </div>
      </footer>
    </div>
  );
}
