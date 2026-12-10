import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";

import { ToastProvider } from "@/components/ui/Toast";
import type { ConditionStylesResponse } from "@/api/types";
import { TagsPage } from "@/features/tags/TagsPage";
import { conditionColors, conditionKeyOf } from "@/lib/conditions";

const PALETTE = [
  { key: "leaf", label: "Leaf green", hex: "#2E7D4F", outlineHex: "#FFFFFF" },
  { key: "orange", label: "Orange", hex: "#E07A1F", outlineHex: "#FFFFFF" },
  { key: "white", label: "White", hex: "#FFFFFF", outlineHex: "#1F3D2B" },
  { key: "berry", label: "Berry", hex: "#8A3B5C", outlineHex: "#FFFFFF" },
];

const state = { spotting: "orange", patched: [] as unknown[], status: 200 };

function stylesBody(): ConditionStylesResponse {
  return {
    items: [
      { classKey: "healthy", name: "Healthy", colorKey: "leaf", hexColor: "#2E7D4F", outlineHex: "#FFFFFF", updatedAt: "2026-12-05T00:00:00Z" },
      { classKey: "spotting", name: "Spotting", colorKey: state.spotting, hexColor: state.spotting === "berry" ? "#8A3B5C" : "#E07A1F",
        outlineHex: "#FFFFFF", updatedAt: "2026-12-05T00:00:00Z" },
      { classKey: "powdery_mildew", name: "Powdery Mildew", colorKey: "white", hexColor: "#FFFFFF", outlineHex: "#1F3D2B", updatedAt: "2026-12-05T00:00:00Z" },
    ],
    palette: PALETTE,
  };
}

function mockApi() {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const url = new URL(String(input), "http://localhost");
    if (url.pathname === "/api/v1/condition-styles") {
      return new Response(JSON.stringify(stylesBody()), { status: 200, headers: { "Content-Type": "application/json" } });
    }
    if (url.pathname.startsWith("/api/v1/admin/condition-styles/")) {
      const body = JSON.parse(String(init?.body ?? "{}"));
      state.patched.push({ path: url.pathname, body });
      if (state.status !== 200) {
        return new Response(JSON.stringify({ error: { code: "ADMIN_REQUIRED", message: "Administrator access is required." } }), {
          status: state.status, headers: { "Content-Type": "application/json" },
        });
      }
      state.spotting = body.colorKey;
      return new Response(JSON.stringify(stylesBody().items[1]), { status: 200, headers: { "Content-Type": "application/json" } });
    }
    return new Response(JSON.stringify({ error: { code: "NOT_FOUND", message: "Not found." } }), { status: 404 });
  });
}

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ToastProvider>
        <MemoryRouter initialEntries={["/tags"]}>
          <Routes>
            <Route path="/tags" element={<TagsPage />} />
          </Routes>
        </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  state.spotting = "orange";
  state.patched = [];
  state.status = 200;
});

afterEach(() => vi.restoreAllMocks());

describe("Tags page", () => {
  it("shows exactly the three fixed leaf conditions", async () => {
    mockApi();
    renderPage();

    expect(await screen.findByRole("heading", { name: "Tags" })).toBeInTheDocument();
    expect(screen.getByText("Manage the colors used to identify the latest tamarind leaf assessment on the field map.")).toBeInTheDocument();
    await screen.findByTestId("condition-healthy");
    expect(document.querySelectorAll('[data-testid^="condition-"]')).toHaveLength(3);
    expect(screen.getByTestId("condition-healthy")).toHaveTextContent("Healthy");
    expect(screen.getByTestId("condition-spotting")).toHaveTextContent("Spotting");
    expect(screen.getByTestId("condition-powdery_mildew")).toHaveTextContent("Powdery Mildew");
  });

  it("offers no way to create, rename, delete or assign a condition", async () => {
    mockApi();
    renderPage();
    await screen.findByTestId("condition-healthy");

    expect(screen.queryByRole("button", { name: /new tag/i })).toBeNull();
    expect(screen.queryByRole("button", { name: /delete/i })).toBeNull();
    expect(screen.queryByRole("button", { name: /rename|edit /i })).toBeNull();
    expect(screen.queryByRole("textbox")).toBeNull();
    // Nothing to save until a colour actually changes.
    expect(screen.getByTestId("save-healthy")).toBeDisabled();
  });

  it("saves a colour change and updates the marker preview", async () => {
    mockApi();
    renderPage();
    await screen.findByTestId("condition-spotting");

    fireEvent.click(screen.getByRole("radio", { name: "Berry for Spotting" }));
    const save = screen.getByTestId("save-spotting");
    await waitFor(() => expect(save).toBeEnabled());
    fireEvent.click(save);

    await waitFor(() => expect(state.patched).toHaveLength(1));
    expect(state.patched[0]).toEqual({ path: "/api/v1/admin/condition-styles/spotting", body: { colorKey: "berry" } });

    await waitFor(() => {
      const marker = screen.getByTestId("condition-spotting").querySelector("span[aria-hidden]") as HTMLElement;
      expect(marker.style.background).toContain("rgb(138, 59, 92)");
    });
    await waitFor(() => expect(screen.getByTestId("save-spotting")).toBeDisabled());
  });

  it("reports a rejected colour change instead of pretending it saved", async () => {
    state.status = 403;
    mockApi();
    renderPage();
    await screen.findByTestId("condition-healthy");

    fireEvent.click(screen.getByRole("radio", { name: "Berry for Healthy" }));
    fireEvent.click(screen.getByTestId("save-healthy"));

    expect(await screen.findByRole("alert")).toHaveTextContent("Administrator access is required.");
  });
});

describe("condition colours", () => {
  it("resolves classifier class names to canonical keys", () => {
    expect(conditionKeyOf("Healthy")).toBe("healthy");
    expect(conditionKeyOf("Spotting")).toBe("spotting");
    expect(conditionKeyOf("Powdery Mildew")).toBe("powdery_mildew");
    expect(conditionKeyOf("POWDERY-MILDEW")).toBe("powdery_mildew");
    expect(conditionKeyOf("Rust")).toBeNull();
    expect(conditionKeyOf(null)).toBeNull();
  });

  it("falls back to the documented defaults when no configuration loaded", () => {
    const colors = conditionColors(undefined);
    expect(colors.healthy.hex).toBe("#2E7D4F");
    expect(colors.spotting.hex).toBe("#E07A1F");
    expect(colors.powdery_mildew.hex).toBe("#FFFFFF");
    expect(colors.powdery_mildew.outline).toBe("#1F3D2B");
  });

  it("uses saved colours when the server returns them", () => {
    const colors = conditionColors(stylesBody().items);
    expect(colors.spotting.hex).toBe("#E07A1F");
  });
});
