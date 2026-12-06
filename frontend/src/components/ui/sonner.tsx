import { CircleCheck, Info, Loader2, OctagonX, TriangleAlert } from "lucide-react";
import { Toaster as Sonner, toast, type ToasterProps } from "sonner";

/** Dark obsidian + electric-blue themed shadcn/ui Sonner toaster positioned cleanly clear of LiveAgentDock. */
export function Toaster({ ...props }: ToasterProps) {
  return (
    <Sonner
      theme="dark"
      position="top-right"
      offset={{ top: 80, right: 20 }}
      visibleToasts={4}
      duration={5000}
      closeButton
      style={{ zIndex: 99999 }}
      icons={{
        success: <CircleCheck className="w-4 h-4 text-[#34d399]" aria-hidden="true" />,
        info: <Info className="w-4 h-4 text-[#60a5fa]" aria-hidden="true" />,
        warning: <TriangleAlert className="w-4 h-4 text-[#fbbf24]" aria-hidden="true" />,
        error: <OctagonX className="w-4 h-4 text-[#fb7185]" aria-hidden="true" />,
        loading: <Loader2 className="w-4 h-4 text-[#60a5fa] animate-spin" aria-hidden="true" />,
      }}
      toastOptions={{
        style: {
          background:
            "linear-gradient(180deg, rgba(16, 20, 42, 0.96) 0%, rgba(8, 10, 22, 0.98) 100%)",
          border: "1px solid rgba(96, 165, 250, 0.42)",
          color: "#f4f6ff",
          borderRadius: "16px",
          backdropFilter: "blur(16px)",
          boxShadow:
            "0 18px 42px -14px rgba(0, 0, 0, 0.92), 0 0 18px -5px rgba(59, 130, 246, 0.42)",
        },
        classNames: {
          title: "text-xs font-bold tracking-tight text-white",
          description: "text-[11px] text-[#9ca4c4]",
          closeButton:
            "!bg-[#0b0e1e] !border-[rgba(96,165,250,0.35)] !text-[#cbd0ee] hover:!text-white hover:!border-[#60a5fa]",
        },
      }}
      {...props}
    />
  );
}

export { toast };
