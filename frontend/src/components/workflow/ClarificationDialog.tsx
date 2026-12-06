import { useEffect, useRef, type FormEvent } from "react";
import { CheckCircle2, GitBranch, Loader2, X } from "lucide-react";
import type { ClarificationPrompt, ClarificationRecord } from "../../store/workspaceStore";

interface ClarificationDialogProps {
  open: boolean;
  clarifications: ClarificationPrompt[];
  answers: Record<string, string>;
  submittedRecord?: ClarificationRecord | null;
  busy: boolean;
  onChangeAnswer: (key: string, value: string) => void;
  onSubmit: () => Promise<void> | void;
  onClose: () => void;
}

/** Separate modal dialog for NODE 03 Scope Clarifier Q&A; closable and reopenable from Node 03. */
export function ClarificationDialog({
  open,
  clarifications,
  answers,
  submittedRecord,
  busy,
  onChangeAnswer,
  onSubmit,
  onClose,
}: ClarificationDialogProps) {
  const closeBtnRef = useRef<HTMLButtonElement | null>(null);
  const firstInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (!open) return;
    if (clarifications.length > 0) {
      firstInputRef.current?.focus();
    } else {
      closeBtnRef.current?.focus();
    }
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onClose();
      }
    };
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [open, clarifications.length, onClose]);

  if (!open) return null;

  const isPending = clarifications.length > 0;
  const activeQuestions = isPending ? clarifications : submittedRecord?.questions ?? [];

  async function handleFormSubmit(e: FormEvent) {
    e.preventDefault();
    if (busy || !isPending) return;
    await onSubmit();
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80"
      role="presentation"
      onClick={onClose}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Quick Scope Clarification"
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-lg rounded-3xl bg-[#0a0c17] border border-[#3b4578] p-6 shadow-[0_28px_70px_-14px_rgba(0,0,0,0.98),0_0_0_1px_rgba(96,165,250,0.22)] space-y-5 text-xs animate-scale-in"
      >
        <div className="flex items-start justify-between gap-3">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-lg text-[10px] font-mono font-bold bg-[#171a33] text-[#93c5fd] border border-[var(--border)]">
                <GitBranch className="w-3 h-3" aria-hidden="true" />
                NODE 03 · SCOPE CLARIFIER
              </span>
              {isPending ? (
                <span className="px-2.5 py-0.5 rounded-full text-[10px] font-extrabold bg-[var(--verdict-pivot-bg)] text-[var(--verdict-pivot)]">
                  INPUT NEEDED
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-extrabold bg-[var(--verdict-go-bg)] text-[var(--verdict-go)]">
                  <CheckCircle2 className="w-3 h-3" aria-hidden="true" />
                  RESOLVED
                </span>
              )}
            </div>
            <h3 className="text-base font-extrabold text-white">Quick Scope Clarification</h3>
            <p className="text-[#8f96b8] leading-relaxed">
              {isPending
                ? "A couple of missing gate parameters affect feasibility & audience fit. Complete below or close and reopen anytime via Node 03."
                : "Submitted clarification parameters applied to this validation run."}
            </p>
          </div>

          <button
            ref={closeBtnRef}
            type="button"
            aria-label="Close clarification dialog"
            onClick={onClose}
            className="p-2 rounded-xl border border-[var(--border)] bg-[#080912] text-[#969cb8] hover:text-white transition cursor-pointer shrink-0"
          >
            <X className="w-4 h-4" aria-hidden="true" />
          </button>
        </div>

        {isPending ? (
          <form onSubmit={handleFormSubmit} className="space-y-4">
            <div className="space-y-3.5 max-h-[48vh] overflow-y-auto pr-1">
              {activeQuestions.map((q, idx) => (
                <div
                  key={q.key}
                  className="p-3.5 rounded-2xl bg-[#070811] border border-[var(--border)] space-y-2"
                >
                  <div className="flex items-center justify-between gap-2">
                    <label
                      htmlFor={`clarify-input-${q.key}`}
                      className="font-bold text-white leading-snug"
                    >
                      {q.question}
                    </label>
                    <span className="px-2 py-0.5 rounded-full text-[10px] font-mono font-bold bg-[#14172b] text-[#93c5fd] shrink-0">
                      {q.dimension.replace("_", " ")}
                    </span>
                  </div>
                  <p className="text-[11px] text-[#8f96b8]">{q.rationale}</p>
                  <input
                    ref={idx === 0 ? firstInputRef : undefined}
                    id={`clarify-input-${q.key}`}
                    required
                    disabled={busy}
                    placeholder={`Enter ${q.key.replace(/_/g, " ")}`}
                    value={answers[q.key] || ""}
                    onChange={(e) => onChangeAnswer(q.key, e.target.value)}
                    className="w-full h-10 px-3.5 rounded-xl border border-[var(--border)] bg-[#06070d] text-xs font-medium text-white placeholder:text-[#6f779c] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)] disabled:opacity-60"
                  />
                </div>
              ))}
            </div>

            <div className="pt-2 border-t border-[var(--border)] flex flex-wrap items-center justify-between gap-2.5">
              <button
                type="button"
                onClick={onClose}
                className="btn-glass-pill h-10 px-4 rounded-full font-bold cursor-pointer"
              >
                Close (Reopen via Node 03)
              </button>
              <button
                type="submit"
                disabled={busy}
                className="btn-cobalt-glow h-10 px-5 rounded-full font-bold inline-flex items-center gap-2 cursor-pointer disabled:opacity-60"
              >
                {busy && <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />}
                {busy ? "Resuming Validation..." : "Save & Continue Validation"}
              </button>
            </div>
          </form>
        ) : (
          <div className="space-y-3">
            {activeQuestions.length > 0 ? (
              activeQuestions.map((q) => (
                <div
                  key={q.key}
                  className="p-3.5 rounded-2xl bg-[#070811] border border-[var(--border)] space-y-1"
                >
                  <div className="text-[11px] text-[#8f96b8]">{q.question}</div>
                  <div className="font-mono font-bold text-white">
                    {submittedRecord?.answers[q.key] || "(confirmed from brief)"}
                  </div>
                </div>
              ))
            ) : (
              <div className="p-3.5 rounded-2xl bg-[#070811] border border-[var(--border)] text-[#cbd0ee]">
                Target user and MVP hours were already supplied in the brief, so no pause was required.
              </div>
            )}
            <div className="pt-2 border-t border-[var(--border)] flex justify-end">
              <button
                type="button"
                onClick={onClose}
                className="btn-cobalt-glow h-9 px-5 rounded-full font-bold cursor-pointer"
              >
                Done
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
