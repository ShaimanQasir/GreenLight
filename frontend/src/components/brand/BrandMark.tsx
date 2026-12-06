import { useId } from "react";

interface BrandMarkProps {
  compact?: boolean;
  size?: "sm" | "md";
  navCurved?: boolean;
}

export function BrandMark({ compact = false, size = "md", navCurved = false }: BrandMarkProps) {
  const glowId = useId();
  const iconBox = navCurved
    ? size === "sm"
      ? "w-10 h-9 rounded-l-full rounded-r-xl pl-0.5"
      : "w-11 h-10 rounded-l-full rounded-r-xl pl-0.5"
    : size === "sm"
      ? "w-9 h-9 rounded-xl"
      : "w-10 h-10 rounded-xl";

  const wrapperBox = navCurved
    ? "shrink-0 inline-flex items-center justify-center"
    : "w-11 h-11 shrink-0 inline-flex items-center justify-center";

  return (
    <span className="inline-flex items-center select-none">
      <span className={wrapperBox}>
        <span
          data-testid="brand-mark-badge"
          className={`${iconBox} inline-flex items-center justify-center transition-transform duration-300 group-hover:scale-105`}
          style={{
            background: "radial-gradient(125% 125% at 28% 14%, #1e40af 0%, #111c4d 58%, #090e26 100%)",
            color: "#ffffff",
            border: "1px solid rgba(96, 165, 250, 0.55)",
            boxShadow:
              "inset 0 1px 0 rgba(255,255,255,0.38), inset 0 0 12px rgba(52,211,153,0.18), 0 0 18px -4px rgba(52, 211, 153, 0.36), 0 0 20px -5px rgba(59, 130, 246, 0.72)",
          }}
          aria-hidden="true"
        >
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none">
            <defs>
              <radialGradient id={glowId} cx="50%" cy="50%" r="50%">
                <stop offset="0%" stopColor="#34d399" stopOpacity="0.65" />
                <stop offset="100%" stopColor="#10b981" stopOpacity="0" />
              </radialGradient>
            </defs>
            {/* Luminous emerald beacon aura */}
            <circle cx="11.6" cy="12" r="5.6" fill={`url(#${glowId})`} />
            {/* Architectural G aperture framing the green light */}
            <path
              d="M17.2 7.1A7.2 7.2 0 1 0 19.2 12H14.5"
              stroke="#f8fafc"
              strokeWidth="2.2"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
            {/* Illuminated Greenlight core */}
            <circle cx="11.6" cy="12" r="2.75" fill="#34d399" />
            <circle cx="10.85" cy="11.25" r="0.9" fill="#d1fae5" fillOpacity="0.95" />
          </svg>
        </span>
      </span>

      <span
        className={`flex flex-col leading-none overflow-hidden whitespace-nowrap transition-all duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] ${
          compact ? "max-w-0 opacity-0 -translate-x-2" : "max-w-[160px] opacity-100 translate-x-0 pl-1.5"
        }`}
      >
        <span className="font-extrabold text-sm tracking-tight text-[#f4f6ff]">
          Greenlight
        </span>
        <span className="text-[10px] font-semibold tracking-wider uppercase text-[#8f96b8] mt-0.5">
          Venture Intelligence
        </span>
      </span>
    </span>
  );
}
