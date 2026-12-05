import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { useLocation } from "react-router-dom";

import { useAuth, isAdminRole } from "@/auth/AuthContext";

import { HelpOverlays } from "./HelpOverlays";
import { readOnboardingState, skipForSession, wasSkippedThisSession, writeOnboardingState } from "./onboardingStorage";

interface HelpState {
  guideOpen: boolean;
  openGuide: () => void;
  closeGuide: () => void;
  welcomeOpen: boolean;
  closeWelcome: (choice?: "explored" | "skip" | "hidden") => void;
  openWelcome: () => void;
  tourActive: boolean;
  startTour: () => void;
  finishTour: () => void;
  stopTour: () => void;
}

const HelpContext = createContext<HelpState | null>(null);

export function HelpProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const location = useLocation();
  const account = user?.email ?? "";
  const [welcomeOpen, setWelcomeOpen] = useState(false);
  const [guideOpen, setGuideOpen] = useState(false);
  const [tourActive, setTourActive] = useState(false);
  const [accountKey, setAccountKey] = useState(account);
  const [tourIndex, setTourIndex] = useState(0);

  useEffect(() => {
    setAccountKey(account);
    setWelcomeOpen(Boolean(account && isAdminRole(user?.role) && !readOnboardingState(account) && !wasSkippedThisSession(account)));
    setTourActive(false);
  }, [account, user?.role]);

  useEffect(() => {
    if (!tourActive || !accountKey) return;
    try { sessionStorage.setItem(`vane:onboarding-tour:${encodeURIComponent(accountKey.toLowerCase())}`, String(tourIndex)); } catch { /* Optional session persistence. */ }
  }, [accountKey, tourActive, tourIndex]);

  const closeGuide = useCallback(() => setGuideOpen(false), []);
  const openGuide = useCallback(() => setGuideOpen(true), []);
  const closeWelcome = useCallback((choice: "explored" | "skip" | "hidden" = "skip") => {
    if (accountKey) {
      if (choice === "skip") skipForSession(accountKey);
      else writeOnboardingState(accountKey, choice);
    }
    setWelcomeOpen(false);
  }, [accountKey]);
  const openWelcome = useCallback(() => { setWelcomeOpen(true); }, []);
  const startTour = useCallback(() => {
    setWelcomeOpen(false);
    setGuideOpen(false);
    setTourIndex(0);
    setTourActive(true);
  }, []);
  const stopTour = useCallback(() => setTourActive(false), []);
  const finishTour = useCallback(() => {
    if (accountKey) writeOnboardingState(accountKey, "completed");
    setTourActive(false);
  }, [accountKey]);

  const value = useMemo(() => ({ guideOpen, openGuide, closeGuide, welcomeOpen, closeWelcome, openWelcome, tourActive, startTour, finishTour, stopTour }), [guideOpen, openGuide, closeGuide, welcomeOpen, closeWelcome, openWelcome, tourActive, startTour, finishTour, stopTour]);

  return (
    <HelpContext.Provider value={value}>
      {children}
      <HelpOverlays tourIndex={tourIndex} setTourIndex={setTourIndex} locationKey={`${location.pathname}${location.search}`} />
    </HelpContext.Provider>
  );
}

export function useHelp() {
  const value = useContext(HelpContext);
  if (!value) throw new Error("useHelp must be used inside <HelpProvider>.");
  return value;
}

