import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { writeSession } from "@/api/client";
import { AuthProvider } from "@/auth/AuthContext";
import { ToastProvider } from "@/components/ui/Toast";
import { MobileSettingsPage } from "@/features/mobile/MobileSettingsPage";

function mockApi(routes: Record<string, unknown>) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const path = String(input).split("?")[0];
    const key = `${init?.method ?? "GET"} ${path}`;
    const body = routes[key] ?? routes[path];
    if (body === undefined) return new Response(JSON.stringify({ error: { code: "NOT_FOUND", message: "Not found." } }), { status: 404 });
    return new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });
  });
}

function renderPage(path = "/mobile") {
  writeSession({ token: "t", expiresAt: new Date(Date.now() + 3_600_000).toISOString(), user: { email: "admin@example.test", display_name: "Admin", role: "ADMIN" } });
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <AuthProvider>
        <ToastProvider>
          <MemoryRouter initialEntries={[path]}><MobileSettingsPage /></MemoryRouter>
        </ToastProvider>
      </AuthProvider>
    </QueryClientProvider>,
  );
}

const ME = { email: "admin@example.test", display_name: "Admin", role: "ADMIN" };
const MODELS = {
  bundledAndroidModel: { version: 15 },
  items: [{ version: 15, status: "READY", approved: false, eligibleForApk: true, isBundledBaseline: true,
    artifactAvailable: true, androidCompatibility: "COMPATIBLE", releaseEligibility: "BASELINE",
    createdAt: "2026-11-06T10:00:00Z", manifest: { modelDisplayName: "DINOv2 ViT-S/14", classOrder: ["Healthy", "Spotting", "Powdery Mildew"] } }],
};
const RELEASES = { items: [{ id: "baseline-15", releaseType: "BASELINE", status: "READY", appVersion: "0.8.5", versionCode: 16,
  packageName: "com.geotree.app", modelVersion: 15, apkPath: "releases/baseline/model.apk", apkSha256: "a".repeat(64), apkSize: 215261999,
  zipPath: "releases/baseline/model.zip", zipSha256: "b".repeat(64), zipSize: 130000000,
  signerSha256: "071b9904d58bd907b6bfb5520555d55f31f29b2b7436b3218067d827efe43321", createdAt: "2026-11-06T10:00:00Z" }] };

afterEach(() => {
  vi.restoreAllMocks();
  writeSession(null);
});

describe("Vane Settings", () => {
  it("shows the bundled baseline and requires confirmation before preparing an APK", async () => {
    const fetch = mockApi({
      "/api/v1/auth/me": ME,
      "/api/v1/local-model-console/models": MODELS,
      "/api/v1/local-model-console/releases": RELEASES,
      "/api/v1/local-model-console/apk-builds": { items: [] },
      "POST /api/v1/local-model-console/apk-builds": { id: "baseline-15", modelVersion: 15, status: "COMPLETE", createdAt: "2026-11-07T00:00:00Z" },
    });
    renderPage();
    expect(await screen.findByRole("heading", { name: "Android APK Releases" })).toBeInTheDocument();
    expect(screen.getByText("Baseline release")).toBeInTheDocument();
    expect(screen.getByText(/com\.geotree\.app · version code 16/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Create APK" }));
    expect(await screen.findByRole("dialog", { name: "Create APK release" })).toBeInTheDocument();
    expect(screen.getByLabelText("Model version")).toHaveValue("15");
    expect(fetch.mock.calls.some(([, init]) => init?.method === "POST")).toBe(false);
    fireEvent.change(screen.getByLabelText("Output format"), { target: { value: "ZIP" } });
    fireEvent.click(screen.getByRole("button", { name: "Confirm and Create APK" }));
    await waitFor(() => expect(fetch.mock.calls.some(([, init]) => init?.method === "POST")).toBe(true));
    expect(JSON.parse(String(fetch.mock.calls.find(([, init]) => init?.method === "POST")?.[1]?.body))).toEqual({ modelVersion: 15, outputFormat: "ZIP" });
  });

  it("lists model versions without internal validation or server-active panels", async () => {
    mockApi({
      "/api/v1/auth/me": ME,
      "/api/v1/local-model-console/models": { items: [] },
      "/api/v1/admin/ai/models": { items: [
        { modelVersion: 2, model: "dinov2_vits14", modelDisplayName: "DINOv2 ViT-S/14", trainedAt: "2026-10-20T10:00:00Z", classes: ["Healthy", "Spotting", "Powdery Mildew"].map((name, i) => ({ classId: String(i), name })) },
        { modelVersion: 3, model: "dinov2_vits14", modelDisplayName: "DINOv2 ViT-S/14", trainedAt: "2026-10-24T10:00:00Z", classes: ["Healthy", "Spotting", "Powdery Mildew"].map((name, i) => ({ classId: String(i), name })) },
      ] },
    });
    renderPage("/mobile?tab=model");
    expect(await screen.findByText("Registered model versions")).toBeInTheDocument();
    expect(screen.getByText("v3")).toBeInTheDocument();
    expect(screen.getAllByText("Healthy, Spotting, Powdery Mildew")).toHaveLength(2);
    const table = screen.getByRole("table", { name: "Registered model versions" });
    expect(within(within(table).getAllByRole("row")[1]).getByText("v3")).toBeInTheDocument();
    fireEvent.change(screen.getByRole("combobox", { name: "Sort model versions" }), { target: { value: "oldest" } });
    expect(within(within(table).getAllByRole("row")[1]).getByText("v2")).toBeInTheDocument();
    expect(screen.queryByText(/active on the server/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/confusion matrix/i)).not.toBeInTheDocument();
  });

  it("has no Datasets settings destination", async () => {
    mockApi({
      "/api/v1/auth/me": ME,
      "/api/v1/local-model-console/models": MODELS,
      "/api/v1/local-model-console/releases": RELEASES,
      "/api/v1/local-model-console/apk-builds": { items: [] },
    });
    renderPage("/mobile?tab=dataset");
    expect(await screen.findByRole("tab", { name: "App release" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "AI models" })).toBeInTheDocument();
    expect(screen.queryByRole("tab", { name: /dataset/i })).not.toBeInTheDocument();
  });
});
