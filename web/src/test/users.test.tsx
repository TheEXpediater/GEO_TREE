import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { writeSession } from "@/api/client";
import { AuthProvider } from "@/auth/AuthContext";
import { ToastProvider } from "@/components/ui/Toast";
import { UsersPage } from "@/features/users/UsersPage";

afterEach(() => {
  vi.restoreAllMocks();
  writeSession(null);
});

describe("VANE user role labels", () => {
  it("shows FIELD_TESTER as User and omits the removed password notice", async () => {
    writeSession({ token: "t", expiresAt: new Date(Date.now() + 3_600_000).toISOString(), user: { email: "admin@example.test", display_name: "Admin", role: "ADMIN" } });
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const path = String(input).split("?")[0];
      if (path === "/api/v1/auth/me") return new Response(JSON.stringify({ email: "admin@example.test", display_name: "Admin", role: "ADMIN" }), { status: 200 });
      if (path === "/api/v1/admin/users") return new Response(JSON.stringify({ items: [{
        id: "field-user", email: "user@gmail.com", displayName: "User", role: "FIELD_TESTER", roleAssigned: true,
        active: true, temporary: false, createdAt: null, lastLoginAt: null, passwordChangedAt: null, isSelf: false, canManage: true,
      }], total: 1, page: 1, pageSize: 10 }), { status: 200 });
      return new Response(JSON.stringify({ error: { code: "NOT_FOUND", message: "Not found." } }), { status: 404 });
    });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(<QueryClientProvider client={client}><AuthProvider><ToastProvider><MemoryRouter><UsersPage /></MemoryRouter></ToastProvider></AuthProvider></QueryClientProvider>);

    expect(await screen.findByText("user@gmail.com")).toBeInTheDocument();
    expect(screen.getByText("User", { selector: "span" })).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "User" })).toHaveValue("FIELD_TESTER");
    expect(screen.queryByText("Field Tester")).not.toBeInTheDocument();
    expect(screen.queryByText("Password resets are admin-assisted")).not.toBeInTheDocument();
    expect(screen.queryByText(/There is no email reset system/)).not.toBeInTheDocument();
  });
});
