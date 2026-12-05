import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Dashboard } from "@/api/types";

const dashboardQuery = vi.hoisted(() => ({
  result: { data: undefined as unknown, isLoading: false, error: null as unknown, refetch: vi.fn() },
}));

vi.mock("@/api/hooks", () => ({
  useDashboard: () => dashboardQuery.result,
}));

import { DashboardPage } from "@/features/dashboard/DashboardPage";

const fixture: Dashboard = {
  generatedAt: "2026-11-10T00:00:00.000Z",
  trees: {
    total: 84,
    archived: 4,
    registeredLast7Days: 6,
    withRegistrationPhoto: 70,
    accuracy: { good: 45, acceptable: 20, low: 15 },
    completeness: { complete: 64, total: 80, percent: 80, criteria: { photo: 70, accuracy: 65, descriptive: 68 }, definition: "Complete field records" },
    weekly: [{ weekStart: "2026-10-26", count: 4 }, { weekStart: "2026-11-02", count: 6 }],
  },
  images: {
    treeRegistration: 70,
    training: { total: 1234, byClass: [{ classId: "class-1", name: "Dataset detail hidden", count: 1234, embedded: 1234 }] },
    assessmentEvidence: 30,
  },
  assessments: {
    total: 52,
    withEvidencePhoto: 30,
    last7Days: 8,
    byStatus: { COMPLETED: 39, UNCERTAIN: 7, FAILED: 6 },
    byPredictedClass: [{ className: "Healthy", count: 21 }, { className: "Spotting", count: 12 }, { className: "Powdery Mildew", count: 6 }],
    weekly: [{ weekStart: "2026-10-26", count: 5 }, { weekStart: "2026-11-02", count: 8 }],
  },
  users: { total: 10, active: 9, suspended: 1, byRole: { ADMIN: 2, SUPER_ADMIN: 1, FIELD_TESTER: 6 } },
  model: {
    aiEnabled: true,
    status: "READY",
    stale: false,
    activeVersion: 20,
    backbone: "internal model detail",
    trainedAt: "2026-11-09T17:25:28.890Z",
    validationAccuracy: 0.9,
    validationMacroF1: 0.89,
    currentJob: null,
    lastJob: null,
    recentFailures: [],
  },
  recentActivity: Array.from({ length: 7 }, (_, index) => ({
    id: `activity-${index + 1}`,
    at: `2026-11-${String(10 - index).padStart(2, "0")}T10:00:00.000Z`,
    actorEmail: "admin@example.test",
    actorRole: "ADMIN",
    action: "tree.created",
    summary: `Activity item ${index + 1}`,
    targetType: "tree",
    targetId: `tree-${index + 1}`,
    details: {},
  })),
};

function renderDashboard() {
  return render(<MemoryRouter><DashboardPage /></MemoryRouter>);
}

describe("VANE dashboard", () => {
  beforeEach(() => {
    dashboardQuery.result = { data: fixture, isLoading: false, error: null, refetch: vi.fn() };
  });

  it("leads with live geo-tagging data, then leaf assessment data", () => {
    renderDashboard();

    expect(screen.getByRole("heading", { name: "VANE Dashboard" })).toBeInTheDocument();
    expect(screen.getByText("Total registered trees")).toBeInTheDocument();
    expect(screen.getByText("New tree registrations")).toBeInTheDocument();
    expect(screen.getByText("Trees with good GPS accuracy")).toBeInTheDocument();
    expect(screen.getByText("GPS locations recorded within 10 m")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Tree Registration Overview" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /View Tree Records/ })).toHaveAttribute("href", "/trees");
    expect(screen.getByRole("link", { name: /Open Field Map/ })).toHaveAttribute("href", "/trees/map");
    expect(screen.getByText("Total leaf assessments")).toBeInTheDocument();
    expect(screen.getByText("Completed assessments")).toBeInTheDocument();
    expect(screen.getByText("Uncertain assessments")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Assessment Results" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /View Assessments/ })).toHaveAttribute("href", "/assessments");
  });

  it("shows the locked model details and recent API activity without dataset or account metrics", () => {
    renderDashboard();

    expect(screen.getByText("LOCKED")).toBeInTheDocument();
    expect(screen.getByText("Version 20")).toBeInTheDocument();
    expect(screen.getByText("November 10, 2026")).toBeInTheDocument();
    expect(screen.getByText(/currently used by VANE to analyze leaf images and support leaf condition assessments/)).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Recent Activity" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "View All" })).toHaveAttribute("href", "/activity");
    expect(screen.getByText("Activity item 1")).toBeInTheDocument();
    expect(screen.getByText("Activity item 6")).toBeInTheDocument();
    expect(screen.queryByText("Activity item 7")).not.toBeInTheDocument();
    expect(document.body.textContent ?? "").not.toMatch(/classifier|training image|training dataset|active accounts/i);
    expect(screen.queryByText("Healthy")).toBeInTheDocument();
  });

  it("preserves loading and error states", () => {
    dashboardQuery.result = { data: undefined, isLoading: true, error: null, refetch: vi.fn() };
    const loading = renderDashboard();
    expect(screen.getByLabelText("Loading dashboard")).toBeInTheDocument();
    loading.unmount();

    dashboardQuery.result = { data: undefined, isLoading: false, error: new Error("Dashboard unavailable"), refetch: vi.fn() };
    renderDashboard();
    expect(screen.getByRole("alert")).toHaveTextContent("Dashboard unavailable");
  });
});
