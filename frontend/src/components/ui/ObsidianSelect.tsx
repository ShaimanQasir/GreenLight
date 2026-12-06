import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";
import { Check, ChevronDown } from "lucide-react";

export interface ObsidianSelectOption {
  value: string;
  label: string;
  dotColor?: string;
}

interface ObsidianSelectProps {
  value: string;
  onChange: (nextValue: string) => void;
  options: ObsidianSelectOption[];
  placeholder?: string;
  ariaLabel: string;
  className?: string;
  size?: "sm" | "md";
}

/** Custom accessible dark-obsidian dropdown with electric-blue glow focus and portal-free menu. */
export function ObsidianSelect({
  value,
  onChange,
  options,
  placeholder = "Select option",
  ariaLabel,
  className = "",
  size = "md",
}: ObsidianSelectProps) {
  const [open, setOpen] = useState(false);
  const [activeIdx, setActiveIdx] = useState(() =>
    Math.max(
      0,
      options.findIndex((o) => o.value === value),
    ),
  );
  const containerRef = useRef<HTMLDivElement>(null);
  const listboxId = useId();

  const selectedOption = options.find((o) => o.value === value);
  const triggerHeight = size === "sm" ? "h-8 text-[11px] px-2.5" : "h-10 text-xs px-3.5";

  useEffect(() => {
    if (!open) return;
    function handleOutsideClick(e: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", handleOutsideClick);
    return () => document.removeEventListener("mousedown", handleOutsideClick);
  }, [open]);

  function handleToggle() {
    const idx = options.findIndex((o) => o.value === value);
    if (idx >= 0) setActiveIdx(idx);
    setOpen((prev) => !prev);
  }

  function commitOption(opt: ObsidianSelectOption) {
    onChange(opt.value);
    setOpen(false);
  }

  function handleKeyDown(e: KeyboardEvent<HTMLButtonElement>) {
    if (e.key === "Escape") {
      setOpen(false);
      return;
    }
    if (e.key === "ArrowDown") {
      e.preventDefault();
      if (!open) {
        setOpen(true);
        return;
      }
      setActiveIdx((prev) => (prev + 1) % Math.max(1, options.length));
      return;
    }
    if (e.key === "ArrowUp") {
      e.preventDefault();
      if (!open) {
        setOpen(true);
        return;
      }
      setActiveIdx((prev) => (prev - 1 + options.length) % Math.max(1, options.length));
      return;
    }
    if ((e.key === "Enter" || e.key === " ") && open && options[activeIdx]) {
      e.preventDefault();
      commitOption(options[activeIdx]);
    }
  }

  return (
    <div ref={containerRef} className={`relative ${className}`}>
      <button
        type="button"
        role="combobox"
        aria-label={ariaLabel}
        aria-expanded={open}
        aria-controls={listboxId}
        aria-haspopup="listbox"
        onClick={handleToggle}
        onKeyDown={handleKeyDown}
        className={`w-full ${triggerHeight} rounded-xl border bg-[#060812] text-white font-semibold flex items-center justify-between gap-2 transition-all duration-200 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary-glow)] ${
          open
            ? "border-[#60a5fa] shadow-[0_0_16px_-4px_rgba(59,130,246,0.58)]"
            : "border-[var(--border)] hover:border-[var(--border-strong)]"
        }`}
      >
        <span className="inline-flex items-center gap-2 min-w-0 truncate">
          {selectedOption?.dotColor && (
            <span
              aria-hidden="true"
              className="w-2 h-2 rounded-full shrink-0"
              style={{ backgroundColor: selectedOption.dotColor }}
            />
          )}
          <span className="truncate">{selectedOption ? selectedOption.label : placeholder}</span>
        </span>
        <ChevronDown
          className={`w-3.5 h-3.5 text-[#60a5fa] shrink-0 transition-transform duration-200 ${
            open ? "rotate-180" : ""
          }`}
          aria-hidden="true"
        />
      </button>

      {open && (
        <ul
          id={listboxId}
          role="listbox"
          aria-label={ariaLabel}
          className="absolute left-0 right-0 top-[calc(100%+6px)] z-50 max-h-60 overflow-y-auto rounded-xl border border-[#60a5fa]/45 bg-[#080b18]/98 backdrop-blur-xl p-1 shadow-[0_18px_40px_-10px_rgba(0,0,0,0.94),0_0_22px_-6px_rgba(59,130,246,0.4)] animate-scale-in [scrollbar-width:thin] [scrollbar-color:rgba(96,165,250,0.35)_transparent]"
        >
          {options.map((opt, idx) => {
            const selected = opt.value === value;
            const highlighted = idx === activeIdx;
            return (
              <li key={opt.value || `__opt_${idx}`} role="none">
                <button
                  type="button"
                  role="option"
                  aria-selected={selected}
                  onMouseEnter={() => setActiveIdx(idx)}
                  onClick={() => commitOption(opt)}
                  className={`w-full px-2.5 py-2 rounded-lg text-left text-xs font-medium flex items-center justify-between gap-2 transition-colors cursor-pointer ${
                    selected
                      ? "bg-[#2563eb]/28 text-white font-semibold"
                      : highlighted
                        ? "bg-white/[0.06] text-white"
                        : "text-[#cbd0ee] hover:bg-white/[0.05] hover:text-white"
                  }`}
                >
                  <span className="inline-flex items-center gap-2 min-w-0 truncate">
                    {opt.dotColor && (
                      <span
                        aria-hidden="true"
                        className="w-2 h-2 rounded-full shrink-0"
                        style={{ backgroundColor: opt.dotColor }}
                      />
                    )}
                    <span className="truncate">{opt.label}</span>
                  </span>
                  {selected && (
                    <Check className="w-3.5 h-3.5 text-[#60a5fa] shrink-0" aria-hidden="true" />
                  )}
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
