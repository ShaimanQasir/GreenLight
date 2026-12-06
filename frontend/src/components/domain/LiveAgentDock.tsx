import { useEffect, useRef, useState } from "react";
import { Activity, ChevronDown, ChevronUp } from "lucide-react";

interface Props {
  events: string[];
  active: boolean;
}

export function LiveAgentDock({ events, active }: Props) {
  const [open, setOpen] = useState(active);
  const feedRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    setOpen(active);
  }, [active]);

  useEffect(() => {
    if (!open || !feedRef.current) return;
    feedRef.current.scrollTop = feedRef.current.scrollHeight;
  }, [events.length, open]);

  if (!active && events.length === 0) return null;

  if (!open) {
    return (
      <aside aria-label="Live Analysis Feed" className="fixed bottom-4 right-4 z-20 animate-scale-in">
        <button
          type="button"
          onClick={() => setOpen(true)}
          aria-expanded={false}
          className="rounded-full border border-[#3b4578] bg-[#0a0c17] px-3.5 py-2 shadow-2xl inline-flex items-center gap-2 text-xs font-bold text-white hover:border-[#818cf8]/60 transition cursor-pointer"
        >
          <span
            className={`w-2 h-2 rounded-full ${active ? "bg-[#6366f1] animate-pulse" : "bg-[#34d399]"}`}
            aria-hidden="true"
          />
          <Activity className="w-3.5 h-3.5 text-[var(--primary-glow)]" aria-hidden="true" />
          <span>Live Research Feed</span>
          <span className="font-mono text-[10px] px-1.5 py-0.5 rounded-full bg-[#161933] text-[#cbd0ee] border border-[var(--border)]">
            {active ? `ACTIVE · ${events.length}` : `${events.length}`}
          </span>
          <ChevronUp className="w-3.5 h-3.5 text-[#969cb8]" aria-hidden="true" />
        </button>
      </aside>
    );
  }

  return (
    <aside
      aria-label="Live Analysis Feed"
      className="fixed bottom-4 right-4 z-20 w-84 max-w-[calc(100vw-2rem)] rounded-2xl border border-[#3b4578] bg-[#0a0c17] p-4 shadow-[0_20px_50px_-14px_rgba(0,0,0,0.95)] space-y-2.5 animate-scale-in"
    >
      <div className="flex items-center justify-between text-xs font-bold text-white">
        <span className="inline-flex items-center gap-2">
          <span
            className={`w-2 h-2 rounded-full ${active ? "bg-[#6366f1] animate-pulse" : "bg-[#34d399]"}`}
            aria-hidden="true"
          />
          <Activity className="w-3.5 h-3.5 text-[var(--primary-glow)]" aria-hidden="true" />
          Live Research Feed
        </span>
        <div className="inline-flex items-center gap-1.5">
          <span className="font-mono text-[10px] px-2 py-0.5 rounded-full bg-[#161933] text-[#cbd0ee] border border-[var(--border)]">
            {active ? "ACTIVE" : "COMPLETE"} · {events.length}
          </span>
          <button
            type="button"
            aria-label="Minimize live research feed"
            onClick={() => setOpen(false)}
            className="w-6 h-6 rounded-lg border border-[var(--border)] bg-[#0f1120] text-[#969cb8] hover:text-white flex items-center justify-center cursor-pointer"
          >
            <ChevronDown className="w-3.5 h-3.5" aria-hidden="true" />
          </button>
        </div>
      </div>
      <div
        ref={feedRef}
        className="obsidian-scroll max-h-40 overflow-y-scroll pr-2 space-y-1.5 text-[11px] font-mono text-[#969cb8]"
      >
        {events.map((ev, idx) => {
          const isLatest = idx === events.length - 1;
          return (
            <div
              key={idx}
              className="px-2.5 py-1.5 rounded-xl border leading-snug break-words"
              style={{
                backgroundColor: isLatest && active ? "#12162d" : "#070811",
                borderColor: isLatest && active ? "rgba(99, 102, 241, 0.55)" : "var(--border)",
                color: isLatest ? "#e0e4ff" : "#969cb8",
              }}
            >
              {ev}
            </div>
          );
        })}
      </div>
    </aside>
  );
}
