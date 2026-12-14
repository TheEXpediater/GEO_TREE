import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { writeSession } from "@/api/client";
import { AuthProvider } from "@/auth/AuthContext";
import { ToastProvider } from "@/components/ui/Toast";
import { App } from "@/App";
import { SettingsPage } from "@/features/settings/SettingsPage";
import { AppShell } from "@/layouts/AppShell";

// jsdom does not implement object URLs; the protected download creates one for the temporary link.
Object.defineProperty(URL, "createObjectURL", { configurable: true, writable: true, value: vi.fn(() => "blob:mock") });
Object.defineProperty(URL, "revokeObjectURL", { configurable: true, writable: true, value: vi.fn() });

const MOCK_ERROR = (status: number, code: string, message: string) => ({ __status: status, body: { error: { code, message } } });

function mockApi(routes: Record<string, unknown>) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const path = String(input).split("?")[0];
    const key = `${init?.method ?? "GET"} ${path}`;
    const reply = routes[key] ?? routes[path];
    if (reply === undefined) return new Response(JSON.stringify({ error: { code: "NOT_FOUND", message: "Not found." } }), { status: 404 });
    if (typeof reply === "object" && reply !== null && "__status" in reply) {
      const crafted = reply as { __status: number; body: unknown };
      return new Response(JSON.stringify(crafted.body), { status: crafted.__status, headers: { "Content-Type": "application/json" } });
    }
    return new Response(JSON.stringify(reply), { status: 200, headers: { "Content-Type": "application/json" } });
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
const RELEASES = { items: [{ id: "baseline-12", releaseType: "BASELINE", status: "READY", appVersion: "0.8.5+local.22.experimental.model.20", versionCode: 16,
  packageName: "com.geotree.app", modelVersion: 12, apkPath: "releases/baseline/model.apk", apkSha256: "a".repeat(64), apkSize: 215261999,
  zipPath: "releases/baseline/model.zip", zipSha256: "b".repeat(64), zipSize: 130000000,
  signerSha256: "071b9904d58bd907b6bfb5520555d55f31f29b2b7436b3218067d827efe43321", createdAt: "2026-11-06T10:00:00Z" }] };
const BACKUP = {
  id: "b1", name: "VANE_Backup_2026-12-09_03-30-00.zip", createdAt: "2026-12-09T03:30:00Z", size: 123456789,
  sha256: "c".repeat(64), database: "geo_tree", components: ["database", "tree_images", "leaf_assessments", "ai_runtime"],
  counts: { collections: 12, documents: 340, treeImages: 13, leafAssessments: 26, aiRuntimeFiles: 4 },
  status: "SUCCESS", kind: "MANUAL", createdBy: "super@example.test", error: null, lastRestoredAt: null,
};
const OLDER_BACKUP = { ...BACKUP, id: "b0", name: "VANE_Backup_2026-12-01_01-00-00.zip", createdAt: "2026-12-01T01:00:00Z" };
const OVERVIEW = { serviceAvailable: true, toolsAvailable: true, storageConfigured: true,
  storageLocation: "Private server backup storage", total: 1, lastSuccessful: BACKUP };
const VALIDATION = { valid: true, formatVersion: 1, backupId: "b1", name: BACKUP.name, createdAt: BACKUP.createdAt,
  database: "geo_tree", components: BACKUP.components, counts: BACKUP.counts, bytes: BACKUP.size, sha256: "d".repeat(64) };
const RESTORE_RESULT = { restored: true, backupId: "b1", name: BACKUP.name,
  safetyBackup: { id: "s1", name: "VANE_SafetyBackup_2026-12-09_05-00-00.zip" },
  verification: { collections: 12, imagePathsChecked: 10, imagePathsMissing: 0, aiRuntimeFiles: 4 } };

function backupRoutes(extra: Record<string, unknown> = {}) {
  return {
    "/api/v1/auth/me": { ...ME, role: "SUPER_ADMIN" },
    "/api/v1/admin/backups/overview": OVERVIEW,
    "/api/v1/admin/backups": { items: [BACKUP], total: 1, page: 1, pageSize: 10 },
    ...extra,
  };
}

function openRowMenu(name: string) {
  fireEvent.click(screen.getByRole("button", { name }));
}

/** The dialog header icon and its footer both use the accessible name "Close"; the footer is last. */
function closeDialog(dialog: HTMLElement) {
  const buttons = within(dialog).getAllByRole("button", { name: "Close" });
  fireEvent.click(buttons[buttons.length - 1]);
}

function completedPostCalls(fetchSpy: ReturnType<typeof mockApi>, suffix: string) {
  return fetchSpy.mock.calls.filter(([input, init]) => String(input).split("?")[0].endsWith(suffix) && init?.method === "POST");
}

afterEach(() => {
  vi.restoreAllMocks();
  writeSession(null);
});

describe("VANE Settings", () => {
  it("gives a Super Admin all three tabs and lands on Backup & Restore", async () => {
    mockApi(backupRoutes());
    renderSettings("SUPER_ADMIN");
    const backupTab = await screen.findByRole("tab", { name: "Backup & Restore" });
    expect(backupTab).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tab", { name: "App Release" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "AI Models" })).toBeInTheDocument();
    expect(screen.getByText(/does not automatically include unsynchronized information/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Create Backup" })).toBeInTheDocument();
    expect((await screen.findAllByText(BACKUP.name)).length).toBeGreaterThan(0);
    expect(screen.getByText(/Backup overview/)).toBeInTheDocument();
    expect(screen.getByText("Private server backup storage")).toBeInTheDocument();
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
    expect(await screen.findByRole("table", { name: "Latest release" })).toBeInTheDocument();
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

  it("uses the shared overflow menu and 10-row pagination for backup history", async () => {
    mockApi(backupRoutes({ "/api/v1/admin/backups": { items: [BACKUP, OLDER_BACKUP], total: 2, page: 1, pageSize: 10 } }));
    renderSettings("SUPER_ADMIN");
    const table = await screen.findByRole("table", { name: "Backup history" });

    expect(within(table).getAllByRole("columnheader").map((header) => header.textContent)).toEqual([
      "Backup name", "Date and time", "File size", "Components", "Status", "Actions",
    ]);
    expect(within(table).getAllByRole("button", { name: /Actions for/ })).toHaveLength(2);
    expect(within(table).queryByRole("button", { name: "Download" })).not.toBeInTheDocument();
    expect(within(table).queryByRole("button", { name: "Restore" })).not.toBeInTheDocument();
    expect(within(table).queryByRole("button", { name: "Delete" })).not.toBeInTheDocument();
    expect(screen.getByText("1–2 of 2 backups")).toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "Rows per page" })).toHaveValue("10");

    openRowMenu(`Actions for ${BACKUP.name}`);
    for (const label of ["View Details", "Download Backup", "Validate Archive", "Restore Backup", "Delete Backup"]) {
      expect(screen.getByRole("menuitem", { name: label })).toBeInTheDocument();
    }
  });

  it("shows each archive's actual included components in history", async () => {
    const partial = { ...BACKUP, id: "b9", name: "VANE_Backup_partial.zip", components: ["database", "ai_runtime"] };
    mockApi(backupRoutes({ "/api/v1/admin/backups": { items: [partial], total: 1, page: 1, pageSize: 10 } }));
    renderSettings("SUPER_ADMIN");
    const table = await screen.findByRole("table", { name: "Backup history" });
    expect(within(table).getByText("Database · AI model assets")).toBeInTheDocument();
    expect(within(table).queryByText(/Tree photos/)).not.toBeInTheDocument();
    expect(within(table).queryByText(/Leaf assessment photos/)).not.toBeInTheDocument();
  });

  it("selects the clicked archive for restore without starting it", async () => {
    const fetchSpy = mockApi(backupRoutes({
      "/api/v1/admin/backups": { items: [BACKUP, OLDER_BACKUP], total: 2, page: 1, pageSize: 10 },
    }));
    renderSettings("SUPER_ADMIN");
    await screen.findByRole("table", { name: "Backup history" });
    openRowMenu(`Actions for ${OLDER_BACKUP.name}`);
    fireEvent.click(screen.getByRole("menuitem", { name: "Restore Backup" }));

    expect(screen.getByLabelText("Choose a stored backup")).toHaveValue("b0");
    expect(screen.getByRole("button", { name: "Restore backup" })).toBeDisabled();
    expect(fetchSpy.mock.calls.some(([input, init]) => String(input).includes("/restore") && init?.method === "POST")).toBe(false);
  });

  it("opens the correct backup details modal", async () => {
    mockApi(backupRoutes());
    renderSettings("SUPER_ADMIN");
    await screen.findByRole("table", { name: "Backup history" });
    openRowMenu(`Actions for ${BACKUP.name}`);
    fireEvent.click(screen.getByRole("menuitem", { name: "View Details" }));

    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByRole("heading", { name: "Backup details" })).toBeInTheDocument();
    expect(within(dialog).getAllByText(BACKUP.name).length).toBeGreaterThan(0);
    expect(within(dialog).getByText("geo_tree")).toBeInTheDocument();
    expect(within(dialog).getByText("Manual backup")).toBeInTheDocument();
    expect(within(dialog).getByText("super@example.test")).toBeInTheDocument();
    expect(within(dialog).getByText(BACKUP.sha256)).toBeInTheDocument();
    expect(within(dialog).getByText("13")).toBeInTheDocument();
  });

  it("creates a backup only after the three-step workflow and password confirmation", async () => {
    const created = { ...BACKUP, id: "b2", name: "VANE_Backup_2026-12-09_04-00-00.zip" };
    const fetchSpy = mockApi(backupRoutes({
      "/api/v1/admin/backups": { items: [], total: 0, page: 1, pageSize: 10 },
      "POST /api/v1/admin/backups": created,
    }));
    renderSettings("SUPER_ADMIN");
    fireEvent.click(await screen.findByRole("button", { name: "Create Backup" }));

    let dialog = screen.getByRole("dialog");
    expect(within(dialog).getByRole("heading", { name: "Create a VANE Backup" })).toBeInTheDocument();
    expect(completedPostCalls(fetchSpy, "/api/v1/admin/backups")).toHaveLength(0);

    fireEvent.click(within(dialog).getByRole("button", { name: "Continue" }));
    dialog = screen.getByRole("dialog");
    expect(within(dialog).getByRole("heading", { name: "Backup Contents" })).toBeInTheDocument();
    for (const label of ["Database", "Tree photos", "Leaf assessment photos", "AI model assets"]) {
      expect(within(dialog).getByText(label)).toBeInTheDocument();
    }
    const boxes = within(dialog).getAllByRole("checkbox");
    expect(boxes).toHaveLength(4);
    for (const box of boxes) expect(box).toBeChecked();
    expect(within(dialog).getByText("4 of 4 components included")).toBeInTheDocument();
    expect(within(dialog).getByText(/not part of this central backup/)).toBeInTheDocument();

    fireEvent.click(within(dialog).getByRole("button", { name: "Continue" }));
    dialog = screen.getByRole("dialog");
    expect(within(dialog).getByRole("heading", { name: "Confirm Backup Creation" })).toBeInTheDocument();
    expect(within(dialog).getByText("Included in this backup")).toBeInTheDocument();
    expect(within(dialog).queryByText("Not included")).not.toBeInTheDocument();
    const password = within(dialog).getByLabelText(/Current password/);
    expect(password).toHaveAttribute("type", "password");
    expect(password).toHaveAttribute("autocomplete", "current-password");
    fireEvent.change(password, { target: { value: "field-tester-pass-1" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Create Backup" }));

    expect(await screen.findByText("Backup created")).toBeInTheDocument();
    expect(screen.getByText(/VANE_Backup_2026-12-09_04-00-00\.zip · 117\.7 MB/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Download backup" }));
    expect(screen.getByRole("heading", { name: "Download Backup Archive" })).toBeInTheDocument();
    const posts = completedPostCalls(fetchSpy, "/api/v1/admin/backups");
    expect(posts).toHaveLength(1);
    expect(JSON.parse(String(posts[0][1]?.body))).toEqual({
      password: "field-tester-pass-1",
      components: ["database", "tree_images", "leaf_assessments", "ai_runtime"],
    });
  });

  it("requires at least one selected component before continuing", async () => {
    mockApi(backupRoutes());
    renderSettings("SUPER_ADMIN");
    fireEvent.click(await screen.findByRole("button", { name: "Create Backup" }));
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));

    const dialog = screen.getByRole("dialog");
    for (const box of within(dialog).getAllByRole("checkbox")) fireEvent.click(box);
    expect(within(dialog).getByText("0 of 4 components included")).toBeInTheDocument();
    expect(within(dialog).getByRole("alert")).toHaveTextContent("Select at least one component to continue.");
    expect(within(dialog).getByRole("button", { name: "Continue" })).toBeDisabled();

    fireEvent.click(within(dialog).getByRole("button", { name: "Select all" }));
    for (const box of within(dialog).getAllByRole("checkbox")) expect(box).toBeChecked();
    expect(within(dialog).getByRole("button", { name: "Continue" })).toBeEnabled();
  });

  it("sends only the checked components and summarizes the selection before creation", async () => {
    const created = { ...BACKUP, id: "b3", components: ["database", "tree_images", "ai_runtime"] };
    const fetchSpy = mockApi(backupRoutes({
      "/api/v1/admin/backups": { items: [], total: 0, page: 1, pageSize: 10 },
      "POST /api/v1/admin/backups": created,
    }));
    renderSettings("SUPER_ADMIN");
    fireEvent.click(await screen.findByRole("button", { name: "Create Backup" }));
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));

    let dialog = screen.getByRole("dialog");
    const leaf = within(dialog).getByRole("checkbox", { name: /Leaf assessment photos/ });
    fireEvent.click(leaf);
    expect(leaf).not.toBeChecked();
    expect(within(dialog).getByText("3 of 4 components included")).toBeInTheDocument();

    fireEvent.click(within(dialog).getByRole("button", { name: "Continue" }));
    dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText("Included in this backup")).toBeInTheDocument();
    expect(within(dialog).getByText("Not included")).toBeInTheDocument();
    expect(within(dialog).getByText(/Unchecked components will not be included in the generated archive/)).toBeInTheDocument();
    expect(within(dialog).getByText(/replace the database while the existing photo storage remains unchanged/)).toBeInTheDocument();

    fireEvent.change(within(dialog).getByLabelText(/Current password/), { target: { value: "field-tester-pass-1" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Create Backup" }));
    expect(await screen.findByText("Backup created")).toBeInTheDocument();

    const posts = completedPostCalls(fetchSpy, "/api/v1/admin/backups");
    expect(JSON.parse(String(posts[0][1]?.body))).toEqual({
      password: "field-tester-pass-1",
      components: ["database", "tree_images", "ai_runtime"],
    });
  });

  it("reports an incorrect create password and clears it without claiming a backup", async () => {
    mockApi(backupRoutes({
      "/api/v1/admin/backups": { items: [], total: 0, page: 1, pageSize: 10 },
      "POST /api/v1/admin/backups": MOCK_ERROR(403, "INCORRECT_PASSWORD", "Incorrect password. The operation was cancelled."),
    }));
    renderSettings("SUPER_ADMIN");
    fireEvent.click(await screen.findByRole("button", { name: "Create Backup" }));
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    fireEvent.change(screen.getByLabelText(/Current password/), { target: { value: "wrong-password" } });
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Create Backup" }));

    expect((await screen.findAllByText("Incorrect password. Backup creation was cancelled.")).length).toBeGreaterThan(0);
    expect(screen.queryByText("Backup created")).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Confirm Backup Creation" })).toBeInTheDocument();
    expect(screen.getByLabelText(/Current password/)).toHaveValue("");
  });

  it("confirms and authorizes a protected backup download with the password", async () => {
    const fetchSpy = mockApi(backupRoutes({ "POST /api/v1/admin/backups/b1/download": { ok: true } }));
    const anchor = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    renderSettings("SUPER_ADMIN");
    await screen.findByRole("table", { name: "Backup history" });
    openRowMenu(`Actions for ${BACKUP.name}`);
    fireEvent.click(screen.getByRole("menuitem", { name: "Download Backup" }));

    let dialog = screen.getByRole("dialog");
    expect(within(dialog).getByRole("heading", { name: "Download Backup Archive" })).toBeInTheDocument();
    fireEvent.change(within(dialog).getByLabelText(/Current password/), { target: { value: "field-tester-pass-1" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Download backup" }));

    expect(await screen.findByText("Download started")).toBeInTheDocument();
    const call = fetchSpy.mock.calls.find(([input, init]) => String(input).endsWith("/api/v1/admin/backups/b1/download") && init?.method === "POST");
    expect(call).toBeTruthy();
    expect(JSON.parse(String(call?.[1]?.body))).toEqual({ password: "field-tester-pass-1" });
    expect(anchor).toHaveBeenCalled();
    dialog = screen.queryByRole("dialog") as HTMLElement;
    expect(dialog).toBeNull();
  });

  it("validates a stored archive from the menu without asking for a password", async () => {
    const fetchSpy = mockApi(backupRoutes({ "POST /api/v1/admin/backups/b1/validate": VALIDATION }));
    renderSettings("SUPER_ADMIN");
    await screen.findByRole("table", { name: "Backup history" });
    openRowMenu(`Actions for ${BACKUP.name}`);
    fireEvent.click(screen.getByRole("menuitem", { name: "Validate Archive" }));

    let dialog = screen.getByRole("dialog");
    expect(within(dialog).getByRole("heading", { name: "Validate Backup Archive" })).toBeInTheDocument();
    expect(within(dialog).queryByLabelText(/password/i)).not.toBeInTheDocument();
    fireEvent.click(within(dialog).getByRole("button", { name: "Validate archive" }));

    dialog = await screen.findByRole("dialog", { name: /Archive validation passed/ });
    expect(within(dialog).getByText(VALIDATION.sha256)).toBeInTheDocument();
    expect(within(dialog).getByText(/No database, photo, or model data was changed/)).toBeInTheDocument();
    expect(fetchSpy.mock.calls.some(([input]) => String(input).endsWith("/api/v1/admin/backups/b1/validate"))).toBe(true);
    closeDialog(dialog);
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("keeps restore disabled until the archive passes validation, then requires a password", async () => {
    const fetchSpy = mockApi(backupRoutes({
      "POST /api/v1/admin/backups/b1/validate": VALIDATION,
      "POST /api/v1/admin/backups/b1/restore": MOCK_ERROR(403, "INCORRECT_PASSWORD", "Incorrect password. The operation was cancelled."),
    }));
    renderSettings("SUPER_ADMIN");
    await screen.findByRole("table", { name: "Backup history" });

    expect(screen.getByRole("button", { name: "Restore backup" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Validate archive" }));
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Validate archive" }));

    let dialog = await screen.findByRole("dialog", { name: /Archive validation passed/ });
    closeDialog(dialog);
    await waitFor(() => expect(screen.getByRole("button", { name: "Restore backup" })).toBeEnabled());

    fireEvent.click(screen.getByRole("button", { name: "Restore backup" }));
    dialog = screen.getByRole("dialog");
    expect(within(dialog).getByRole("heading", { name: "Confirm Restore" })).toBeInTheDocument();
    expect(within(dialog).getByText(/complete safety backup is created automatically/)).toBeInTheDocument();
    expect(within(dialog).getByText(/Only the components included in this archive will be restored/)).toBeInTheDocument();
    expect(within(dialog).getByText("Included in this archive")).toBeInTheDocument();
    fireEvent.change(within(dialog).getByLabelText(/Current password/), { target: { value: "wrong-password" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Restore Backup" }));

    expect((await screen.findAllByText("Incorrect password. Restore was cancelled.")).length).toBeGreaterThan(0);
    const restoreCall = fetchSpy.mock.calls.find(([input, init]) => String(input).endsWith("/api/v1/admin/backups/b1/restore") && init?.method === "POST");
    expect(JSON.parse(String(restoreCall?.[1]?.body))).toEqual({ confirm: true, password: "wrong-password" });
  });

  it("shows the archive's actual component list before a partial restore", async () => {
    const partial = { ...VALIDATION, components: ["database", "ai_runtime"] };
    mockApi(backupRoutes({
      "POST /api/v1/admin/backups/b1/validate": partial,
    }));
    renderSettings("SUPER_ADMIN");
    await screen.findByRole("table", { name: "Backup history" });
    fireEvent.click(screen.getByRole("button", { name: "Validate archive" }));
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Validate archive" }));
    const result = await screen.findByRole("dialog", { name: /Archive validation passed/ });
    closeDialog(result);

    fireEvent.click(await screen.findByRole("button", { name: "Restore backup" }));
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText(/Only the components included in this archive will be restored/)).toBeInTheDocument();
    expect(within(dialog).getByText("Included in this archive")).toBeInTheDocument();
    expect(within(dialog).getByText("Database · AI model assets")).toBeInTheDocument();
    expect(within(dialog).getByText("Not included")).toBeInTheDocument();
    expect(within(dialog).getByText("Tree photos · Leaf assessment photos")).toBeInTheDocument();
    expect(within(dialog).getByText("Database without matching photos")).toBeInTheDocument();
  });

  it("shows a completed restore in a dedicated result modal", async () => {
    mockApi(backupRoutes({
      "POST /api/v1/admin/backups/b1/validate": VALIDATION,
      "POST /api/v1/admin/backups/b1/restore": RESTORE_RESULT,
    }));
    renderSettings("SUPER_ADMIN");
    await screen.findByRole("table", { name: "Backup history" });
    fireEvent.click(screen.getByRole("button", { name: "Validate archive" }));
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Validate archive" }));
    let dialog = await screen.findByRole("dialog", { name: /Archive validation passed/ });
    closeDialog(dialog);
    fireEvent.click(await screen.findByRole("button", { name: "Restore backup" }));
    dialog = screen.getByRole("dialog");
    fireEvent.change(within(dialog).getByLabelText(/Current password/), { target: { value: "field-tester-pass-1" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Restore Backup" }));

    dialog = await screen.findByRole("dialog", { name: /Restore completed/ });
    expect(within(dialog).getByText(RESTORE_RESULT.safetyBackup.name)).toBeInTheDocument();
    expect(within(dialog).getByText(/was restored from the validated archive/)).toBeInTheDocument();
    expect(screen.queryByText(/Validation inspects the archive only/)).not.toBeInTheDocument();
  });

  it("shows the chosen upload file and keeps restore disabled until that file is validated", async () => {
    mockApi(backupRoutes());
    renderSettings("SUPER_ADMIN");
    await screen.findByRole("table", { name: "Backup history" });
    const input = screen.getByLabelText("Choose a VANE backup ZIP file") as HTMLInputElement;
    const first = new File([new Uint8Array(2048)], "first-download.zip", { type: "application/zip" });
    fireEvent.change(input, { target: { files: [first] } });

    expect(screen.getByText(/first-download\.zip/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Replace backup file" })).toBeInTheDocument();
    expect(screen.getByText("Accepted format: .zip")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Validate archive" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Restore backup" })).toBeDisabled();

    const second = new File([new Uint8Array(4096)], "second-download.zip", { type: "application/zip" });
    fireEvent.change(input, { target: { files: [second] } });
    expect(screen.getByText(/second-download\.zip/)).toBeInTheDocument();
    expect(screen.queryByText(/first-download\.zip/)).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Restore backup" })).toBeDisabled();

    fireEvent.click(screen.getByRole("button", { name: "Remove file" }));
    expect(screen.getByText("No file selected")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Restore backup" })).toBeDisabled();
  });

  it("invalidates a passed validation when another archive is selected", async () => {
    mockApi(backupRoutes({
      "/api/v1/admin/backups": { items: [BACKUP, OLDER_BACKUP], total: 2, page: 1, pageSize: 10 },
      "POST /api/v1/admin/backups/b1/validate": VALIDATION,
    }));
    renderSettings("SUPER_ADMIN");
    await screen.findByRole("table", { name: "Backup history" });
    fireEvent.click(screen.getByRole("button", { name: "Validate archive" }));
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Validate archive" }));
    const dialog = await screen.findByRole("dialog", { name: /Archive validation passed/ });
    closeDialog(dialog);
    await waitFor(() => expect(screen.getByRole("button", { name: "Restore backup" })).toBeEnabled());

    fireEvent.change(screen.getByLabelText("Choose a stored backup"), { target: { value: "b0" } });
    expect(screen.getByRole("button", { name: "Restore backup" })).toBeDisabled();
  });

  it("requires the current password before deleting a backup", async () => {
    const fetchSpy = mockApi(backupRoutes({ "DELETE /api/v1/admin/backups/b1": { id: "b1", status: "DELETED" } }));
    renderSettings("SUPER_ADMIN");
    await screen.findByRole("table", { name: "Backup history" });
    openRowMenu(`Actions for ${BACKUP.name}`);
    fireEvent.click(screen.getByRole("menuitem", { name: "Delete Backup" }));

    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByRole("heading", { name: "Delete Backup" })).toBeInTheDocument();
    expect(within(dialog).getAllByText(BACKUP.name).length).toBeGreaterThan(0);
    fireEvent.change(within(dialog).getByLabelText(/Current password/), { target: { value: "field-tester-pass-1" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Delete backup" }));

    expect(await screen.findByText("Backup deleted")).toBeInTheDocument();
    const call = fetchSpy.mock.calls.find(([input, init]) => String(input).endsWith("/api/v1/admin/backups/b1") && init?.method === "DELETE");
    expect(JSON.parse(String(call?.[1]?.body))).toEqual({ password: "field-tester-pass-1" });
  });

  it("shows the latest release in a compact table with menu-only actions", async () => {
    const fetchSpy = mockApi({
      "/api/v1/auth/me": ME,
      "/api/v1/local-model-console/models": MODELS,
      "/api/v1/local-model-console/releases": RELEASES,
      "/api/v1/local-model-console/releases/baseline-12/download": { ok: true },
    });
    const anchor = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    renderSettings("ADMIN");
    const table = await screen.findByRole("table", { name: "Latest release" });
    expect(within(table).getAllByRole("columnheader").map((header) => header.textContent)).toEqual([
      "Model", "APK Size", "Bundled Model", "Architecture", "Status", "Actions",
    ]);
    expect(within(table).getByText("Model v12")).toBeInTheDocument();
    expect(within(table).getByText("205.3 MB")).toBeInTheDocument();
    expect(within(table).getByText("DINOv2 ViT-S/14")).toBeInTheDocument();
    expect(within(table).getByText("Ready")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Download APK" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Download ZIP" })).not.toBeInTheDocument();
    expect(screen.queryByText(/0.8.5\+local/)).not.toBeInTheDocument();

    openRowMenu("Actions for model v12");
    expect(screen.getByRole("menuitem", { name: "Download APK" })).toBeInTheDocument();
    expect(screen.getByRole("menuitem", { name: "Download ZIP" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("menuitem", { name: "Download APK" }));
    expect(await screen.findByText("APK download started")).toBeInTheDocument();
    expect(fetchSpy.mock.calls.some(([input]) => String(input).endsWith("/api/v1/local-model-console/releases/baseline-12/download"))).toBe(true);
    expect(anchor).toHaveBeenCalled();

    openRowMenu("Actions for model v12");
    fireEvent.click(screen.getByRole("menuitem", { name: "More Details" }));

    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText("0.8.5+local.22.experimental.model.20")).toBeInTheDocument();
    expect(within(dialog).getByText("a".repeat(64))).toBeInTheDocument();
    expect(within(dialog).getByText("com.geotree.app")).toBeInTheDocument();
    expect(within(dialog).getByText("16")).toBeInTheDocument();
    expect(within(dialog).getByText("071b9904d58bd907b6bfb5520555d55f31f29b2b7436b3218067d827efe43321")).toBeInTheDocument();
  });

  it("keeps unapproved candidates out of the latest release and paginates the history", async () => {
    const baseline = { ...RELEASES.items[0], createdAt: "2026-11-06T10:00:00Z" };
    const candidate = { ...RELEASES.items[0], id: "candidate-20", releaseType: "MODEL", modelVersion: 20,
      modelApprovalStatus: "NOT_APPROVED_CANDIDATE", releaseStatus: "STANDARD", createdAt: "2026-12-10T10:00:00Z",
      appVersion: "0.8.5+local.30", apkSha256: "e".repeat(64), zipSha256: undefined, zipPath: undefined };
    const older = Array.from({ length: 10 }, (_, index) => ({
      ...RELEASES.items[0], id: `model-${11 - index}`, releaseType: "MODEL", modelVersion: 11 - index,
      modelApprovalStatus: "APPROVED", appVersion: `0.8.4+local.${11 - index}`,
      createdAt: `2026-10-${String(10 + index).padStart(2, "0")}T10:00:00Z`, apkSha256: `${index}`.repeat(64),
    }));
    const models = { ...MODELS, items: [...MODELS.items, { version: 20, status: "READY", approved: false, eligibleForApk: false,
      createdAt: "2026-12-01T10:00:00Z", manifest: { modelDisplayName: "DINOv2 ViT-S/14" } }] };
    mockApi({
      "/api/v1/auth/me": ME,
      "/api/v1/local-model-console/models": models,
      "/api/v1/local-model-console/releases": { items: [candidate, ...older, baseline] },
    });
    renderSettings("ADMIN");

    const latest = await screen.findByRole("table", { name: "Latest release" });
    expect(within(latest).getByText("Model v12")).toBeInTheDocument();
    expect(within(latest).queryByText("Model v20")).not.toBeInTheDocument();

    const previous = screen.getByRole("table", { name: "Previous releases" });
    // 11 previous releases (10 older models + the unapproved candidate), 10 per page.
    expect(within(previous).getAllByRole("row")).toHaveLength(11);
    expect(within(previous).getByText("Model v20")).toBeInTheDocument();
    expect(within(previous).queryByText("Model v2")).not.toBeInTheDocument();
    expect(screen.getByText("1–10 of 11 releases")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Next page" }));
    expect(await within(previous).findByText("Model v2")).toBeInTheDocument();
    expect(within(previous).queryByText("Model v20")).not.toBeInTheDocument();
  });

  it("opens details for the selected previous release, not the latest", async () => {
    const baseline = { ...RELEASES.items[0], createdAt: "2026-11-06T10:00:00Z" };
    const older = { ...RELEASES.items[0], id: "model-11", releaseType: "MODEL", modelVersion: 11,
      modelApprovalStatus: "APPROVED", appVersion: "0.8.4+local.11", apkSha256: "f".repeat(64),
      signerSha256: undefined, zipSha256: undefined, zipPath: undefined, createdAt: "2026-10-02T10:00:00Z" };
    mockApi({
      "/api/v1/auth/me": ME,
      "/api/v1/local-model-console/models": MODELS,
      "/api/v1/local-model-console/releases": { items: [older, baseline] },
    });
    renderSettings("ADMIN");
    const previous = await screen.findByRole("table", { name: "Previous releases" });
    openRowMenu("Actions for model v11");
    fireEvent.click(screen.getByRole("menuitem", { name: "More Details" }));

    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText("0.8.4+local.11")).toBeInTheDocument();
    const signingRow = within(dialog).getByText("Signing identity").closest("div") as HTMLElement;
    expect(signingRow.textContent).toContain("—");

    closeDialog(dialog);
    openRowMenu("Actions for model v11");
    expect(screen.queryByRole("menuitem", { name: "Download ZIP" })).not.toBeInTheDocument();
    expect(within(previous).getByText("Model v11")).toBeInTheDocument();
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
