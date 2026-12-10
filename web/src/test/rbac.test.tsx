import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

const auth = vi.hoisted(() => ({ role: "ADMIN" as string | null }));

vi.mock("@/auth/AuthContext", () => ({
  useAuth: () => ({
    user: { email: "admin@example.test", displayName: "Admin", role: auth.role },
    isInitializing: false,
    endedReason: null,
    signIn: vi.fn(),
    signOut: vi.fn(),
  }),
  isAdminRole: (role: string | null) => role === "ADMIN" || role === "SUPER_ADMIN",
  isSuperAdminRole: (role: string | null) => role === "SUPER_ADMIN",
}));

import { App } from "@/App";
import { AppShell } from "@/layouts/AppShell";

afterEach(() => {
  auth.role = "ADMIN";
  localStorage.clear();
  sessionStorage.clear();
});

describe("Super Admin-only web areas", () => {
  it("shows Access Restricted instead of the Users page for a normal Admin", () => {
    render(
      <MemoryRouter initialEntries={["/users"]}>
        <App />
      </MemoryRouter>,
    );
    expect(screen.getByRole("heading", { name: "Access Restricted" })).toBeInTheDocument();
    expect(
      screen.getByText(
        "This activity is available to Super Admins only. Your current Admin role does not have permission to access this feature.",
      ),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Return to Dashboard" })).toBeInTheDocument();
    expect(screen.queryByText("New account")).not.toBeInTheDocument();
  });

  it("retires the classifier, training, and model-management URLs", async () => {
    auth.role = "SUPER_ADMIN";
    for (const path of ["/ai-model", "/ai-model?tab=models", "/classifiers", "/classifiers/leaf", "/models"]) {
      const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
      const { unmount } = render(
        <QueryClientProvider client={client}>
          <MemoryRouter initialEntries={[path]}>
            <App />
          </MemoryRouter>
        </QueryClientProvider>,
      );
      expect(await screen.findByRole("heading", { name: "VANE Dashboard" })).toBeInTheDocument();
      expect(screen.queryByRole("heading", { name: "Models & Training" })).not.toBeInTheDocument();
      expect(screen.queryByRole("button", { name: /Prepare APK/ })).not.toBeInTheDocument();
      unmount();
    }
  });

  it("hides privileged navigation from a normal Admin and shows it to a Super Admin", () => {
    const { unmount } = render(
      <MemoryRouter initialEntries={["/"]}>
        <Routes>
          <Route path="*" element={<AppShell />} />
        </Routes>
      </MemoryRouter>,
    );
    expect(screen.queryByRole("link", { name: "Users" })).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Settings" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "APK Settings" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "AI Model" })).not.toBeInTheDocument();
    unmount();

    auth.role = "SUPER_ADMIN";
    render(
      <MemoryRouter initialEntries={["/"]}>
        <Routes>
          <Route path="*" element={<AppShell />} />
        </Routes>
      </MemoryRouter>,
    );
    expect(screen.getByRole("link", { name: "Users" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Settings" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "APK Settings" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "AI Model" })).not.toBeInTheDocument();
  });
});
