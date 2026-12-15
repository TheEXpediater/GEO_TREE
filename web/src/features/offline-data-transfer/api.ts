import { downloadProtectedFile, request, uploadWithProgress } from "@/api/client";

export interface ImportPreview {
  stageToken: string;
  format: "zip" | "xlsx";
  counts: Record<string, number>;
  rows: Array<Record<string, string>>;
}

export interface ImportResult {
  created: number;
  skipped: number;
  conflicts: Array<{ id: string; reason: string }>;
  assessments: number;
  activityLogsReviewed: number;
}

/** Excel workbook by default; the ZIP package stays available for older installations. */
export async function exportTrees(ids: string[], format: "xlsx" | "zip" = "xlsx") {
  const stamp = new Date().toISOString().slice(0, 10);
  const name = `VANE_tree_data_${stamp}.${format}`;
  await downloadProtectedFile("/api/v1/admin/data-transfer/exports/trees", name, { method: "POST", json: { treeIds: ids, format } });
}

export function validateImport(file: File) {
  const form = new FormData();
  form.append("file", file);
  return uploadWithProgress<ImportPreview>("/api/v1/admin/data-transfer/imports/validate", form, () => {});
}

export function commitImport(stageToken: string, password: string) {
  return request<ImportResult>("/api/v1/admin/data-transfer/imports/commit", { method: "POST", json: { stageToken, confirm: true, password } });
}

export function cancelImport(stageToken: string) {
  return request<{ cancelled: boolean }>("/api/v1/admin/data-transfer/imports/cancel", { method: "POST", json: { stageToken } });
}
