import { useState, type ReactNode } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  Activity,
  ChevronLeft,
  ChevronRight,
  Compass,
  GitCompare,
  Home,
  LayoutDashboard,
  LogOut,
  Menu,
  Plus,
  ShieldCheck,
  SlidersHorizontal,
  X,
} from "lucide-react";
import type { AuthUserInfo, GoalType, StudentProfile } from "../../types/domain";
import { BrandMark } from "../brand/BrandMark";
import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbLink,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from "../ui/breadcrumb";

interface DashboardLayoutProps {
  user: AuthUserInfo | null;
  profile: StudentProfile | null;
  statusMsg?: string;
  errorMsg?: string;
  onLogout: () => Promise<void>;
  children: ReactNode;
}

const NAV_GROUPS = [
  {
    group: "Core",
    items: [
      { to: "/dashboard", label: "Overview", icon: LayoutDashboard, desc: "Workspace summary & signal trajectories" },
      { to: "/validate", label: "Idea Validator", icon: ShieldCheck, desc: "Stress-test concepts against market proof" },
      { to: "/discover", label: "Opportunity Finder", icon: Compass, desc: "Uncover high-growth ecosystem opportunities" },
      { to: "/compare", label: "Version Compare", icon: GitCompare, desc: "Inspect factor improvements across iterations" },
    ],
  },
  {
    group: "Workspace",
    items: [
      { to: "/ops", label: "Workspace Insights", icon: Activity, desc: "Evaluation volume, latency & precision metrics" },
      { to: "/profile", label: "Builder Profile", icon: SlidersHorizontal, desc: "Calibrate hours, horizon & launch track" },
    ],
  },
];

const ALL_NAV_ITEMS = NAV_GROUPS.flatMap((g) => g.items.map((item) => ({ ...item, group: g.group })));

const GOAL_LABEL: Record<GoalType, string> = {
  startup: "SaaS Venture",
  portfolio: "Indie Launch",
  course_project: "Fixed Sprint",
};

function getInitials(name?: string): string {
  if (!name) return "U";
  const parts = name.trim().split(/\s+/);
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0] ?? ""}${parts[parts.length - 1][0] ?? ""}`.toUpperCase();
}

export function DashboardLayout({
  user,
  profile,
  onLogout,
  children,
}: DashboardLayoutProps) {
  const location = useLocation();
  const navigate = useNavigate();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  const currentNav = ALL_NAV_ITEMS.find((n) => location.pathname === n.to) ?? ALL_NAV_ITEMS[0];
  const totalBudgetHours = profile
    ? Math.round(profile.hours_per_week * profile.weeks_available * profile.team_size)
    : 120;

  return (
    <div className="min-h-screen flex bg-[#030307] text-[#f4f6ff]">
      {/* Desktop Animated Collapsible Obsidian Sidebar (16px + 44px + 16px = 76px inner symmetry) */}
      <aside
        className={`hidden md:flex flex-col shrink-0 relative z-40 border-r border-[var(--border)] bg-[#080912] transition-[width] duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] motion-reduce:transition-none sticky top-0 h-screen overflow-visible ${
          collapsed ? "w-[77px]" : "w-[264px]"
        }`}
      >
        {/* Seam-mounted Collapse Toggle Pill */}
        <button
          type="button"
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          aria-expanded={!collapsed}
          onClick={() => setCollapsed((c) => !c)}
          className="absolute -right-3.5 top-5 z-50 w-7 h-7 rounded-full border border-[var(--border-strong)] bg-[#0f1120] text-[#9ea5c8] hover:text-white hover:border-[#818cf8]/60 hover:scale-110 active:scale-95 shadow-[0_6px_16px_rgba(0,0,0,0.75)] flex items-center justify-center transition-all duration-200 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)]"
        >
          <ChevronLeft
            className={`w-3.5 h-3.5 transition-transform duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] ${
              collapsed ? "rotate-180" : "rotate-0"
            }`}
            aria-hidden="true"
          />
        </button>

        {/* Top Brand Row */}
        <div className="h-16 px-4 border-b border-[var(--border)] flex items-center">
          <Link
            to="/"
            aria-label="Go to Greenlight home"
            className="group flex items-center rounded-xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)]"
          >
            <BrandMark compact={collapsed} size="sm" />
          </Link>
        </div>

        {/* Grouped Navigation Links */}
        <nav
          aria-label="Workspace Sidebar Navigation"
          className={`flex-1 px-4 py-5 space-y-5 ${
            collapsed ? "overflow-visible" : "overflow-y-auto overflow-x-hidden"
          }`}
        >
          {NAV_GROUPS.map((section, groupIdx) => (
            <div key={section.group} className="space-y-1.5">
              {groupIdx > 0 && collapsed && (
                <div className="mx-2 my-2 border-t border-[var(--border)]" aria-hidden="true" />
              )}
              <div
                className={`px-3 text-[10px] font-extrabold uppercase tracking-wider text-[#6f779c] overflow-hidden whitespace-nowrap transition-all duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] ${
                  collapsed ? "h-0 opacity-0" : "h-5 opacity-100"
                }`}
              >
                {section.group}
              </div>

              {section.items.map((item) => {
                const Icon = item.icon;
                const active = location.pathname === item.to;
                return (
                  <Link
                    key={item.to}
                    to={item.to}
                    aria-current={active ? "page" : undefined}
                    className={`group relative h-11 rounded-2xl border flex items-center transition-all duration-250 ease-[cubic-bezier(0.22,1,0.36,1)] active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)] ${
                      collapsed ? "w-11" : "w-full"
                    } ${
                      active
                        ? "bg-gradient-to-r from-[#2563eb]/28 via-[#2563eb]/12 to-[#0e101f]/90 border-[#60a5fa]/52 text-white shadow-[0_0_20px_-6px_rgba(59,130,246,0.58)]"
                        : "border-transparent text-[#8e95b8] hover:bg-white/[0.045] hover:border-white/[0.08] hover:text-white"
                    }`}
                  >
                    {/* Subtle Hover Sheen Contained Inside Pill */}
                    <span
                      aria-hidden="true"
                      className="pointer-events-none absolute inset-0 rounded-2xl overflow-hidden"
                    >
                      <span className="absolute inset-0 -translate-x-full group-hover:translate-x-full transition-transform duration-700 ease-out bg-gradient-to-r from-transparent via-white/[0.06] to-transparent" />
                    </span>

                    {/* Left Animated Active Rail */}
                    <span
                      aria-hidden="true"
                      className={`absolute left-0 top-2 bottom-2 w-[3px] rounded-full bg-gradient-to-b from-[#bfdbfe] via-[#3b82f6] to-[#60a5fa] shadow-[0_0_10px_rgba(59,130,246,0.75)] transition-all duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] ${
                        active ? "scale-y-100 opacity-100" : "scale-y-0 opacity-0"
                      }`}
                    />

                    {/* Icon Container */}
                    <span className="w-11 h-11 shrink-0 inline-flex items-center justify-center relative">
                      <span
                        className={`w-8 h-8 rounded-xl inline-flex items-center justify-center border transition-all duration-250 ${
                          active
                            ? "bg-[#2563eb]/28 border-[#60a5fa]/55 text-[#bfdbfe]"
                            : "bg-transparent border-transparent text-current group-hover:bg-white/[0.06] group-hover:scale-105 group-hover:-rotate-3"
                        }`}
                      >
                        <Icon className="w-[17px] h-[17px]" aria-hidden="true" />
                      </span>
                    </span>

                    {/* Sliding Label + Hover / Active Indicator */}
                    <span
                      className={`flex-1 flex items-center justify-between min-w-0 overflow-hidden whitespace-nowrap transition-all duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] ${
                        collapsed
                          ? "max-w-0 opacity-0 -translate-x-2"
                          : "max-w-[175px] opacity-100 translate-x-0 pr-3"
                      }`}
                    >
                      <span className="text-xs font-bold truncate transition-transform duration-200 group-hover:translate-x-0.5">
                        {item.label}
                      </span>
                      {active ? (
                        <span
                          aria-hidden="true"
                          className="w-1.5 h-1.5 rounded-full bg-[#60a5fa] shadow-[0_0_8px_#60a5fa] shrink-0"
                        />
                      ) : (
                        <ChevronRight
                          aria-hidden="true"
                          className="w-3.5 h-3.5 text-[#8f96b8] shrink-0 opacity-0 -translate-x-1.5 group-hover:opacity-80 group-hover:translate-x-0 transition-all duration-200"
                        />
                      )}
                    </span>

                    {collapsed && (
                      <span
                        role="tooltip"
                        className="pointer-events-none absolute left-[calc(100%+14px)] top-1/2 -translate-y-1/2 z-50 px-3 py-1.5 rounded-xl bg-[#161932] border border-[var(--border-strong)] text-white text-[11px] font-bold whitespace-nowrap shadow-2xl opacity-0 -translate-x-1.5 scale-95 group-hover:opacity-100 group-hover:translate-x-0 group-hover:scale-100 group-focus-visible:opacity-100 group-focus-visible:translate-x-0 group-focus-visible:scale-100 transition-all duration-150"
                      >
                        {item.label}
                      </span>
                    )}
                  </Link>
                );
              })}
            </div>
          ))}
        </nav>

        {/* Bottom User Identity & Sign Out */}
        <div className="p-4 border-t border-[var(--border)] space-y-2.5">
          <div
            className={`group relative h-11 rounded-2xl flex items-center transition-all duration-300 ${
              collapsed
                ? "w-11 bg-[#14172b] border border-[var(--border)]"
                : "w-full bg-[#0d0f1d] border border-[var(--border)]"
            }`}
          >
            <span
              className="w-11 h-11 shrink-0 rounded-2xl flex items-center justify-center text-xs font-extrabold text-[var(--primary-glow)]"
              aria-hidden="true"
            >
              {getInitials(user?.display_name)}
            </span>

            <div
              className={`min-w-0 overflow-hidden whitespace-nowrap transition-all duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] ${
                collapsed ? "max-w-0 opacity-0" : "max-w-[168px] opacity-100 pr-3"
              }`}
            >
              <div className="text-xs font-extrabold truncate text-white">
                {user?.display_name ?? "Workspace"}
              </div>
              <div className="text-[10px] text-[#8e95b8] truncate">
                {GOAL_LABEL[profile?.goal ?? "portfolio"]}
              </div>
            </div>

            {collapsed && (
              <span
                role="tooltip"
                className="pointer-events-none absolute left-[calc(100%+14px)] top-1/2 -translate-y-1/2 z-50 px-3 py-1.5 rounded-xl bg-[#161932] border border-[var(--border-strong)] text-white text-[11px] font-bold whitespace-nowrap shadow-2xl opacity-0 -translate-x-1.5 scale-95 group-hover:opacity-100 group-hover:translate-x-0 group-hover:scale-100 transition-all duration-150"
              >
                {user?.display_name ?? "Workspace"} · {GOAL_LABEL[profile?.goal ?? "portfolio"]}
              </span>
            )}
          </div>

          <button
            type="button"
            aria-label="Log out"
            onClick={() => void onLogout()}
            className={`group relative h-11 rounded-2xl border border-[var(--border)] bg-[#0c0e1a] text-[#c7cdef] hover:bg-[var(--verdict-nogo-bg)] hover:border-[var(--verdict-nogo)]/40 hover:text-[var(--verdict-nogo)] flex items-center transition-all duration-200 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)] ${
              collapsed ? "w-11" : "w-full"
            }`}
          >
            <span className="w-11 h-11 shrink-0 inline-flex items-center justify-center">
              <LogOut className="w-4 h-4 transition-transform duration-200 group-hover:-translate-x-0.5" aria-hidden="true" />
            </span>
            <span
              className={`text-xs font-bold whitespace-nowrap overflow-hidden transition-all duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] ${
                collapsed ? "max-w-0 opacity-0 -translate-x-2" : "max-w-[140px] opacity-100 translate-x-0 pr-3"
              }`}
            >
              Sign Out
            </span>

            {collapsed && (
              <span
                role="tooltip"
                className="pointer-events-none absolute left-[calc(100%+14px)] top-1/2 -translate-y-1/2 z-50 px-3 py-1.5 rounded-xl bg-[#161932] border border-[var(--border-strong)] text-white text-[11px] font-bold whitespace-nowrap shadow-2xl opacity-0 -translate-x-1.5 scale-95 group-hover:opacity-100 group-hover:translate-x-0 group-hover:scale-100 group-focus-visible:opacity-100 group-focus-visible:translate-x-0 group-focus-visible:scale-100 transition-all duration-150"
              >
                Sign Out
              </span>
            )}
          </button>
        </div>
      </aside>

      {/* Mobile Slide-Over Sidebar Drawer */}
      {mobileOpen && (
        <div className="md:hidden fixed inset-0 z-50 flex">
          <div
            className="fixed inset-0 bg-black/70 backdrop-blur-sm"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-10 w-72 max-w-[85vw] bg-[#080912] border-r border-[var(--border)] flex flex-col h-full animate-scale-in">
            <div className="h-16 px-4 border-b border-[var(--border)] flex items-center justify-between">
              <BrandMark size="sm" />
              <button
                type="button"
                aria-label="Close navigation menu"
                onClick={() => setMobileOpen(false)}
                className="p-2 rounded-xl border border-[var(--border)] text-white"
              >
                <X className="w-4 h-4" aria-hidden="true" />
              </button>
            </div>

            <nav aria-label="Mobile Sidebar Navigation" className="flex-1 px-4 py-4 space-y-4 overflow-y-auto">
              {NAV_GROUPS.map((section) => (
                <div key={section.group} className="space-y-1.5">
                  <div className="px-3 text-[10px] font-extrabold uppercase tracking-wider text-[#6f779c]">
                    {section.group}
                  </div>
                  {section.items.map((item) => {
                    const Icon = item.icon;
                    const active = location.pathname === item.to;
                    return (
                      <Link
                        key={item.to}
                        to={item.to}
                        onClick={() => setMobileOpen(false)}
                        className={`relative h-11 px-3 rounded-2xl border flex items-center justify-between gap-3 text-xs font-bold transition-all duration-200 ${
                          active
                            ? "bg-gradient-to-r from-[#2563eb]/28 via-[#2563eb]/12 to-[#0e101f]/90 border-[#60a5fa]/52 text-white"
                            : "border-transparent text-[#8e95b8] hover:bg-white/[0.045] hover:text-white"
                        }`}
                      >
                        <span className="inline-flex items-center gap-3">
                          <Icon className={`w-[18px] h-[18px] shrink-0 ${active ? "text-[#bfdbfe]" : ""}`} aria-hidden="true" />
                          <span>{item.label}</span>
                        </span>
                        {active && <span className="w-1.5 h-1.5 rounded-full bg-[#60a5fa]" aria-hidden="true" />}
                      </Link>
                    );
                  })}
                </div>
              ))}
            </nav>

            <div className="p-4 border-t border-[var(--border)] space-y-2.5">
              <div className="text-xs font-bold truncate text-white">{user?.display_name}</div>
              <div className="text-[11px] text-[#8e95b8] truncate">{user?.email}</div>
              <button
                type="button"
                aria-label="Log out"
                onClick={() => {
                  setMobileOpen(false);
                  void onLogout();
                }}
                className="w-full h-11 rounded-2xl border border-[var(--border)] text-xs font-bold flex items-center justify-center gap-2 text-[#e0e4ff]"
              >
                <LogOut className="w-4 h-4" aria-hidden="true" />
                <span>Sign Out</span>
              </button>
            </div>
          </aside>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex-1 min-w-0 flex flex-col">
        <header className="sticky top-0 z-30 min-h-[74px] py-2 border-b border-[var(--border)] glass-surface px-4 sm:px-7 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              aria-label="Open navigation menu"
              onClick={() => setMobileOpen(true)}
              className="md:hidden p-2 rounded-xl border border-[var(--border)] bg-[#0f1120] text-white"
            >
              <Menu className="w-4 h-4" aria-hidden="true" />
            </button>
            <div className="min-w-0 space-y-0.5">
              <Breadcrumb>
                <BreadcrumbList>
                  <BreadcrumbItem>
                    <BreadcrumbLink to="/" className="inline-flex items-center gap-1">
                      <Home className="w-3 h-3" aria-hidden="true" />
                      <span>Greenlight</span>
                    </BreadcrumbLink>
                  </BreadcrumbItem>
                  <BreadcrumbSeparator />
                  <BreadcrumbItem>
                    <BreadcrumbLink to="/dashboard">Workspace</BreadcrumbLink>
                  </BreadcrumbItem>
                  {currentNav.to !== "/dashboard" && currentNav.group !== "Workspace" && (
                    <>
                      <BreadcrumbSeparator />
                      <BreadcrumbItem>
                        <span>{currentNav.group}</span>
                      </BreadcrumbItem>
                    </>
                  )}
                  <BreadcrumbSeparator />
                  <BreadcrumbItem>
                    <BreadcrumbPage>{currentNav.label}</BreadcrumbPage>
                  </BreadcrumbItem>
                </BreadcrumbList>
              </Breadcrumb>
              <div className="flex items-baseline gap-2.5 min-w-0">
                <h1 className="text-base sm:text-lg font-extrabold tracking-tight text-white truncate">
                  {currentNav.label}
                </h1>
                <p className="hidden lg:block text-[11px] text-[#8e95b8] truncate">
                  {currentNav.desc}
                </p>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2.5 shrink-0">
            <div className="hidden lg:flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-[#111324] border border-[var(--border)] text-[11px] font-mono font-semibold text-[#cbd0ee]">
              <span>{profile?.hours_per_week ?? 10}h/wk</span>
              <span className="text-[#5e6691]">·</span>
              <span>{totalBudgetHours}h capacity</span>
            </div>

            {location.pathname !== "/validate" && (
              <button
                type="button"
                onClick={() => navigate("/validate")}
                className="btn-cobalt-glow h-9 px-4 rounded-full text-xs font-bold inline-flex items-center gap-1.5 cursor-pointer"
              >
                <Plus className="w-3.5 h-3.5" aria-hidden="true" />
                <span className="hidden sm:inline">New Validation</span>
              </button>
            )}
          </div>
        </header>

        <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-7 py-6 space-y-6">
          {children}
        </main>
      </div>
    </div>
  );
}
