import { request } from "@/api/client";

export type TaskStatus = "PENDING" | "IN_PROGRESS" | "COMPLETED" | "SKIPPED";

export interface HistoryEntry {
  at: string;
  action: string;
  by: string | null;
  byName: string | null;
  previous?: string | null;
}

export interface MaintenanceItem {
  taskId: string;
  title: string;
  description: string | null;
  status: TaskStatus;
  scheduledFor: string | null;
  createdBy: string | null;
  createdByName: string | null;
  createdAt: string | null;
  updatedBy: string | null;
  updatedByName: string | null;
  updatedAt: string | null;
  completedBy: string | null;
  completedByName: string | null;
  completedAt: string | null;
  completionNote: string | null;
  history: HistoryEntry[];
}

export interface MaintenancePlan {
  id: string;
  treeId: string;
  source: "assessment" | "manual";
  assessmentId: string | null;
  assessmentClass: string | null;
  title: string;
  createdBy: string | null;
  createdByName: string | null;
  createdAt: string | null;
  updatedBy: string | null;
  updatedByName: string | null;
  updatedAt: string | null;
  items: MaintenanceItem[];
  counts: Record<string, number>;
}

export interface FieldNote {
  id: string;
  treeId: string;
  content: string;
  authorEmail: string | null;
  authorName: string | null;
  createdAt: string | null;
  updatedAt: string | null;
  updatedBy: string | null;
  updatedByName: string | null;
  relatedAssessmentId: string | null;
  relatedPlanId: string | null;
}

export interface TreeMaintenance {
  treeId: string;
  treeCode: string;
  archived: boolean;
  notes: FieldNote[];
  plans: MaintenancePlan[];
  counts: Record<string, number>;
}

export const STATUS_LABELS: Record<TaskStatus, string> = {
  PENDING: "Pending",
  IN_PROGRESS: "In progress",
  COMPLETED: "Completed",
  SKIPPED: "Skipped",
};

export function getTreeMaintenance(treeId: string) {
  return request<TreeMaintenance>(`/api/v1/maintenance/trees/${treeId}`);
}

export function addNote(treeId: string, body: { content: string; relatedAssessmentId?: string; relatedPlanId?: string }) {
  return request<FieldNote>(`/api/v1/maintenance/trees/${treeId}/notes`, { method: "POST", json: body });
}

export function updateNote(noteId: string, content: string) {
  return request<FieldNote>(`/api/v1/maintenance/notes/${noteId}`, { method: "PATCH", json: { content } });
}

export function deleteNote(noteId: string) {
  return request<{ deleted: boolean }>(`/api/v1/maintenance/notes/${noteId}`, { method: "DELETE" });
}

export function createPlan(treeId: string, body: { title?: string; assessmentId?: string; items: Array<{ title: string; description?: string; scheduledFor?: string | null }> }) {
  return request<MaintenancePlan>(`/api/v1/maintenance/trees/${treeId}/plans`, { method: "POST", json: body });
}

export function deletePlan(planId: string) {
  return request<{ deleted: boolean }>(`/api/v1/maintenance/plans/${planId}`, { method: "DELETE" });
}

export function addItem(planId: string, body: { title: string; description?: string; scheduledFor?: string | null }) {
  return request<MaintenancePlan>(`/api/v1/maintenance/plans/${planId}/items`, { method: "POST", json: body });
}

export interface ItemUpdateBody {
  title?: string;
  description?: string;
  status?: TaskStatus;
  scheduledFor?: string | null;
  clearSchedule?: boolean;
  completionNote?: string;
}

export function updateItem(planId: string, taskId: string, body: ItemUpdateBody) {
  return request<MaintenancePlan>(`/api/v1/maintenance/plans/${planId}/items/${taskId}`, { method: "PATCH", json: body });
}

export function removeItem(planId: string, taskId: string) {
  return request<MaintenancePlan>(`/api/v1/maintenance/plans/${planId}/items/${taskId}`, { method: "DELETE" });
}
