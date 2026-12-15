import { request } from "@/api/client";

export interface Reminder {
  id: string;
  category: string;
  categoryLabel: string;
  treeId: string;
  treeCode: string | null;
  sourceType: "maintenance_task" | "assessment" | "tree";
  sourceId: string;
  title: string;
  message: string;
  dueAt: string | null;
  scheduled: boolean;
}

export interface ReminderList {
  generatedAt: string;
  items: Reminder[];
  counts: Record<string, number>;
  categories: Array<{ id: string; label: string }>;
}

export function getReminders() {
  return request<ReminderList>("/api/v1/reminders");
}

export function cancelReminder(reminderId: string) {
  return request<Reminder>(`/api/v1/reminders/${encodeURIComponent(reminderId)}/cancel`, { method: "POST" });
}

export function rescheduleReminder(reminderId: string, dueAt: string) {
  return request<Reminder>(`/api/v1/reminders/${encodeURIComponent(reminderId)}/reschedule`, { method: "POST", json: { dueAt } });
}
