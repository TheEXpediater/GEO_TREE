import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { Link, MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

const auth = vi.hoisted(() => ({ user: null as null | { email: string; displayName: string; role: string | null } }));
vi.mock("@/auth/AuthContext", () => ({
  useAuth: () => ({ user: auth.user }),
  isAdminRole: (role: string | null) => role === "ADMIN" || role === "SUPER_ADMIN",
  isSuperAdminRole: (role: string | null) => role === "SUPER_ADMIN",
}));

import { ContextualHelp } from "@/features/help/HelpOverlays";
import { HelpCenterPage } from "@/features/help/HelpCenterPage";
import { HelpProvider, useHelp } from "@/features/help/HelpProvider";
import { getPageGuide, PAGE_GUIDES, TOUR_STEPS } from "@/features/help/helpContent";
import { onboardingKey, readOnboardingState, skipForSession, wasSkippedThisSession, writeOnboardingState } from "@/features/help/onboardingStorage";
import { AppShell } from "@/layouts/AppShell";
import { App } from "@/App";

function TourControls() {
  const { startTour } = useHelp();
  return <button onClick={startTour}>Replay tour</button>;
}

function TourTarget({ include = true }: { include?: boolean }) {
  const location = useLocation();
  const route = location.pathname === "/" ? "dashboard-geotagging"
    : location.pathname === "/trees" ? "tree-records"
    : location.pathname === "/trees/map" ? "tree-map"
    : location.pathname === "/assessments" ? "assessments"
    : location.pathname === "/ai-model" ? new URLSearchParams(location.search).get("tab") === "models" ? "models" : "classifiers"
    : location.pathname === "/mobile" ? "mobile-settings"
    : location.pathname === "/users" ? "users" : "activity";
  return <main>{include ? <div data-tour={route}>Live target</div> : null}<ContextualHelp /><TourControls /><Link to="/help">Help Center</Link></main>;
}

function renderHelp(path = "/", includeTarget = true) {
  return render(<MemoryRouter initialEntries={[path]}><HelpProvider><Routes><Route path="/help" element={<><TourTarget include={includeTarget} /><HelpCenterPage /></>} /><Route path="*" element={<TourTarget include={includeTarget} />} /></Routes></HelpProvider></MemoryRouter>);
}

afterEach(() => {
  localStorage.clear();
  sessionStorage.clear();
  auth.user = { email: "admin@example.test", displayName: "Admin", role: "ADMIN" };
});

describe("help route registry", () => {
  it("routes the removed Tags page to the protected not-found state", () => {
    auth.user = { email: "admin@example.test", displayName: "Admin", role: "ADMIN" };
    render(<MemoryRouter initialEntries={["/tags"]}><App /></MemoryRouter>);
    fireEvent.click(screen.getByRole("button", { name: "Skip for Now" }));
    expect(screen.getByText("Page not found")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /^Tags$/ })).not.toBeInTheDocument();
  });

  it("maps every current and requested page to a page-specific guide", () => {
    const cases = [
      ["/", "dashboard"], ["/trees", "trees"], ["/trees/map", "tree-map"], ["/trees/abc", "tree-detail"],
      ["/field-evidence/map", "evidence-map"], ["/assessments", "assessments"], ["/images", "images"],
      ["/classifiers", "classifiers"], ["/classifiers/class-1", "training-images"], ["/ai-model?tab=classifier", "classifiers"],
      ["/ai-model?tab=models", "models"], ["/models", "models"], ["/mobile?tab=release", "mobile-release"],
      ["/mobile?tab=model", "mobile-model"], ["/mobile?tab=dataset", "mobile-release"], ["/users", "users"], ["/activity", "activity"], ["/help", "help"],
    ] as const;
    for (const [url, expected] of cases) {
      const parsed = new URL(url, "https://vane.test");
      expect(getPageGuide({ pathname: parsed.pathname, search: parsed.search }).id).toBe(expected);
    }
    expect(PAGE_GUIDES).toHaveLength(16);
  });

  it("renders exactly one contextual help entry in the protected shell on every admin route", () => {
    const paths = ["/", "/trees", "/trees/map", "/trees/abc", "/field-evidence/map", "/assessments", "/images", "/classifiers", "/classifiers/leaf", "/ai-model", "/ai-model?tab=models", "/mobile", "/mobile?tab=model", "/mobile?tab=dataset", "/users", "/activity", "/help"];
    for (const path of paths) {
      const page = render(<MemoryRouter initialEntries={[path]}><Routes><Route path="*" element={<AppShell />} /></Routes></MemoryRouter>);
      fireEvent.click(screen.getByRole("button", { name: "Skip for Now" }));
      const button = screen.getByRole("button", { name: /^Help for / });
      expect(screen.getAllByRole("button", { name: /^Help for / })).toHaveLength(1);
      fireEvent.click(button);
      expect(screen.getByRole("dialog", { name: getPageGuide({ pathname: new URL(path, "https://vane.test").pathname, search: new URL(path, "https://vane.test").search }).title })).toBeInTheDocument();
      page.unmount();
      localStorage.clear();
      sessionStorage.clear();
    }
  });

  it("keeps map and detail matching order specific", () => {
    expect(getPageGuide({ pathname: "/trees/map", search: "" }).id).toBe("tree-map");
    expect(getPageGuide({ pathname: "/field-evidence/map", search: "" }).id).toBe("evidence-map");
    expect(getPageGuide({ pathname: "/classifiers/leaf", search: "" }).id).toBe("training-images");
  });

  it("keeps Dashboard help focused on geo-tagging, leaf assessment, the locked model, and activity", () => {
    const dashboard = PAGE_GUIDES.find((guide) => guide.id === "dashboard")!;
    const dashboardCopy = [dashboard.purpose, dashboard.actions, ...dashboard.steps, dashboard.reminders, dashboard.keywords].join(" ").toLowerCase();
    expect(dashboardCopy).toContain("geo-tagging");
    expect(dashboardCopy).toContain("gps accuracy");
    expect(dashboardCopy).toContain("leaf assessment");
    expect(dashboardCopy).toContain("locked");
    expect(dashboardCopy).toContain("recent activity");
    expect(dashboardCopy).not.toContain("classifier");
    expect(dashboardCopy).not.toContain("training image");
    expect(TOUR_STEPS[0].title).toContain("Geo-tagging");
    expect(TOUR_STEPS[1].title).toBe("Leaf Assessment");
  });
});

describe("onboarding preference storage", () => {
  it("uses a versioned per-account key and persists explored/hidden choices", () => {
    expect(onboardingKey("Admin@example.test")).toMatch(/^vane:onboarding:v1:/);
    expect(onboardingKey("Admin@example.test")).toBe(onboardingKey("admin@example.test"));
    expect(onboardingKey("admin@example.test")).not.toBe(onboardingKey("other@example.test"));
    writeOnboardingState("admin@example.test", "explored");
    expect(readOnboardingState("admin@example.test")).toBe("explored");
    writeOnboardingState("admin@example.test", "hidden");
    expect(readOnboardingState("admin@example.test")).toBe("hidden");
  });

  it("keeps Skip for Now in session storage without marking completion", () => {
    skipForSession("admin@example.test");
    expect(wasSkippedThisSession("admin@example.test")).toBe(true);
    expect(readOnboardingState("admin@example.test")).toBeNull();
  });
});

describe("onboarding and contextual help", () => {
  it("shows the welcome only for an eligible administrator and Explore persists", async () => {
    renderHelp();
    expect(await screen.findByRole("dialog", { name: "Welcome to VANE Admin!" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Explore on My Own" }));
    await waitFor(() => expect(screen.queryByRole("dialog", { name: "Welcome to VANE Admin!" })).not.toBeInTheDocument());
    expect(readOnboardingState("admin@example.test")).toBe("explored");
  });

  it("does not show onboarding for logged-out or Field Tester users", async () => {
    auth.user = null;
    const loggedOut = renderHelp();
    await new Promise((resolve) => setTimeout(resolve, 0));
    expect(screen.queryByRole("dialog", { name: "Welcome to VANE Admin!" })).not.toBeInTheDocument();
    loggedOut.unmount();
    auth.user = { email: "field@example.test", displayName: "Field", role: "FIELD_TESTER" };
    renderHelp();
    await new Promise((resolve) => setTimeout(resolve, 0));
    expect(screen.queryByRole("dialog", { name: "Welcome to VANE Admin!" })).not.toBeInTheDocument();
  });

  it("dismisses with Escape for this session and supports the persistent checkbox", async () => {
    const { unmount } = renderHelp();
    await screen.findByRole("dialog", { name: "Welcome to VANE Admin!" });
    fireEvent.keyDown(screen.getByRole("dialog", { name: "Welcome to VANE Admin!" }), { key: "Escape" });
    await waitFor(() => expect(wasSkippedThisSession("admin@example.test")).toBe(true));
    expect(readOnboardingState("admin@example.test")).toBeNull();
    unmount();
    sessionStorage.clear();
    renderHelp();
    await screen.findByRole("dialog", { name: "Welcome to VANE Admin!" });
    fireEvent.click(screen.getByLabelText("Don't show this again"));
    fireEvent.click(screen.getByRole("button", { name: "Skip for Now" }));
    expect(readOnboardingState("admin@example.test")).toBe("hidden");
  });

  it("opens page-specific help and searchable guides, and the tour navigates real targets", async () => {
    renderHelp("/");
    await screen.findByRole("dialog", { name: "Welcome to VANE Admin!" });
    fireEvent.click(screen.getByRole("button", { name: "Skip for Now" }));
    fireEvent.click(screen.getByRole("button", { name: "Help for Dashboard" }));
    expect(await screen.findByRole("dialog", { name: "Dashboard" })).toBeInTheDocument();
    expect(screen.getByText("What is this page for?")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Close panel" }));
    fireEvent.click(screen.getByRole("button", { name: "Replay tour" }));
    expect(await screen.findByRole("dialog", { name: "Guided tour: Geo-tagging and Tree Registration" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(await screen.findByRole("dialog", { name: "Guided tour: Leaf Assessment" })).toBeInTheDocument();
    await waitFor(() => expect(screen.getByText("Live target").closest("[data-tour]")).toHaveAttribute("data-tour", "assessments"));
    fireEvent.click(screen.getByRole("button", { name: "Previous" }));
    expect(await screen.findByRole("dialog", { name: "Guided tour: Geo-tagging and Tree Registration" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(await screen.findByRole("dialog", { name: "Guided tour: Leaf Assessment" })).toBeInTheDocument();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("dialog", { name: /Guided tour/ })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("link", { name: "Help Center" }));
    expect(await screen.findByRole("heading", { name: "Help Center" })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Search help guides"), { target: { value: "classifier" } });
    expect(screen.getByRole("button", { name: /Classifiers/ })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Tree Records/ })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Classifiers/ }));
    expect(screen.getByRole("heading", { name: "Classifiers" })).toBeInTheDocument();
  });

  it("finishes a tour only on Finish and exposes accessible contextual entry points", async () => {
    renderHelp("/activity");
    await screen.findByRole("dialog", { name: "Welcome to VANE Admin!" });
    fireEvent.click(screen.getByRole("button", { name: "Skip for Now" }));
    fireEvent.click(screen.getByRole("button", { name: "Help for Activity Log" }));
    expect(screen.getByRole("dialog", { name: "Activity Log" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Help for Activity Log" })).toBeInTheDocument();
    expect(TOUR_STEPS.at(-1)?.title).toBe("Review recent actions");
  });

  it("keeps a missing tour target non-blocking and records completion only at Finish", async () => {
    const missing = renderHelp("/", false);
    await screen.findByRole("dialog", { name: "Welcome to VANE Admin!" });
    fireEvent.click(screen.getByRole("button", { name: "Skip for Now" }));
    fireEvent.click(screen.getByRole("button", { name: "Replay tour" }));
    expect(await screen.findByText(/This page element is not available right now/, {}, { timeout: 3000 })).toBeInTheDocument();
    expect(readOnboardingState("admin@example.test")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Skip Tour" }));
    expect(readOnboardingState("admin@example.test")).toBeNull();
    missing.unmount();
    sessionStorage.clear();

    renderHelp("/");
    await screen.findByRole("dialog", { name: "Welcome to VANE Admin!" });
    fireEvent.click(screen.getByRole("button", { name: "Skip for Now" }));
    fireEvent.click(screen.getByRole("button", { name: "Replay tour" }));
    for (let index = 0; index < TOUR_STEPS.length - 1; index += 1) {
      const currentStep = TOUR_STEPS[index];
      expect(await screen.findByRole("dialog", { name: `Guided tour: ${currentStep.title}` })).toBeInTheDocument();
      await waitFor(() => expect(document.querySelector(`[data-tour="${currentStep.target}"]`)).toBeInTheDocument());
      fireEvent.click(screen.getByRole("button", { name: "Next" }));
    }
    const lastStep = TOUR_STEPS.at(-1)!;
    expect(await screen.findByRole("dialog", { name: `Guided tour: ${lastStep.title}` })).toBeInTheDocument();
    await waitFor(() => expect(document.querySelector(`[data-tour="${lastStep.target}"]`)).toBeInTheDocument());
    expect(readOnboardingState("admin@example.test")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Finish" }));
    expect(readOnboardingState("admin@example.test")).toBe("completed");
  });
});
