import { create } from "zustand";
import { toast } from "../components/ui/sonner";
import type {
  AgentOpsSummary,
  EvidenceItem,
  IdeaSummary,
  VerdictResult,
} from "../types/domain";
import type { RunTraceSummary } from "../types/workflow";

export interface ClarificationPrompt {
  key: string;
  question: string;
  dimension: string;
  rationale: string;
}

export interface ApprovalPrompt {
  action: string;
  estimated_cost_usd: number;
  message: string;
}

export interface DiscoverCard {
  idea_id: string;
  title: string;
  pitch_text: string;
  verdict: VerdictResult;
}

export interface ClarificationRecord {
  runId: string;
  questions: ClarificationPrompt[];
  answers: Record<string, string>;
}

export interface WorkspaceState {
  statusMsg: string;
  errorMsg: string;
  activeRunId: string | null;
  activeIdeaId: string | null;
  activeVerdict: VerdictResult | null;
  validateEvidence: EvidenceItem[];
  scoutEvidence: EvidenceItem[];
  scoutCounts: Record<string, number>;
  runTrace: RunTraceSummary | null;
  cacheHit: boolean;
  clarifications: ClarificationPrompt[];
  clarificationRecord: ClarificationRecord | null;
  approvalPrompt: ApprovalPrompt | null;
  discoverList: DiscoverCard[];
  droppedIdeas: Array<{ title: string; reason: string }>;
  debateLog: Array<Record<string, unknown>>;
  ideasHistory: IdeaSummary[];
  compareA: VerdictResult | null;
  compareB: VerdictResult | null;
  opsSummary: AgentOpsSummary | null;
  sseEvents: string[];
  sseActive: boolean;
  setStatusMsg: (msg: string, opts?: { toastId?: string | number; silent?: boolean }) => void;
  setErrorMsg: (msg: string, opts?: { toastId?: string | number; silent?: boolean }) => void;
  setRunContext: (patch: Partial<Omit<WorkspaceState, "resetWorkspace">>) => void;
  appendSseEvent: (ev: string) => void;
  resetWorkspace: () => void;
}

const INITIAL_WORKSPACE = {
  statusMsg: "",
  errorMsg: "",
  activeRunId: null,
  activeIdeaId: null,
  activeVerdict: null,
  validateEvidence: [] as EvidenceItem[],
  scoutEvidence: [] as EvidenceItem[],
  scoutCounts: {} as Record<string, number>,
  runTrace: null as RunTraceSummary | null,
  cacheHit: false,
  clarifications: [] as ClarificationPrompt[],
  clarificationRecord: null as ClarificationRecord | null,
  approvalPrompt: null as ApprovalPrompt | null,
  discoverList: [] as DiscoverCard[],
  droppedIdeas: [] as Array<{ title: string; reason: string }>,
  debateLog: [] as Array<Record<string, unknown>>,
  ideasHistory: [] as IdeaSummary[],
  compareA: null as VerdictResult | null,
  compareB: null as VerdictResult | null,
  opsSummary: null as AgentOpsSummary | null,
  sseEvents: [] as string[],
  sseActive: false,
};

export const useWorkspaceStore = create<WorkspaceState>()((set) => ({
  ...INITIAL_WORKSPACE,
  setStatusMsg: (statusMsg, opts) => {
    set({ statusMsg });
    if (statusMsg && !opts?.silent) {
      toast.success(statusMsg, opts?.toastId ? { id: opts.toastId, duration: 5000 } : undefined);
    }
  },
  setErrorMsg: (errorMsg, opts) => {
    set({ errorMsg });
    if (errorMsg && !opts?.silent) {
      toast.error(errorMsg, opts?.toastId ? { id: opts.toastId, duration: 6000 } : undefined);
    }
  },
  setRunContext: (patch) => set((state) => ({ ...state, ...patch })),
  appendSseEvent: (ev) => set((state) => ({ sseEvents: [...state.sseEvents, ev] })),
  resetWorkspace: () => {
    toast.dismiss();
    set({ ...INITIAL_WORKSPACE });
  },
}));
