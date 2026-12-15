import { Bell, BellOff, CalendarClock, ClipboardCheck, Link2 } from "lucide-react";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";

import { Badge, Card, EmptyState, ErrorState, PageHeader, Skeleton, errorMessage } from "@/components/ui/Display";
import { Button } from "@/components/ui/Button";
import { Field, Input } from "@/components/ui/Form";
import { Segmented } from "@/components/ui/Navigation";
import { ConfirmActionDialog } from "@/components/ui/Overlay";
import { useToast } from "@/components/ui/Toast";
import { formatDateTime } from "@/lib/format";

import { cancelReminder, getReminders, rescheduleReminder, type Reminder } from "./api";

type Filter = "all" | "due" | "unscheduled";

/**
 * Notifications & reminders (Module 3.4.17). Each row is derived from a real record, so the list
 * never drifts from the tree, assessment or checklist it points at.
 */
export function RemindersPage({ canManage }: { canManage: boolean }) {
  const toast = useToast();
  const queryClient = useQueryClient();
  const query = useQuery({ queryKey: ["reminders"], queryFn: getReminders });
  const [filter, setFilter] = useState<Filter>("due");
  const [target, setTarget] = useState<Reminder | null>(null);
  const [action, setAction] = useState<"cancel" | "reschedule" | null>(null);
  const [dueDate, setDueDate] = useState("");
  const [error, setError] = useState("");

  const cancelMutation = useMutation({
    mutationFn: (reminder: Reminder) => cancelReminder(reminder.id),
    onSuccess: () => { setAction(null); setTarget(null); toast.success("Reminder dismissed"); void queryClient.invalidateQueries({ queryKey: ["reminders"] }); },
    onError: (e) => setError(errorMessage(e)),
  });
  const rescheduleMutation = useMutation({
    mutationFn: (reminder: Reminder) => rescheduleReminder(reminder.id, new Date(`${dueDate}T09:00:00`).toISOString()),
    onSuccess: () => { setAction(null); setTarget(null); toast.success("Reminder rescheduled"); void queryClient.invalidateQueries({ queryKey: ["reminders"] }); },
    onError: (e) => setError(errorMessage(e)),
  });

  const items = (query.data?.items ?? []).filter((item) => filter === "all" || (filter === "due" ? item.scheduled : !item.scheduled));
  const dueCount = (query.data?.items ?? []).filter((item) => item.scheduled).length;
  const openCount = query.data?.items.length ?? 0;

  function open(reminder: Reminder, next: "cancel" | "reschedule") {
    setTarget(reminder);
    setAction(next);
    setError("");
    setDueDate(reminder.dueAt ? reminder.dueAt.slice(0, 10) : new Date().toISOString().slice(0, 10));
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Monitoring"
        title="Notifications & reminders"
        description="Follow-ups, pending assessments and incomplete tree records. Each reminder comes from a tree record, an assessment or a scheduled checklist item. Phones keep their copy offline."
      />
      <Card data-tour="reminders">
        <div className="flex flex-wrap items-center gap-3 border-b border-line p-4">
          <Segmented label="Reminder filter" value={filter} onChange={(next) => setFilter(next as Filter)}
            options={[{ id: "due", label: `Scheduled (${dueCount})` }, { id: "unscheduled", label: "Not scheduled" }, { id: "all", label: `All (${openCount})` }]} />
          <p className="text-[13px] text-ink-muted">Reminders without a date stay listed but never create a timed phone notification.</p>
        </div>

        {query.isLoading ? (
          <div className="space-y-2 p-4">{Array.from({ length: 5 }, (_, i) => <Skeleton key={i} className="h-14" />)}</div>
        ) : query.error ? (
          <ErrorState className="m-4" error={query.error} onRetry={() => query.refetch()} />
        ) : items.length === 0 ? (
          <EmptyState className="m-4" icon={BellOff} title="Nothing needs attention"
            description="Follow-ups appear here when a checklist item has a schedule, an assessment records a disease, or a tree record is incomplete." />
        ) : (
          <ul className="divide-y divide-line">
            {items.map((reminder) => (
              <li key={reminder.id} className="flex flex-wrap items-start gap-3 p-4">
                <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-moss-soft text-forest">
                  {reminder.category === "MAINTENANCE_FOLLOW_UP" || reminder.category === "SCHEDULED_INSPECTION"
                    ? <ClipboardCheck className="h-4 w-4" aria-hidden />
                    : reminder.scheduled ? <CalendarClock className="h-4 w-4" aria-hidden /> : <Bell className="h-4 w-4" aria-hidden />}
                </span>
                <div className="min-w-0 flex-1">
                  <p className="flex flex-wrap items-center gap-2 text-sm font-medium">
                    {reminder.title}
                    <Badge tone={reminder.scheduled ? "amber" : "neutral"}>{reminder.categoryLabel}</Badge>
                  </p>
                  <p className="text-[13px] text-ink-muted">{reminder.message}</p>
                  <p className="mt-1 flex flex-wrap items-center gap-3 text-xs text-ink-faint">
                    {reminder.treeCode ? <Link to={`/trees/${reminder.treeId}`} className="inline-flex items-center gap-1 font-medium text-forest hover:underline"><Link2 className="h-3 w-3" aria-hidden />{reminder.treeCode}</Link> : null}
                    <span>{reminder.scheduled ? `Due ${formatDateTime(reminder.dueAt)}` : "No scheduled date"}</span>
                  </p>
                </div>
                {canManage ? (
                  <div className="flex shrink-0 gap-2">
                    <Button size="sm" variant="secondary" onClick={() => open(reminder, "reschedule")}>Reschedule</Button>
                    <Button size="sm" variant="ghost" onClick={() => open(reminder, "cancel")}>Dismiss</Button>
                  </div>
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </Card>

      <ConfirmActionDialog
        open={Boolean(action && target)}
        onCancel={() => { if (!cancelMutation.isPending && !rescheduleMutation.isPending) { setAction(null); setTarget(null); setError(""); } }}
        onConfirm={() => { if (!target) return; if (action === "cancel") cancelMutation.mutate(target); else rescheduleMutation.mutate(target); }}
        busy={cancelMutation.isPending || rescheduleMutation.isPending}
        error={error}
        confirmDisabled={action === "reschedule" && !dueDate}
        warningTone={action === "cancel"}
        warning={action === "cancel" ? "The reminder disappears from the list and from phones after their next sync. The tree record is not changed." : undefined}
        title={action === "cancel" ? "Dismiss Reminder" : "Confirm Schedule Change"}
        confirmLabel={action === "cancel" ? "Dismiss Reminder" : "Change Schedule"}
        summary={target ? [
          { label: "Tree", value: target.treeCode ?? target.treeId },
          { label: "Activity", value: target.title },
          { label: "Category", value: target.categoryLabel },
          { label: "Current date", value: target.dueAt ? formatDateTime(target.dueAt) : "Not scheduled" },
        ] : []}
      >
        {action === "reschedule" ? (
          <Field label="New date" required hint="A scheduled maintenance item follows this date on the checklist.">
            {(props) => <Input {...props} type="date" value={dueDate} onChange={(e) => setDueDate(e.target.value)} />}
          </Field>
        ) : (
          <p>No record is deleted and no checklist item is changed.</p>
        )}
      </ConfirmActionDialog>
    </div>
  );
}
