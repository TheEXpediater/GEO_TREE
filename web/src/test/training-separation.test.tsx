import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { writeSession } from "@/api/client";
import { useDeleteClassImage, useRetrain, useUploadClassImages } from "@/api/hooks";

const requests: Array<{ method: string; path: string }> = [];

class UploadXhr {
  upload: XMLHttpRequestUpload = {} as XMLHttpRequestUpload;
  status = 200;
  responseText = JSON.stringify({ uploaded: [], rejected: [], embeddingsComputed: 0, datasetVersion: 1, job: null });
  onload: (() => void) | null = null;
  onerror: (() => void) | null = null;

  open(method: string, path: string) {
    requests.push({ method, path });
  }
  setRequestHeader() {}
  send() {
    this.onload?.();
  }
}

function wrapper({ children }: { children: ReactNode }) {
  return <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>{children}</QueryClientProvider>;
}

describe("image actions stay separate from training", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    writeSession(null);
    requests.length = 0;
  });

  it("uploads a batch and deletes a record without calling the training endpoint", async () => {
    writeSession({ token: "test-token", expiresAt: new Date(Date.now() + 60_000).toISOString(), user: { email: "admin@example.test", display_name: "Admin", role: "ADMIN" } });
    vi.stubGlobal("XMLHttpRequest", UploadXhr);
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      requests.push({ method: init?.method ?? "GET", path: String(input).split("?")[0] });
      return new Response(null, { status: 204 });
    }));
    const upload = renderHook(() => useUploadClassImages("class-1"), { wrapper });
    await act(async () => upload.result.current.mutateAsync({ files: [new File(["a"], "a.png"), new File(["b"], "b.png")], onProgress: () => {} }));
    const remove = renderHook(() => useDeleteClassImage("class-1"), { wrapper });
    await act(async () => remove.result.current.mutateAsync("image-1"));

    expect(requests).toEqual([
      { method: "POST", path: "/api/v1/admin/classifiers/class-1/images" },
      { method: "DELETE", path: "/api/v1/admin/classifiers/class-1/images/image-1" },
    ]);
  });

  it("starts a run only through the explicit Train mutation", async () => {
    writeSession({ token: "test-token", expiresAt: new Date(Date.now() + 60_000).toISOString(), user: { email: "admin@example.test", display_name: "Admin", role: "ADMIN" } });
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      requests.push({ method: init?.method ?? "GET", path: new URL(String(input), "http://localhost").pathname });
      return new Response(JSON.stringify({ jobId: "job-1", status: "QUEUED", trigger: "MANUAL" }), { status: 202 });
    }));
    const train = renderHook(() => useRetrain(), { wrapper });
    await act(async () => train.result.current.mutateAsync());
    expect(requests).toEqual([{ method: "POST", path: "/api/v1/admin/ai/retrain" }]);
  });
});
