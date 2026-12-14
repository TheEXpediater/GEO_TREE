import { downloadProtectedFile, request, uploadWithProgress } from "@/api/client";

export interface ImportPreview { stageToken: string; counts: Record<string, number>; rows: Array<Record<string, string>>; }

export async function exportTrees(ids: string[]) {
  await downloadProtectedFile("/api/v1/admin/data-transfer/exports/trees", `VANE_Data_Export_${new Date().toISOString().slice(0, 10)}.zip`, { method: "POST", json: { treeIds: ids } });
}
export function validateImport(file: File) { const form = new FormData(); form.append("file", file); return uploadWithProgress<ImportPreview>("/api/v1/admin/data-transfer/imports/validate", form, () => {}); }
export function commitImport(stageToken: string, password: string) { return request<{ created: number; skipped: number; conflicts: Array<unknown>; assessments: number }>("/api/v1/admin/data-transfer/imports/commit", { method: "POST", json: { stageToken, confirm: true, password } }); }
export function cancelImport(stageToken: string) { return request<{ cancelled: boolean }>("/api/v1/admin/data-transfer/imports/cancel", { method: "POST", json: { stageToken } }); }
