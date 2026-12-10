import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { writeSession } from "@/api/client";
import { AuthProvider } from "@/auth/AuthContext";
import { ToastProvider } from "@/components/ui/Toast";
import { App } from "@/App";
import { SettingsPage } from "@/features/settings/SettingsPage";
import { AppShell } from "@/layouts/AppShell";

function mockApi(routes: Record<string, unknown>) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const path = String(input).split("?")[0];
    const key = `${init?.method ?? "GET"} ${path}`;
    const body = routes[key] ?? routes[path];
    if (body === undefined) return new Response(JSON.stringify({ error: { code: "NOT_FOUND", message: "Not found." } }), { status: 404 });
    return new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });
  });
}

type Role = "ADMIN" | "SUPER_ADMIN";

function renderSettings(role: Role, path = "/settings") {
  writeSession({ token: "t", expiresAt: new Date(Date.now() + 3_600_000).toISOString(), user: { email: `${role.toLowerCase()}@example.test`, display_name: role, role } });
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <AuthProvider>
        <ToastProvider>
          <MemoryRouter initialEntries={[path]}><SettingsPage /></MemoryRouter>
        </ToastProvider>
      </AuthProvider>
    </QueryClientProvider>,
  );
}

const ME = { email: "admin@example.test", display_name: "Admin", role: "ADMIN" };
const MODELS = {
  bundledAndroidModel: { version: 12 },
  items: [{ version: 12, status: "READY", approved: false, eligibleForApk: true, isBundledBaseline: true,
    artifactAvailable: true, androidCompatibility: "COMPATIBLE", releaseEligibility: "BASELINE",
    createdAt: "2026-11-06T10:00:00Z", manifest: { modelDisplayName: "DINOv2 ViT-S/14", classOrder: ["Healthy", "Spotting", "Powdery Mildew"] } }],
};
const RELEASES = { items: [{ id: "baseline-12", releaseType: "BASELINE", status: "READY", appVersion: "0.8.5", versionCode: 16,
  packageName: "com.geotree.app", modelVersion: 12, apkPath: "releases/baseline/model.apk", apkSha256: "a".repeat(64), apkSize: 215261999,
  zipPath: "releases/baseline/model.zip", zipSha256: "b".repeat(64), zipSize: 130000000,
  signerSha256: "071b9904d58bd907b6bfb5520555d55f31f29b2b7436b3218067d827efe43321", createdAt: "2026-11-06T10:00:00Z" }] };
const BACKUP = {
  id: "b1", name: "VANE_Backup_2026-12-09_03-30-00.zip", createdAt: "2026-12-09T03:30:00Z", size: 123456789,
  sha256: "c".repeat(64), database: "geo_tree", components: ["database", "tree_images", "leaf_assessments", "ai_runtime"],
  counts: { treeImages: 13, leafAssessments: 26 }, status: "SUCCESS", kind: "MANUAL", createdBy: "super@example.test",
  error: null, lastRestoredAt: null,
};
const OVERVIEW = { serviceAvailable: true, toolsAvailable: true, storageConfigured: true,
  storageLocation: "Private server backup storage", total: 1, lastSuccessful: BACKUP };

afterEach(() => {
  vi.restoreAllMocks();
  writeSession(null);
});

describe("VANE Settings", () => {
  it("gives a Super Admin all three tabs and lands on Backup & Restore", async () => {
    mockApi({
      "/api/v1/auth/me": { ...ME, role: "SUPER_ADMIN" },
      "/api/v1/admin/backups/overview": OVERVIEW,
      "/api/v1/admin/backups": { items: [BACKUP], total: 1, page: 1, pageSize: 10 },
    });
    renderSettings("SUPER_ADMIN");
    const backupTab = await screen.findByRole("tab", { name: "Backup & Restore" });
    expect(backupTab).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tab", { name: "App Release" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "AI Models" })).toBeInTheDocument();
    expect(screen.getByText(/does not automatically include unsynchronized information/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Create Backup" })).toBeInTheDocument();
    expect((await screen.findAllByText(BACKUP.name)).length).toBeGreaterThan(0);
    const historyTable = screen.getByRole("table", { name: "Backup history" });
    expect(within(historyTable).getByRole("button", { name: "Download" })).toBeInTheDocument();
    expect(within(historyTable).getByRole("button", { name: "Restore" })).toBeInTheDocument();
    expect(within(historyTable).getByRole("button", { name: "Delete" })).toBeInTheDocument();
  });

  it("lands a normal Admin on App Release and never shows backup controls", async () => {
    mockApi({
      "/api/v1/auth/me": ME,
      "/api/v1/local-model-console/models": MODELS,
      "/api/v1/local-model-console/releases": RELEASES,
    });
    renderSettings("ADMIN");
    const releaseTab = await screen.findByRole("tab", { name: "App Release" });
    expect(releaseTab).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tab", { name: "AI Models" })).toBeInTheDocument();
    expect(screen.queryByRole("tab", { name: "Backup & Restore" })).not.toBeInTheDocument();
    expect(screen.queryByText(/Backup overview/)).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Create Backup" })).not.toBeInTheDocument();
    expect(await screen.findByRole("button", { name: "Download APK" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Download ZIP" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Prepare APK/ })).not.toBeInTheDocument();
  });

  it("redirects a direct backup tab URL for a normal Admin to App Release", async () => {
    mockApi({
      "/api/v1/auth/me": ME,
      "/api/v1/local-model-console/models": MODELS,
      "/api/v1/local-model-console/releases": RELEASES,
    });
    renderSettings("ADMIN", "/settings?tab=backup");
    const releaseTab = await screen.findByRole("tab", { name: "App Release" });
    await waitFor(() => expect(releaseTab).toHaveAttribute("aria-selected", "true"));
    expect(screen.queryByText(/Backup overview/)).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Create Backup" })).not.toBeInTheDocument();
  });

  it("shows the compact paginated model table with 10 rows and only the requested fields", async () => {
    const localVersions = Array.from({ length: 12 }, (_, index) => {
      const version = index + 1;
      return {
        version, status: "READY", approved: false, eligibleForApk: true, isBundledBaseline: version === 12,
        artifactAvailable: true, androidCompatibility: "COMPATIBLE", releaseEligibility: "TRAINED_CANDIDATE",
        createdAt: `2026-11-${String(version).padStart(2, "0")}T10:00:00Z`,
        manifest: { modelDisplayName: "DINOv2 ViT-S/14", classOrder: ["Healthy", "Spotting", "Powdery Mildew"] },
      };
    });
    const releases = {
      items: [{ ...RELEASES.items[0], modelVersion: 12, apkSize: 215261999 }],
    };
    mockApi({
      "/api/v1/auth/me": ME,
      "/api/v1/admin/ai/models": { items: [], total: 0 },
      "/api/v1/local-model-console/models": { bundledAndroidModel: { version: 12 }, items: localVersions },
      "/api/v1/local-model-console/releases": releases,
    });
    renderSettings("ADMIN", "/settings?tab=model");

    expect(await screen.findByRole("table", { name: "Model versions" })).toBeInTheDocument();
    const table = screen.getByRole("table", { name: "Model versions" });
    expect(within(table).getAllByRole("columnheader").map((header) => header.textContent)).toEqual([
      "Model", "APK Size", "Bundled Model", "Architecture", "Status",
    ]);
    expect(within(table).getByText("Model v12")).toBeInTheDocument();
    expect(within(table).getByText("205.3 MB")).toBeInTheDocument();
    expect(within(table).getAllByText("DINOv2 ViT-S/14")).toHaveLength(10);
    expect(within(table).getAllByRole("row")).toHaveLength(11); // header + 10 rows
    expect(within(table).queryByText("Model v2")).not.toBeInTheDocument();
    expect(screen.queryByText(/Checksum/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Signing identity/i)).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Retrain/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Approve model/i })).not.toBeInTheDocument();

    screen.getByRole("button", { name: "Next page" }).click();
    expect(await within(table).findByText("Model v2")).toBeInTheDocument();
  });

  it("creates a backup from the Backup & Restore tab and offers the download", async () => {
    const created = { ...BACKUP, id: "b2", name: "VANE_Backup_2026-12-09_04-00-00.zip" };
    const fetch = mockApi({
      "/api/v1/auth/me": { ...ME, role: "SUPER_ADMIN" },
      "/api/v1/admin/backups/overview": OVERVIEW,
      "/api/v1/admin/backups": { items: [], total: 0, page: 1, pageSize: 10 },
      "POST /api/v1/admin/backups": created,
    });
    renderSettings("SUPER_ADMIN");
    const button = await screen.findByRole("button", { name: "Create Backup" });
    button.click();
    expect((await screen.findAllByText("Backup created")).length).toBeGreaterThan(0);
    expect(screen.getByRole("button", { name: "Download backup" })).toBeInTheDocument();
    expect(fetch.mock.calls.some(([input, init]) => String(input).endsWith("/api/v1/admin/backups") && init?.method === "POST")).toBe(true);
  });

  it("redirects the retired /mobile route to the matching Settings tab", async () => {
    mockApi({
      "/api/v1/auth/me": ME,
      "/api/v1/admin/ai/models": { items: [], total: 0 },
      "/api/v1/local-model-console/models": { items: [], bundledAndroidModel: { version: 12 } },
      "/api/v1/local-model-console/releases": { items: [] },
    });
    writeSession({ token: "t", expiresAt: new Date(Date.now() + 3_600_000).toISOString(), user: { email: "admin@example.test", display_name: "Admin", role: "ADMIN" } });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <AuthProvider>
          <ToastProvider>
            <MemoryRouter initialEntries={["/mobile?tab=model"]}><App /></MemoryRouter>
          </ToastProvider>
        </AuthProvider>
      </QueryClientProvider>,
    );
    const modelTab = await screen.findByRole("tab", { name: "AI Models" });
    expect(modelTab).toHaveAttribute("aria-selected", "true");
    expect(await screen.findByText("No model versions recorded")).toBeInTheDocument();
  });

  it("places Settings directly below Activity Log in the sidebar", async () => {
    mockApi({ "/api/v1/auth/me": { ...ME, role: "SUPER_ADMIN" } });
    writeSession({ token: "t", expiresAt: new Date(Date.now() + 3_600_000).toISOString(), user: { email: "super@example.test", display_name: "Super", role: "SUPER_ADMIN" } });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <AuthProvider>
          <MemoryRouter initialEntries={["/"]}>
            <Routes><Route path="*" element={<AppShell />} /></Routes>
          </MemoryRouter>
        </AuthProvider>
      </QueryClientProvider>,
    );
    const nav = await screen.findByRole("navigation", { name: "Main" });
    const labels = within(nav).getAllByRole("link").map((link) => link.textContent);
    expect(labels).not.toContain("APK Settings");
    expect(labels.indexOf("Settings")).toBe(labels.indexOf("Activity Log") + 1);
    expect(within(nav).getByRole("link", { name: "Settings" })).toBeInTheDocument();
    expect(within(nav).getByRole("link", { name: "Users" })).toBeInTheDocument();
  });

  it("shows Settings to a normal Admin but hides Users", async () => {
    mockApi({ "/api/v1/auth/me": ME });
    writeSession({ token: "t", expiresAt: new Date(Date.now() + 3_600_000).toISOString(), user: { email: "admin@example.test", display_name: "Admin", role: "ADMIN" } });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <AuthProvider>
          <MemoryRouter initialEntries={["/"]}>
            <Routes><Route path="*" element={<AppShell />} /></Routes>
          </MemoryRouter>
        </AuthProvider>
      </QueryClientProvider>,
    );
    const nav = await screen.findByRole("navigation", { name: "Main" });
    expect(within(nav).getByRole("link", { name: "Settings" })).toBeInTheDocument();
    expect(within(nav).queryByRole("link", { name: "Users" })).not.toBeInTheDocument();
  });
});
