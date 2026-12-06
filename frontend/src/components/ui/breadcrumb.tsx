import type { ComponentProps, ReactNode } from "react";
import { Link } from "react-router-dom";
import { ChevronRight } from "lucide-react";

export function Breadcrumb({ className = "", ...props }: ComponentProps<"nav">) {
  return <nav aria-label="breadcrumb" className={className} {...props} />;
}

export function BreadcrumbList({ className = "", ...props }: ComponentProps<"ol">) {
  return (
    <ol
      className={`flex flex-wrap items-center gap-1.5 break-words text-[11px] font-medium text-[#8f96b8] sm:gap-2 ${className}`}
      {...props}
    />
  );
}

export function BreadcrumbItem({ className = "", ...props }: ComponentProps<"li">) {
  return <li className={`inline-flex items-center gap-1.5 ${className}`} {...props} />;
}

export function BreadcrumbLink({
  to,
  children,
  className = "",
}: {
  to: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <Link
      to={to}
      className={`transition-colors hover:text-[#60a5fa] focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-[#60a5fa] rounded ${className}`}
    >
      {children}
    </Link>
  );
}

export function BreadcrumbPage({ className = "", ...props }: ComponentProps<"span">) {
  return (
    <span
      aria-current="page"
      className={`font-semibold text-[#dbeafe] ${className}`}
      {...props}
    />
  );
}

export function BreadcrumbSeparator({ children, className = "", ...props }: ComponentProps<"li">) {
  return (
    <li
      role="presentation"
      aria-hidden="true"
      className={`text-[#5d658a] inline-flex items-center ${className}`}
      {...props}
    >
      {children ?? <ChevronRight className="w-3 h-3" aria-hidden="true" />}
    </li>
  );
}
