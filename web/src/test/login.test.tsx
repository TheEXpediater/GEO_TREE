import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { readSession, writeSession } from "@/api/client";
import { AuthProvider } from "@/auth/AuthContext";
import { LoginPage } from "@/features/auth/LoginPage";

function renderLogin() {
  writeSession(null);
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <AuthProvider>
        <MemoryRouter initialEntries={["/login"]}>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/" element={<p>Dashboard ready</p>} />
          </Routes>
        </MemoryRouter>
      </AuthProvider>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
  writeSession(null);
});

describe("VANE Admin login", () => {
  it("shows the branded splash for five seconds after valid authentication", async () => {
    vi.useFakeTimers();
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(JSON.stringify({
      access_token: "token", token_type: "bearer", expires_at: new Date(Date.now() + 60_000).toISOString(),
      user: { email: "admin@example.test", display_name: "Admin", role: "ADMIN" },
    }), { status: 200, headers: { "Content-Type": "application/json" } }));
    renderLogin();
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "admin@example.test" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "testing-password" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    await act(async () => { await Promise.resolve(); await Promise.resolve(); await Promise.resolve(); });
    expect(screen.getByText("Preparing your dashboard...")).toBeInTheDocument();
    await act(async () => { await vi.advanceTimersByTimeAsync(4999); });
    expect(screen.getByText("Preparing your dashboard...")).toBeInTheDocument();
    await act(async () => { await vi.advanceTimersByTimeAsync(301); });
    expect(screen.getByText("Dashboard ready")).toBeInTheDocument();
  });

  it("does not show the successful-login splash after invalid credentials", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(JSON.stringify({ error: { code: "INVALID_CREDENTIALS", message: "Email or password is incorrect." } }), { status: 401, headers: { "Content-Type": "application/json" } }));
    renderLogin();
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "admin@example.test" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "wrong-password" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByText("Email or password is incorrect.")).toBeInTheDocument();
    expect(screen.queryByText("Preparing your dashboard...")).not.toBeInTheDocument();
  });

  it("rejects a Field Tester in web sign-in without saving a web session", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(JSON.stringify({
      access_token: "field-token", token_type: "bearer", expires_at: new Date(Date.now() + 60_000).toISOString(),
      user: { email: "user@gmail.com", display_name: "Field Tester", role: "FIELD_TESTER" },
    }), { status: 200, headers: { "Content-Type": "application/json" } }));
    renderLogin();
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "user@gmail.com" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "local-test-password" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByText(/This account is for the GEO Tree Android field app/)).toBeInTheDocument();
    expect(screen.queryByText("Preparing your dashboard...")).not.toBeInTheDocument();
    expect(readSession()).toBeNull();
  });
});
