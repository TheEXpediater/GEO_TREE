import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { useLocation } from "react-router-dom";

import { useAuth, isAdminRole } from "@/auth/AuthContext";

import { HelpOverlays } from "./HelpOverlays";
import { readOnboardingState, writeOnboardingState } from "./onboardingStorage";

interface HelpState {
  guideOpen: boolean;
  openGuide: () => void;
  closeGuide: () => void;
  welcomeOpen: boolean;
  closeWelcome: (choice?: "explored" | "skip" | "hidden") => void;
  openWelcome: () => void;
  tourActive: boolean;
  tourIndex: number;
  setTourIndex: (index: number) => void;
  startTour: () => void;
  finishTour: () => void;
  stopTour: () => void;
}

const HelpContext = createContext<HelpState | null>(null);

export function HelpProvider({ children }: { children: ReactNode }) {
  const { user, isInitializing } = useAuth();
  const location = useLocation();
  const account = user?.email ?? "";
  const role = user?.role;
  const [welcomeOpen, setWelcomeOpen] = useState(false);
  const [guideOpen, setGuideOpen] = useState(false);
  const [tourActive, setTourActive] = useState(false);
  const [tourIndex, setTourIndex] = useState(0);

  useEffect(() => {
    setTourActive(false);
    setTourIndex(0);
    setGuideOpen(false);
    setWelcomeOpen(false);
  }, [account, isInitializing, role, user]);

  useEffect(() => {
    if (isInitializing || !user || !isAdminRole(role) || location.pathname !== "/") {
      setWelcomeOpen(false);
      return;
    }
    if (!readOnboardingState(account, role)) {
      // Persist when first presented so refreshes and subsequent logins do not reopen it.
      writeOnboardingState(account, role, "introduced");
      setWelcomeOpen(true);
    } else {
      setWelcomeOpen(false);
    }
  }, [account, isInitializing, location.pathname, role, user]);

  const closeGuide = useCallback(() => setGuideOpen(false), []);
  const openGuide = useCallback(() => setGuideOpen(true), []);
  const closeWelcome = useCallback((choice: "explored" | "skip" | "hidden" = "skip") => {
    if (account && isAdminRole(role)) writeOnboardingState(account, role, choice === "skip" ? "introduced" : choice);
    setWelcomeOpen(false);
  }, [account, role]);
  const openWelcome = useCallback(() => { setWelcomeOpen(true); }, []);
  const startTour = useCallback(() => {
    if (account && isAdminRole(role) && !readOnboardingState(account, role)) writeOnboardingState(account, role, "introduced");
    setWelcomeOpen(false);
    setGuideOpen(false);
    setTourIndex(0);
    setTourActive(true);
  }, [account, role]);
  const stopTour = useCallback(() => setTourActive(false), []);
  const finishTour = useCallback(() => {
    if (account && isAdminRole(role)) writeOnboardingState(account, role, "completed");
    setTourActive(false);
  }, [account, role]);

  const value = useMemo(() => ({ guideOpen, openGuide, closeGuide, welcomeOpen, closeWelcome, openWelcome, tourActive, tourIndex, setTourIndex, startTour, finishTour, stopTour }), [guideOpen, openGuide, closeGuide, welcomeOpen, closeWelcome, openWelcome, tourActive, tourIndex, startTour, finishTour, stopTour]);

  return (
    <HelpContext.Provider value={value}>
      {children}
      <HelpOverlays />
    </HelpContext.Provider>
  );
}

export function useHelp() {
  const value = useContext(HelpContext);
  if (!value) throw new Error("useHelp must be used inside <HelpProvider>.");
  return value;
}
