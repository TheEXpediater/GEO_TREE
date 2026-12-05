const VERSION = "v1";

function identityKey(account: string) {
  // The current authenticated session exposes email, but no immutable account ID.
  return encodeURIComponent(account.trim().toLocaleLowerCase("en-US"));
}

export function onboardingKey(account: string) {
  return `vane:onboarding:${VERSION}:${identityKey(account)}`;
}

export function readOnboardingState(account: string): "completed" | "explored" | "hidden" | null {
  try {
    const value = localStorage.getItem(onboardingKey(account));
    return value === "completed" || value === "explored" || value === "hidden" ? value : null;
  } catch { return null; }
}

export function writeOnboardingState(account: string, value: "completed" | "explored" | "hidden") {
  try { localStorage.setItem(onboardingKey(account), value); } catch { /* Browser privacy settings may disable storage. */ }
}

export function wasSkippedThisSession(account: string) {
  try { return sessionStorage.getItem(`${onboardingKey(account)}:skipped`) === "1"; } catch { return false; }
}

export function skipForSession(account: string) {
  try { sessionStorage.setItem(`${onboardingKey(account)}:skipped`, "1"); } catch { /* Session storage is optional. */ }
}
