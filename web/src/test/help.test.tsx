import { afterEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { Link, MemoryRouter, Route, Routes, useLocation } from "react-router-dom";

const auth: { user: { email: string; displayName: string; role: string | null } | null; isInitializing: boolean } = { user: { email: "admin@example.test", displayName: "Admin", role: "ADMIN" }, isInitializing: false };
vi.mock("@/auth/AuthContext", () => ({
  useAuth: () => auth,
  isAdminRole: (role: string | null) => role === "ADMIN" || role === "SUPER_ADMIN",
  isSuperAdminRole: (role: string | null) => role === "SUPER_ADMIN",
}));

import { ContextualHelp } from "@/features/help/HelpOverlays";
import { HelpCenterPage } from "@/features/help/HelpCenterPage";
import { HelpProvider, useHelp } from "@/features/help/HelpProvider";
import { getPageGuide, PAGE_GUIDES } from "@/features/help/helpContent";
import { onboardingKey, readOnboardingState, writeOnboardingState } from "@/features/help/onboardingStorage";
import { ADMIN_TOUR_STEPS, getTourSteps, SUPER_ADMIN_TOUR_STEPS } from "@/features/help/tourSteps";

function Controls() {
  const { startTour } = useHelp();
  return <><button onClick={startTour}>Replay tour</button><Link to="/">Dashboard</Link></>;
}

function Target({ enabled = true }: { enabled?: boolean }) {
  const { pathname } = useLocation();
  const target = pathname === "/" ? "dashboard-overview"
    : pathname === "/trees" ? "tree-records"
    : pathname === "/trees/map" ? "tree-map"
    : pathname === "/trees/real-tree" ? "field-notes"
    : pathname === "/images" ? "images"
    : pathname === "/tags" ? "tags"
    : pathname === "/reminders" ? "reminders"
    : pathname === "/users" ? "users"
    : pathname === "/settings" ? "settings"
    : pathname === "/activity" ? "activity" : "help-center";
  return <>{enabled ? <div data-tour={target}>Tour target</div> : null}<ContextualHelp /><Controls /></>;
}

function renderHelp(path = "/", target = true) {
  return render(<MemoryRouter initialEntries={[path]}><HelpProvider><Routes>
    <Route path="/help" element={<><Target enabled={target} /><HelpCenterPage /></>} />
    <Route path="*" element={<Target enabled={target} />} />
  </Routes></HelpProvider></MemoryRouter>);
}

afterEach(() => {
  localStorage.clear();
  sessionStorage.clear();
  auth.user = { email: "admin@example.test", displayName: "Admin", role: "ADMIN" };
  auth.isInitializing = false;
});

describe("role-aware help registry", () => {
  it("maps real routes and settings tabs to current page guides", () => {
    const page = (url: string, role: "ADMIN" | "SUPER_ADMIN" = "ADMIN") => {
      const parsed = new URL(url, "https://vane.test");
      return getPageGuide({ pathname: parsed.pathname, search: parsed.search }, role).id;
    };
    expect(page("/")).toBe("dashboard");
    expect(page("/trees/map")).toBe("tree-map");
    expect(page("/field-evidence/map")).toBe("evidence-map");
    expect(page("/trees/real-tree")).toBe("tree-detail");
    expect(page("/tags")).toBe("tags");
    expect(page("/reminders")).toBe("reminders");
    expect(page("/settings?tab=backup", "ADMIN")).toBe("settings-release");
    expect(page("/settings?tab=backup", "SUPER_ADMIN")).toBe("settings-backup");
    expect(page("/settings?tab=model")).toBe("settings-model");
    expect(page("/users", "ADMIN")).toBe("help");
    expect(page("/users", "SUPER_ADMIN")).toBe("users");
    expect(PAGE_GUIDES.map((guide) => guide.id)).not.toContain("mobile-dataset");
  });

  it("keeps one contextual question button and filters privileged guides for Admin", async () => {
    renderHelp("/help");
    expect(screen.getAllByRole("button", { name: /^Help for / })).toHaveLength(1);
    expect(screen.queryByRole("button", { name: /User Management/ })).not.toBeInTheDocument();
    expect(screen.queryByText(/Backup & Restore is available to Super Admin only/)).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Help for Help Center" }));
    expect(await screen.findByRole("dialog", { name: "Help Center" })).toBeInTheDocument();
  });

  it("keeps contextual help present on authenticated admin routes", () => {
    for (const path of ["/", "/trees", "/trees/real-tree", "/trees/map", "/field-evidence/map", "/images", "/assessments", "/tags", "/reminders", "/activity", "/settings", "/settings?tab=model", "/users", "/help"]) {
      const page = renderHelp(path);
      expect(screen.getAllByRole("button", { name: /^Help for / })).toHaveLength(1);
      page.unmount();
      localStorage.clear();
    }
  });
});

describe("role-specific tour registry", () => {
  it("gives Super Admin privileged steps while Admin never sees them", () => {
    const adminTitles = ADMIN_TOUR_STEPS.map((step) => step.title).join(" ");
    const superTitles = SUPER_ADMIN_TOUR_STEPS.map((step) => step.title).join(" ");
    expect(adminTitles).toContain("Field Notes and Maintenance");
    expect(adminTitles).toContain("Notifications & Reminders");
    expect(adminTitles).toContain("App Release");
    expect(adminTitles).toContain("AI Models");
    expect(adminTitles).not.toContain("User Management");
    expect(adminTitles).not.toContain("Backup & Restore");
    expect(superTitles).toContain("User Management");
    expect(superTitles).toContain("Backup & Restore");
    expect(getTourSteps("ADMIN")).toBe(ADMIN_TOUR_STEPS);
    expect(getTourSteps("SUPER_ADMIN")).toBe(SUPER_ADMIN_TOUR_STEPS);
    expect(ADMIN_TOUR_STEPS.find((step) => step.title === "Field Notes and Maintenance")?.treeFromList).toBe(true);
  });

  it("navigates, highlights, supports Previous/Next and Escape without falsely completing", async () => {
    renderHelp("/");
    await screen.findByRole("dialog", { name: "Welcome to VANE Admin!" });
    fireEvent.click(screen.getByRole("button", { name: "Start Guided Tour" }));
    expect(await screen.findByRole("dialog", { name: `Guided tour: ${ADMIN_TOUR_STEPS[0].title}` })).toBeInTheDocument();
    await waitFor(() => expect(document.querySelector('[data-tour="dashboard-overview"]')).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(await screen.findByRole("dialog", { name: `Guided tour: ${ADMIN_TOUR_STEPS[1].title}` })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Previous" }));
    expect(await screen.findByRole("dialog", { name: `Guided tour: ${ADMIN_TOUR_STEPS[0].title}` })).toBeInTheDocument();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("dialog", { name: /Guided tour/ })).not.toBeInTheDocument();
    expect(readOnboardingState("admin@example.test", "ADMIN")).toBe("introduced");
  });

  it("continues safely when a lazy or data-dependent target is unavailable", async () => {
    renderHelp("/", false);
    fireEvent.click(await screen.findByRole("button", { name: "Skip for Now" }));
    fireEvent.click(screen.getByRole("button", { name: "Replay tour" }));
    expect(await screen.findByText(/not available right now/, {}, { timeout: 6000 })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(await screen.findByRole("dialog", { name: `Guided tour: ${ADMIN_TOUR_STEPS[1].title}` })).toBeInTheDocument();
    expect(readOnboardingState("admin@example.test", "ADMIN")).toBe("introduced");
  }, 10000);
});

describe("one-time per-account and per-role onboarding", () => {
  it("uses versioned normalized account plus role keys", () => {
    expect(onboardingKey("Admin@example.test", "ADMIN")).toMatch(/^vane:onboarding:v2:.*:ADMIN$/);
    expect(onboardingKey("Admin@example.test", "ADMIN")).toBe(onboardingKey("admin@example.test", "ADMIN"));
    expect(onboardingKey("admin@example.test", "ADMIN")).not.toBe(onboardingKey("admin@example.test", "SUPER_ADMIN"));
    expect(onboardingKey("admin@example.test", "ADMIN")).not.toBe(onboardingKey("other@example.test", "ADMIN"));
    writeOnboardingState("admin@example.test", "ADMIN", "explored");
    expect(readOnboardingState("admin@example.test", "ADMIN")).toBe("explored");
  });

  it("waits for authentication and only introduces an eligible role on Dashboard", async () => {
    auth.isInitializing = true;
    const pending = renderHelp("/");
    expect(screen.queryByRole("dialog", { name: /Welcome to VANE/ })).not.toBeInTheDocument();
    pending.unmount();
    auth.isInitializing = false;
    auth.user = null;
    renderHelp("/");
    expect(screen.queryByRole("dialog", { name: /Welcome to VANE/ })).not.toBeInTheDocument();
    auth.user = { email: "field@example.test", displayName: "Field", role: "FIELD_TESTER" };
    renderHelp("/");
    expect(screen.queryByRole("dialog", { name: /Welcome to VANE/ })).not.toBeInTheDocument();
  });

  it("does not show on another route and permanently suppresses after Skip or Explore", async () => {
    const first = renderHelp("/trees");
    expect(screen.queryByRole("dialog", { name: /Welcome to VANE/ })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("link", { name: "Dashboard" }));
    await screen.findByRole("dialog", { name: "Welcome to VANE Admin!" });
    fireEvent.click(screen.getByRole("button", { name: "Skip for Now" }));
    expect(readOnboardingState("admin@example.test", "ADMIN")).toBe("introduced");
    first.unmount();
    renderHelp("/");
    expect(screen.queryByRole("dialog", { name: /Welcome to VANE/ })).not.toBeInTheDocument();
  });

  it("shows separate Super Admin copy and keeps account/role completion isolated", async () => {
    auth.user = { email: "owner@example.test", displayName: "Owner", role: "SUPER_ADMIN" };
    renderHelp("/");
    expect(await screen.findByRole("dialog", { name: "Welcome to VANE Super Admin!" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("checkbox", { name: "Don't show this again" }));
    fireEvent.click(screen.getByRole("button", { name: "Explore on My Own" }));
    expect(readOnboardingState("owner@example.test", "SUPER_ADMIN")).toBe("hidden");
    expect(readOnboardingState("admin@example.test", "ADMIN")).toBeNull();
    expect(readOnboardingState("admin@example.test", "SUPER_ADMIN")).toBeNull();
  });

  it("uses a fresh introduction after switching to a different account or role", async () => {
    const view = renderHelp("/");
    await screen.findByRole("dialog", { name: "Welcome to VANE Admin!" });
    fireEvent.click(screen.getByRole("button", { name: "Explore on My Own" }));
    auth.user = { email: "owner@example.test", displayName: "Owner", role: "SUPER_ADMIN" };
    view.rerender(<MemoryRouter initialEntries={["/"]}><HelpProvider><Routes><Route path="*" element={<Target />} /></Routes></HelpProvider></MemoryRouter>);
    expect(await screen.findByRole("dialog", { name: "Welcome to VANE Super Admin!" })).toBeInTheDocument();
  });
});
