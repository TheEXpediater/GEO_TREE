import { cn } from "@/lib/cn";

/** Vane mark: a compact V with a restrained central leaf vein. */
export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 64 64" className={cn("h-9 w-9", className)} aria-hidden>
      <rect width="64" height="64" rx="14" fill="#182B27" />
      <path d="M13 15h10l9 27 9-27h10L35 52H29L13 15Z" fill="#F6F4ED" />
      <path d="m24 19 8 25 8-25M32 44v7" fill="none" stroke="#A8B99A" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function Wordmark({ inverse = false, subtitle = "Tamarind Admin" }: { inverse?: boolean; subtitle?: string }) {
  return (
    <span className="flex items-center gap-2.5">
      <LogoMark />
      <span className="leading-tight">
        <span className={cn("block text-[15px] font-semibold tracking-tight", inverse ? "text-cream" : "text-forest")}>Vane</span>
        <span className={cn("block text-2xs font-medium uppercase tracking-[0.16em]", inverse ? "text-cream/60" : "text-clay")}>{subtitle}</span>
      </span>
    </span>
  );
}
