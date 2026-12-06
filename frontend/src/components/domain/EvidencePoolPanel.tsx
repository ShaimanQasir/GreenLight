import { useEffect, useMemo, useState } from "react";
import { ChevronDown, ChevronUp, ExternalLink, Globe, Search } from "lucide-react";
import type { EvidenceItem } from "../../types/domain";

interface EvidencePoolPanelProps {
  indexedEvidence: EvidenceItem[];
  scoutEvidence: EvidenceItem[];
  scoutCounts?: Record<string, number>;
}

function safeHttpUrl(url: string | null | undefined): string | null {
  if (!url) return null;
  try {
    const parsed = new URL(url);
    return parsed.protocol === "https:" || parsed.protocol === "http:" ? parsed.href : null;
  } catch {
    return null;
  }
}

export function EvidencePoolPanel({
  indexedEvidence,
  scoutEvidence,
  scoutCounts = {},
}: EvidencePoolPanelProps) {
  const [expanded, setExpanded] = useState(scoutEvidence.length > 0);
  const [filter, setFilter] = useState<"all" | "scout" | "kb">(
    scoutEvidence.length > 0 ? "scout" : "all",
  );

  useEffect(() => {
    if (scoutEvidence.length > 0) {
      setExpanded(true);
      setFilter("scout");
    }
  }, [scoutEvidence.length]);

  const mergedItems = useMemo(() => {
    const scoutTagged = scoutEvidence.map((item) => ({ ...item, origin: "scout" as const }));
    const kbTagged = indexedEvidence.map((item) => ({ ...item, origin: "kb" as const }));
    if (filter === "scout") return scoutTagged;
    if (filter === "kb") return kbTagged;
    return [...scoutTagged, ...kbTagged];
  }, [scoutEvidence, indexedEvidence, filter]);

  if (indexedEvidence.length === 0 && scoutEvidence.length === 0) {
    return null;
  }

  const countEntries = Object.entries(scoutCounts).filter(([, count]) => count > 0);

  return (
    <section
      aria-label="Retrieved and Live Web Evidence Pool"
      className="obsidian-card rounded-3xl p-5 space-y-4 animate-fade-up"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-0.5 min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-sm font-extrabold text-white inline-flex items-center gap-2">
              {scoutEvidence.length > 0 ? (
                <Globe className="w-4 h-4 text-[#60a5fa]" aria-hidden="true" />
              ) : (
                <Search className="w-4 h-4 text-[var(--primary-glow)]" aria-hidden="true" />
              )}
              {scoutEvidence.length > 0
                ? "Deep Search & Market Evidence Pool"
                : "Retrieved Market Evidence Pool"}
            </h3>
            {scoutEvidence.length > 0 && (
              <span className="px-2.5 py-0.5 rounded-full text-[10px] font-mono font-bold bg-[rgba(37,99,235,0.22)] border border-[#60a5fa]/45 text-[#93c5fd]">
                +{scoutEvidence.length} LIVE WEB RESULTS
              </span>
            )}
            <span className="px-2.5 py-0.5 rounded-full text-[10px] font-mono font-semibold bg-[#13162a] border border-[var(--border)] text-[#cbd0ee]">
              {indexedEvidence.length} indexed KB excerpts
            </span>
          </div>
          <p className="text-[11px] text-[#8f96b8]">
            {countEntries.length > 0
              ? `Live scout sources: ${countEntries.map(([src, cnt]) => `${src} (${cnt})`).join(" · ")}`
              : "Inspect exact retrieved market records, live web threads, and source links backing this evaluation."}
          </p>
        </div>

        <button
          type="button"
          onClick={() => setExpanded((prev) => !prev)}
          aria-expanded={expanded}
          className="btn-glass-pill h-9 px-4 rounded-full text-xs font-bold inline-flex items-center gap-1.5 cursor-pointer shrink-0"
        >
          <span>{expanded ? "Hide Evidence" : `Inspect Evidence (${scoutEvidence.length + indexedEvidence.length})`}</span>
          {expanded ? (
            <ChevronUp className="w-3.5 h-3.5" aria-hidden="true" />
          ) : (
            <ChevronDown className="w-3.5 h-3.5" aria-hidden="true" />
          )}
        </button>
      </div>

      {expanded && (
        <div className="space-y-3 pt-2 border-t border-[var(--border)]">
          <div className="flex flex-wrap items-center gap-2 text-[11px]">
            {[
              ...(scoutEvidence.length > 0
                ? [{ id: "scout" as const, label: `Live Deep Search (${scoutEvidence.length})` }]
                : []),
              { id: "all" as const, label: `All (${scoutEvidence.length + indexedEvidence.length})` },
              { id: "kb" as const, label: `Indexed KB (${indexedEvidence.length})` },
            ].map((tab) => {
              const active = filter === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setFilter(tab.id)}
                  className="px-3 py-1 rounded-full font-bold border transition cursor-pointer"
                  style={{
                    backgroundColor: active ? "#2563eb" : "#070811",
                    borderColor: active ? "#60a5fa" : "var(--border)",
                    color: active ? "#ffffff" : "#969cb8",
                  }}
                >
                  {tab.label}
                </button>
              );
            })}
          </div>

          <div className="obsidian-scroll grid grid-cols-1 md:grid-cols-2 gap-3 max-h-72 overflow-y-auto pr-1.5">
            {mergedItems.map((item, idx) => {
              const safeUrl = safeHttpUrl(item.url);
              return (
                <div
                  key={`${item.origin}-${item.evidence_id}-${idx}`}
                  className="p-3.5 rounded-2xl bg-[#070811] border border-[var(--border)] space-y-2 text-xs flex flex-col justify-between"
                >
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center justify-between gap-1.5 font-mono text-[10px]">
                      <div className="flex items-center gap-1.5">
                        {item.origin === "scout" && (
                          <span className="px-1.5 py-0.5 rounded bg-[rgba(37,99,235,0.28)] text-[#93c5fd] font-bold">
                            LIVE WEB
                          </span>
                        )}
                        <span className="text-[#c7ceff] font-bold">[{item.evidence_id}]</span>
                      </div>
                      <span className="px-2 py-0.5 rounded-full bg-[#15182e] text-[#cbd0ee] uppercase">
                        {item.source}
                      </span>
                    </div>

                    {item.title && (
                      <div className="font-bold text-white leading-snug">{item.title}</div>
                    )}

                    <p className="text-[#969cb8] leading-relaxed line-clamp-3">
                      {item.quote ? `“${item.quote}”` : "Verified market evidence record."}
                    </p>
                  </div>

                  <div className="pt-1 flex items-center justify-between gap-2 text-[10px]">
                    <span className="font-mono text-[#6f779c] truncate">
                      {item.retrieved_at ? item.retrieved_at.slice(0, 10) : "Recent"}
                    </span>
                    {safeUrl && (
                      <a
                        href={safeUrl}
                        target="_blank"
                        rel="noreferrer noopener"
                        className="inline-flex items-center gap-1 font-semibold text-[#60a5fa] hover:underline shrink-0"
                      >
                        Inspect source
                        <ExternalLink className="w-3 h-3" aria-hidden="true" />
                      </a>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </section>
  );
}
