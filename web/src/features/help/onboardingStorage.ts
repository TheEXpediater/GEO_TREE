import type { Role } from "@/api/types";

export type OnboardingState = "introduced" | "completed" | "explored" | "hidden";
const VERSION = "v2";

export function onboardingKey(account: string, role: Role | null | undefined) {
  const identity = encodeURIComponent(account.trim().toLocaleLowerCase("en-US"));
  return `vane:onboarding:${VERSION}:${identity}:${role ?? "unknown"}`;
}

export function readOnboardingState(account: string, role: Role | null | undefined): OnboardingState | null {
  try {
    const value = localStorage.getItem(onboardingKey(account, role));
    return value === "introduced" || value === "completed" || value === "explored" || value === "hidden" ? value : null;
  } catch { return null; }
}

export function writeOnboardingState(account: string, role: Role | null | undefined, value: OnboardingState) {
  try { localStorage.setItem(onboardingKey(account, role), value); } catch { /* Optional browser storage. */ }
}
