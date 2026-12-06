import { useEffect, useMemo, useRef, useState } from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Clock,
  Compass,
  Cpu,
  Database,
  FastForward,
  GitBranch,
  HardDrive,
  Loader2,
  Maximize2,
  Scale,
  Search,
  ShieldCheck,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import {
  NODE_HEIGHT,
  NODE_WIDTH,
  deriveWorkflowGraph,
  type WorkflowProjectionInput,
} from "../../data/workflowDefinitions";
import type {
  NodeCategory,
  ResolvedWorkflowNode,
  WorkflowEdgeSpec,
  WorkflowNodeStatus,
} from "../../types/workflow";
import { NodeDetailDialog } from "./NodeDetailDialog";

interface AgentWorkflowCanvasProps extends WorkflowProjectionInput {
  onModeSwitch?: (mode: "validate" | "discover") => void;
  onOpenClarification?: () => void;
}

const CATEGORY_META: Record<NodeCategory, { Icon: typeof Cpu; accent: string }> = {
  guard: { Icon: ShieldCheck, accent: "#60a5fa" },
  cache: { Icon: Database, accent: "#a78bfa" },
  rag: { Icon: Search, accent: "#38bdf8" },
  agent: { Icon: Cpu, accent: "#818cf8" },
  decision: { Icon: Scale, accent: "#c084fc" },
  persist: { Icon: HardDrive, accent: "#34d399" },
  gate: { Icon: GitBranch, accent: "#fbbf24" },
};

const NODE_STATUS_META: Record<
  WorkflowNodeStatus,
  { badge: string; border: string; bg: string; fg: string; Icon: typeof Clock }
> = {
  idle: {
    badge: "STANDBY",
    border: "rgba(124, 134, 255, 0.22)",
    bg: "rgba(148,163,184,0.14)",
    fg: "#969cb8",
    Icon: Clock,
  },
  running: {
    badge: "ACTIVE",
    border: "#818cf8",
    bg: "var(--verdict-pivot-bg)",
    fg: "var(--verdict-pivot)",
    Icon: Loader2,
  },
  waiting: {
    badge: "INPUT",
    border: "var(--verdict-pivot)",
    bg: "var(--verdict-pivot-bg)",
    fg: "var(--verdict-pivot)",
    Icon: Clock,
  },
  completed: {
    badge: "VERIFIED",
    border: "rgba(52, 211, 153, 0.45)",
    bg: "var(--verdict-go-bg)",
    fg: "var(--verdict-go)",
    Icon: CheckCircle2,
  },
  skipped: {
    badge: "BYPASSED",
    border: "rgba(124, 134, 255, 0.14)",
    bg: "var(--verdict-insuff-bg)",
    fg: "var(--verdict-insuff)",
    Icon: FastForward,
  },
  error: {
    badge: "ALERT",
    border: "rgba(251, 113, 133, 0.55)",
    bg: "var(--verdict-nogo-bg)",
    fg: "var(--verdict-nogo)",
    Icon: AlertTriangle,
  },
};

function computeCubicMidpoint(
  x0: number,
  y0: number,
  c1x: number,
  c1y: number,
  c2x: number,
  c2y: number,
  x1: number,
  y1: number,
) {
  return {
    midX: 0.125 * x0 + 0.375 * c1x + 0.375 * c2x + 0.125 * x1,
    midY: 0.125 * y0 + 0.375 * c1y + 0.375 * c2y + 0.125 * y1,
  };
}

function computeSerpentineEdgeGeometry(
  source: ResolvedWorkflowNode,
  target: ResolvedWorkflowNode,
  edgeId: string,
) {
  // Special bypass highway from 02 Snapshot Memory -> 09 Report Saved routes around the top & right corridor with zero crossings
  if (edgeId === "v_e3") {
    const sx = source.x + NODE_WIDTH / 2;
    const sy = source.y;
    const tx = target.x + NODE_WIDTH;
    const ty = target.y + NODE_HEIGHT / 2;
    const laneX = 1154;
    const topY = 14;
    const path = `M ${sx} ${sy} C ${sx} ${topY}, ${sx + 24} ${topY}, ${sx + 48} ${topY} L ${laneX - 36} ${topY} C ${laneX} ${topY}, ${laneX} ${topY + 36}, ${laneX} ${topY + 64} L ${laneX} ${ty - 48} C ${laneX} ${ty}, ${laneX - 36} ${ty}, ${tx} ${ty}`;
    return { path, midX: laneX - 6, midY: (sy + ty) / 2 + 28 };
  }

  // Row drop (vertical S-curve from bottom port to top port)
  if (target.y > source.y + 50) {
    const sx = source.x + NODE_WIDTH / 2;
    const sy = source.y + NODE_HEIGHT;
    const tx = target.x + NODE_WIDTH / 2;
    const ty = target.y;
    const c1y = sy + 52;
    const c2y = ty - 52;
    const path = `M ${sx} ${sy} C ${sx} ${c1y}, ${tx} ${c2y}, ${tx} ${ty}`;
    return {
      path,
      ...computeCubicMidpoint(sx, sy, sx, c1y, tx, c2y, tx, ty),
    };
  }

  // Direct bypass arch in Row 2->3 gutter (04 Market Signal -> 06 Opportunity Matrix skips 05 cleanly)
  if (edgeId === "v_e6") {
    const sx = source.x + NODE_WIDTH / 2;
    const sy = source.y + NODE_HEIGHT;
    const tx = target.x + NODE_WIDTH / 2;
    const ty = target.y + NODE_HEIGHT;
    const archY = Math.max(sy, ty) + 78;
    const path = `M ${sx} ${sy} C ${sx} ${archY}, ${tx} ${archY}, ${tx} ${ty}`;
    return {
      path,
      ...computeCubicMidpoint(sx, sy, sx, archY, tx, archY, tx, ty),
    };
  }

  // Same-row right-to-left (left port -> right port)
  if (source.x > target.x) {
    const sx = source.x;
    const sy = source.y + NODE_HEIGHT / 2;
    const tx = target.x + NODE_WIDTH;
    const ty = target.y + NODE_HEIGHT / 2;
    const dx = Math.max(48, Math.abs(sx - tx) * 0.45);
    const path = `M ${sx} ${sy} C ${sx - dx} ${sy}, ${tx + dx} ${ty}, ${tx} ${ty}`;
    return { path, midX: (sx + tx) / 2, midY: (sy + ty) / 2 };
  }

  // Same-row left-to-right (right port -> left port)
  const sx = source.x + NODE_WIDTH;
  const sy = source.y + NODE_HEIGHT / 2;
  const tx = target.x;
  const ty = target.y + NODE_HEIGHT / 2;
  const dx = Math.max(48, Math.abs(tx - sx) * 0.45);
  const path = `M ${sx} ${sy} C ${sx + dx} ${sy}, ${tx - dx} ${ty}, ${tx} ${ty}`;
  return { path, midX: (sx + tx) / 2, midY: (sy + ty) / 2 };
}

function getEdgeVisualState(
  source: ResolvedWorkflowNode,
  target: ResolvedWorkflowNode,
  edge: WorkflowEdgeSpec,
) {
  const s = source.runtime.status;
  const t = target.runtime.status;
  if (s === "skipped" || t === "skipped") {
    return { stroke: "rgba(124,134,255,0.22)", flowing: false, dashed: true, opacity: 0.42 };
  }
  if (t === "running" || (s === "completed" && t === "waiting")) {
    return { stroke: "#818cf8", flowing: true, dashed: false, opacity: 1 };
  }
  if (s === "completed" && t === "completed") {
    return { stroke: "#4d55f5", flowing: true, dashed: false, opacity: 0.94 };
  }
  return {
    stroke: "rgba(124,134,255,0.36)",
    flowing: false,
    dashed: Boolean(edge.conditional),
    opacity: 0.72,
  };
}

export function AgentWorkflowCanvas(props: AgentWorkflowCanvasProps) {
  const { mode, activeRunId, sseActive, clarifications, clarificationRecord, onModeSwitch, onOpenClarification } = props;
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [manualZoom, setManualZoom] = useState<number | null>(null);
  const [fitScale, setFitScale] = useState<number>(0.88);
  const [stageWidth, setStageWidth] = useState<number>(1060);
  const stageRef = useRef<HTMLDivElement | null>(null);
  const nodeBtnRefs = useRef<Record<string, HTMLButtonElement | null>>({});

  const { nodes, edges } = useMemo(() => deriveWorkflowGraph(props), [props]);
  const nodeMap = useMemo(() => new Map(nodes.map((n) => [n.id, n])), [nodes]);

  const canvasWidth = 1220;
  const canvasHeight = mode === "validate" ? 684 : 430;

  useEffect(() => {
    const el = stageRef.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const updateScale = () => {
      if (el.clientWidth <= 0) return;
      setStageWidth(el.clientWidth);
      const avail = Math.max(320, el.clientWidth - 40);
      setFitScale(Number(Math.min(1, avail / canvasWidth).toFixed(3)));
    };
    updateScale();
    const ro = new ResizeObserver(updateScale);
    ro.observe(el);
    return () => ro.disconnect();
  }, [canvasWidth]);

  const zoom = manualZoom ?? fitScale;
  const selectedIndex = nodes.findIndex((n) => n.id === selectedNodeId);
  const selectedNode: ResolvedWorkflowNode | null =
    selectedIndex >= 0 ? nodes[selectedIndex] : null;

  const anchorPos = useMemo(() => {
    if (!selectedNode) return null;
    const dialogWidth = 396;
    const scaledWidth = canvasWidth * zoom;
    const offsetX = Math.max(12, (stageWidth - scaledWidth) / 2);
    const nodeCenterX = offsetX + (selectedNode.x + NODE_WIDTH / 2) * zoom;
    const leftPx = Math.round(
      Math.min(Math.max(12, nodeCenterX - dialogWidth / 2), Math.max(12, stageWidth - dialogWidth - 12)),
    );
    const isLowerRow = selectedNode.y > canvasHeight * 0.45;
    const rawTop = isLowerRow
      ? 20 + (selectedNode.y + NODE_HEIGHT) * zoom - 520
      : 20 + selectedNode.y * zoom - 6;
    const topPx = Math.round(Math.max(12, rawTop));
    return { leftPx, topPx };
  }, [selectedNode, stageWidth, canvasWidth, canvasHeight, zoom]);

  function closeDetailDialog() {
    const prevId = selectedNodeId;
    setSelectedNodeId(null);
    if (prevId) {
      nodeBtnRefs.current[prevId]?.focus();
    }
  }

  return (
    <section
      aria-label="Live Multi-Agent Circuit Canvas"
      className={`obsidian-card rounded-3xl overflow-hidden relative ${selectedNode ? "z-30" : ""}`}
    >
      {/* Toolbar */}
      <div className="px-6 py-4 border-b border-[var(--border)] flex flex-wrap items-center justify-between gap-3 bg-[#0a0b15]">
        <div className="flex items-center gap-3">
          <span
            className="w-10 h-10 rounded-2xl inline-flex items-center justify-center shrink-0 border border-[var(--border-strong)]"
            style={{
              background: "linear-gradient(135deg, rgba(77,85,245,0.32), rgba(77,85,245,0.08))",
              color: "var(--primary-glow)",
            }}
          >
            {mode === "discover" ? (
              <Compass className="w-5 h-5" aria-hidden="true" />
            ) : (
              <Activity className="w-5 h-5" aria-hidden="true" />
            )}
          </span>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-sm font-extrabold text-white">Live Intelligence Node Graph</h3>
              <span
                className="px-2.5 py-0.5 rounded-full text-[10px] font-mono font-bold"
                style={{
                  backgroundColor: sseActive
                    ? "rgba(77,85,245,0.28)"
                    : activeRunId
                      ? "var(--verdict-go-bg)"
                      : "rgba(148,163,184,0.14)",
                  color: sseActive ? "#c7ceff" : activeRunId ? "var(--verdict-go)" : "#9ca2c2",
                }}
              >
                {sseActive
                  ? "STREAMING"
                  : activeRunId
                    ? `RUN ${activeRunId.slice(0, 8)}`
                    : "GRAPH STANDBY"}
              </span>
            </div>
            <p className="text-[11px] text-[#8f96b8] mt-0.5">
              Zero-scroll serpentine architecture — click any sculpted node to inspect inputs, outputs, and metrics.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 text-xs">
          {onModeSwitch && (
            <div className="inline-flex rounded-full p-1 border border-[var(--border)] bg-[#06070d]">
              {(["validate", "discover"] as const).map((m) => (
                <button
                  key={m}
                  type="button"
                  aria-pressed={mode === m}
                  onClick={() => {
                    setSelectedNodeId(null);
                    onModeSwitch(m);
                  }}
                  className="px-3.5 py-1.5 rounded-full font-bold capitalize cursor-pointer transition"
                  style={{
                    backgroundColor: mode === m ? "#4d55f5" : "transparent",
                    color: mode === m ? "#ffffff" : "#8f96b8",
                  }}
                >
                  {m === "validate" ? "Validate Flow" : "Discovery Flow"}
                </button>
              ))}
            </div>
          )}

          <div className="inline-flex items-center gap-1 rounded-full px-2.5 py-1 border border-[var(--border)] bg-[#06070d] text-[#cbd0ee]">
            <button
              type="button"
              aria-label="Fit graph overview"
              onClick={() => setManualZoom(null)}
              className="px-2 py-1 rounded-full text-[10px] font-mono font-bold hover:bg-[#161932] cursor-pointer inline-flex items-center gap-1"
            >
              <Maximize2 className="w-3 h-3" aria-hidden="true" />
              Fit
            </button>
            <button
              type="button"
              aria-label="Zoom out node canvas"
              onClick={() => setManualZoom(Math.max(0.55, Number((zoom - 0.1).toFixed(2))))}
              className="p-1 rounded-full cursor-pointer hover:bg-[#161932]"
            >
              <ZoomOut className="w-3.5 h-3.5" aria-hidden="true" />
            </button>
            <span className="font-mono text-[11px] w-10 text-center">{Math.round(zoom * 100)}%</span>
            <button
              type="button"
              aria-label="Zoom in node canvas"
              onClick={() => setManualZoom(Math.min(1.1, Number((zoom + 0.1).toFixed(2))))}
              className="p-1 rounded-full cursor-pointer hover:bg-[#161932]"
            >
              <ZoomIn className="w-3.5 h-3.5" aria-hidden="true" />
            </button>
          </div>
        </div>
      </div>

      {/* Zero-Horizontal-Scrollbar Responsive Obsidian Stage */}
      <div
        ref={stageRef}
        onClick={(e) => {
          if (selectedNode && e.target === e.currentTarget) {
            closeDetailDialog();
          }
        }}
        className="relative obsidian-node-grid p-5 flex justify-center overflow-visible"
        style={{
          minHeight: `${Math.max(
            Math.round(canvasHeight * zoom) + 40,
            anchorPos ? anchorPos.topPx + 560 : 0,
          )}px`,
        }}
      >
        <div
          className="relative shrink-0"
          style={{
            width: `${Math.round(canvasWidth * zoom)}px`,
            height: `${Math.round(canvasHeight * zoom)}px`,
          }}
        >
          <div
            className="relative select-none origin-top-left transition-transform duration-200"
            style={{
              width: `${canvasWidth}px`,
              height: `${canvasHeight}px`,
              transform: `scale(${zoom})`,
            }}
          >
          {/* Glowing Serpentine Bezier Conduits */}
          <svg
            aria-hidden="true"
            width={canvasWidth}
            height={canvasHeight}
            viewBox={`0 0 ${canvasWidth} ${canvasHeight}`}
            className="absolute inset-0 pointer-events-none"
          >
            <defs>
              <filter id="cobaltGlowEdge" x="-20%" y="-20%" width="140%" height="140%">
                <feGaussianBlur stdDeviation="2.5" result="blur" />
                <feMerge>
                  <feMergeNode in="blur" />
                  <feMergeNode in="SourceGraphic" />
                </feMerge>
              </filter>
            </defs>

            {edges.map((edge) => {
              const src = nodeMap.get(edge.source);
              const tgt = nodeMap.get(edge.target);
              if (!src || !tgt) return null;
              const { path, midX, midY } = computeSerpentineEdgeGeometry(src, tgt, edge.id);
              const vis = getEdgeVisualState(src, tgt, edge);

              return (
                <g key={edge.id}>
                  <path
                    d={path}
                    fill="none"
                    stroke="rgba(124, 134, 255, 0.14)"
                    strokeWidth="3"
                  />
                  <path
                    d={path}
                    fill="none"
                    stroke={vis.stroke}
                    strokeWidth={vis.flowing ? "2.6" : "2"}
                    strokeOpacity={vis.opacity}
                    strokeDasharray={vis.dashed ? "7 7" : undefined}
                    className={vis.flowing ? "pipeline-beam-flowing" : undefined}
                    filter={vis.flowing ? "url(#cobaltGlowEdge)" : undefined}
                  />
                  {edge.label && (
                    <g transform={`translate(${midX}, ${midY})`}>
                      <rect
                        x="-46"
                        y="-12"
                        width="92"
                        height="24"
                        rx="12"
                        fill="#0a0c18"
                        stroke="rgba(124, 134, 255, 0.34)"
                        strokeWidth="1"
                      />
                      <text
                        textAnchor="middle"
                        dominantBaseline="central"
                        fill="#d3d7f6"
                        fontSize="11"
                        fontWeight="700"
                        fontFamily="JetBrains Mono, monospace"
                      >
                        {edge.label}
                      </text>
                    </g>
                  )}
                </g>
              );
            })}
          </svg>

          {/* Sculpted Obsidian Architectural Node Pods */}
          {nodes.map((node) => {
            const meta = NODE_STATUS_META[node.runtime.status];
            const cat = CATEGORY_META[node.category];
            const CatIcon = cat.Icon;
            const StatusIcon = meta.Icon;
            const isSelected = selectedNodeId === node.id;
            const isCore = node.category === "decision";

            return (
              <button
                key={node.id}
                ref={(el) => {
                  nodeBtnRefs.current[node.id] = el;
                }}
                type="button"
                aria-expanded={isSelected}
                aria-label={`${node.label} Node ${node.moduleCode}: ${meta.badge}`}
                onClick={() => {
                  if (node.id === "m3_clarify" && clarifications.length > 0 && onOpenClarification) {
                    setSelectedNodeId(null);
                    onOpenClarification();
                    return;
                  }
                  setSelectedNodeId((prev) => (prev === node.id ? null : node.id));
                }}
                style={{
                  left: `${node.x}px`,
                  top: `${node.y}px`,
                  width: `${NODE_WIDTH}px`,
                  height: `${NODE_HEIGHT}px`,
                  background: isCore
                    ? "linear-gradient(145deg, rgba(60, 68, 224, 0.36), rgba(14, 16, 33, 0.96))"
                    : isSelected
                      ? "linear-gradient(145deg, rgba(77, 85, 245, 0.24), rgba(14, 16, 33, 0.96))"
                      : "linear-gradient(180deg, rgba(22, 25, 48, 0.92), rgba(9, 10, 19, 0.98))",
                  borderColor: isSelected ? "#818cf8" : meta.border,
                  borderWidth: "1px",
                  opacity: node.runtime.status === "skipped" ? 0.68 : 1,
                  boxShadow: isSelected
                    ? "0 0 0 1px #818cf8, 0 12px 28px -8px rgba(99, 102, 241, 0.42)"
                    : isCore
                      ? "0 10px 24px -10px rgba(77, 85, 245, 0.22)"
                      : "0 14px 28px -18px rgba(0,0,0,0.92), inset 0 1px 0 rgba(255,255,255,0.08)",
                }}
                className={`group absolute rounded-[26px] p-4 text-left border transition-[border-color,box-shadow] duration-200 hover:border-[#60a5fa] hover:shadow-[0_0_24px_-4px_rgba(96,165,250,0.48)] flex flex-col justify-between cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)] ${
                  node.runtime.status === "running" ? "animate-stage-pulse" : ""
                }`}
              >
                {/* Top Glowing Bevel Light Crest */}
                <span
                  aria-hidden="true"
                  className="absolute -top-px left-8 right-8 h-[2.5px] rounded-full opacity-85"
                  style={{
                    background: `linear-gradient(90deg, transparent, ${cat.accent}, transparent)`,
                  }}
                />

                {/* Exact Subpixel Socket Port Connectors Locked to SVG Edges */}
                <span
                  aria-hidden="true"
                  className="pointer-events-none absolute -left-[7px] top-1/2 -translate-y-1/2 w-3 h-3 rounded-full border-2 border-[#05060d] bg-[#6366f1] z-10"
                />
                <span
                  aria-hidden="true"
                  className="pointer-events-none absolute -right-[7px] top-1/2 -translate-y-1/2 w-3 h-3 rounded-full border-2 border-[#05060d] bg-[#818cf8] z-10"
                />
                <span
                  aria-hidden="true"
                  className="pointer-events-none absolute left-1/2 -top-[7px] -translate-x-1/2 w-3 h-3 rounded-full border-2 border-[#05060d] bg-[#4d55f5] z-10"
                />
                <span
                  aria-hidden="true"
                  className="pointer-events-none absolute left-1/2 -bottom-[7px] -translate-x-1/2 w-3 h-3 rounded-full border-2 border-[#05060d] bg-[#4d55f5] z-10"
                />

                <div className="flex items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-2 text-[10px] font-mono font-bold text-[#9ca2c2]">
                    <span
                      className="w-8 h-8 rounded-full inline-flex items-center justify-center border border-white/15 shadow-inner"
                      style={{
                        background: isCore
                          ? "linear-gradient(135deg, #4d55f5, #818cf8)"
                          : `radial-gradient(circle at 30% 20%, ${cat.accent}33, #111428)`,
                        color: "#ffffff",
                      }}
                    >
                      <CatIcon className="w-3.5 h-3.5" aria-hidden="true" />
                    </span>
                    NODE {node.moduleCode}
                  </span>

                  <span
                    className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[9px] font-extrabold"
                    style={{ backgroundColor: meta.bg, color: meta.fg }}
                  >
                    <StatusIcon
                      className={`w-2.5 h-2.5 ${node.runtime.status === "running" ? "animate-spin motion-reduce:animate-none" : ""}`}
                      aria-hidden="true"
                    />
                    {meta.badge}
                  </span>
                </div>

                <div className="pl-0.5">
                  <div className="text-sm font-extrabold text-white group-hover:text-[var(--primary-glow)] transition truncate">
                    {node.label}
                  </div>
                  <div className="text-[11px] text-[#8f96b8] truncate mt-0.5">
                    {node.runtime.summary}
                  </div>
                </div>
              </button>
            );
          })}
          </div>
        </div>

        {/* Anchored Node Inspector Overlay positioned cleanly on the clicked node */}
        {selectedNode && (
          <div
            style={
              anchorPos
                ? { left: `${anchorPos.leftPx}px`, top: `${anchorPos.topPx}px` }
                : undefined
            }
            className="sm:absolute z-40 p-4 sm:p-0 w-full sm:w-[396px] max-w-full"
          >
            <NodeDetailDialog
              node={selectedNode}
              hasPrev={selectedIndex > 0}
              hasNext={selectedIndex < nodes.length - 1}
              onPrev={() => setSelectedNodeId(nodes[selectedIndex - 1]?.id ?? null)}
              onNext={() => setSelectedNodeId(nodes[selectedIndex + 1]?.id ?? null)}
              onClose={closeDetailDialog}
              onOpenClarification={onOpenClarification}
              hasPendingClarification={clarifications.length > 0}
              hasClarificationHistory={Boolean(clarificationRecord?.questions?.length)}
            />
          </div>
        )}
      </div>
    </section>
  );
}
