import { cn } from "@/lib/cn";

export function Wordmark({ inverse = false, className }: { inverse?: boolean; className?: string }) {
  return (
    <img src="/vane-logo-transparent.png" alt="VANE Admin" className={cn("h-auto w-40 max-w-full object-contain", inverse && "brightness-0 invert", className)} />
  );
}
