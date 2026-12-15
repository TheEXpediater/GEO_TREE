import { CheckSquare, ClipboardList, ListChecks, NotebookPen, Plus, Trash2 } from "lucide-react";
import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { Badge, Card, CardHeader, DataItem, EmptyState, ErrorState, Skeleton, StatusBadge, errorMessage } from "@/components/ui/Display";
import { Button } from "@/components/ui/Button";
import { Field, Input, Textarea } from "@/components/ui/Form";
import { ConfirmActionDialog, Dialog } from "@/components/ui/Overlay";
import { useToast } from "@/components/ui/Toast";
import { formatDate, formatDateTime } from "@/lib/format";

import {
  addItem, addNote, createPlan, deleteNote, deletePlan, getTreeMaintenance, removeItem, updateItem, updateNote,
  STATUS_LABELS, type FieldNote, type MaintenanceItem, type MaintenancePlan, type TaskStatus,
} from "./api";

type Entry =
  | { kind: "note"; at: string; note: FieldNote }
  | { kind: "item"; at: string; plan: MaintenancePlan; item: MaintenanceItem };

const SUGGESTED = [
  { title: "Watering", description: "Check the soil moisture and water if the soil is dry." },
  { title: "Pruning", description: "Remove dead, damaged or overcrowded branches." },
  { title: "Cleaning", description: "Clear fallen leaves and debris around the trunk." },
  { title: "Fertilization", description: "Apply the recommended fertilizer for this tree." },
  { title: "Follow-up inspection", description: "Inspect the leaves again to see whether the condition changed." },
  { title: "Leaf reassessment", description: "Take a new leaf photo with the field app." },
];

function entryTitle(entry: Entry) {
  return entry.kind === "note" ? entry.note.content : entry.item.title;
}

function entryStatus(entry: Entry) {
  return entry.kind === "note" ? null : entry.item.status;
}

/**
 * Field notes and maintenance checklists for one tree (Module 3.4.16). It lives inside the tree
 * detail page, not in its own sidebar entry.
 */
export function FieldNotesPanel({ treeId, canManage }: { treeId: string; canManage: boolean }) {
  const toast = useToast();
  const queryClient = useQueryClient();
  const query = useQuery({ queryKey: ["maintenance", treeId], queryFn: () => getTreeMaintenance(treeId) });
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["maintenance", treeId] });

  const [noteOpen, setNoteOpen] = useState(false);
  const [planOpen, setPlanOpen] = useState(false);
  const [detail, setDetail] = useState<Entry | null>(null);

  const entries = useMemo<Entry[]>(() => {
    if (!query.data) return [];
    const notes: Entry[] = query.data.notes.map((note) => ({ kind: "note", at: note.createdAt ?? "", note }));
    const items: Entry[] = query.data.plans.flatMap((plan) =>
      plan.items.map((item) => ({ kind: "item" as const, at: item.completedAt ?? item.createdAt ?? "", plan, item })));
    return [...notes, ...items].sort((a, b) => b.at.localeCompare(a.at));
  }, [query.data]);

  const counts = query.data?.counts ?? { pending: 0, in_progress: 0, completed: 0, skipped: 0, total: 0, outstanding: 0 };
  const groups = useMemo(() => {
    const map = new Map<string, Entry[]>();
    for (const entry of entries) {
      const day = entry.at ? formatDate(entry.at) : "Undated";
      map.set(day, [...(map.get(day) ?? []), entry]);
    }
    return [...map.entries()];
  }, [entries]);

  return (
    <Card data-tour="field-notes">
      <CardHeader
        icon={ClipboardList}
        title="Field notes & maintenance"
        description="Observations, suggested actions and their schedules for this tree."
        action={
          canManage ? (
            <div className="flex flex-wrap gap-2">
              <Button size="sm" icon={NotebookPen} onClick={() => setNoteOpen(true)}>Add Field Note</Button>
              <Button size="sm" variant="secondary" icon={ListChecks} onClick={() => setPlanOpen(true)}>Add Checklist</Button>
            </div>
          ) : null
        }
      />
      <div className="flex flex-wrap gap-2 border-b border-line px-5 py-3 text-[13px]">
        <Badge tone="amber">Pending {counts.pending ?? 0}</Badge>
        <Badge tone="sky">In progress {counts.in_progress ?? 0}</Badge>
        <Badge tone="green">Completed {counts.completed ?? 0}</Badge>
        <Badge tone="neutral">Skipped {counts.skipped ?? 0}</Badge>
        <span className="text-ink-muted">{counts.outstanding ?? 0} still open · {counts.total ?? 0} item(s) in total</span>
      </div>

      {query.isLoading ? (
        <div className="space-y-2 p-5">{Array.from({ length: 3 }, (_, i) => <Skeleton key={i} className="h-12" />)}</div>
      ) : query.error ? (
        <ErrorState className="m-5" error={query.error} onRetry={() => query.refetch()} />
      ) : entries.length === 0 ? (
        <EmptyState className="m-5" icon={ClipboardList} title="No field notes yet"
          description="Add an observation, or open a checklist for work that must be done on this tree." />
      ) : (
        <div className="divide-y divide-line">
          {groups.map(([day, dayEntries]) => (
            <section key={day}>
              <h3 className="bg-cream px-5 py-2 text-2xs font-semibold uppercase tracking-wider text-ink-faint">{day}</h3>
              <table className="w-full text-left text-[13px]">
                <thead>
                  <tr className="border-b border-line text-2xs uppercase tracking-wider text-ink-faint">
                    <th className="px-5 py-2 font-semibold">Date</th>
                    <th className="px-2 py-2 font-semibold">Activity / Note</th>
                    <th className="px-2 py-2 font-semibold">Status</th>
                    <th className="px-2 py-2 font-semibold">Scheduled</th>
                    <th className="px-5 py-2 font-semibold">Updated by</th>
                  </tr>
                </thead>
                <tbody>
                  {dayEntries.map((entry) => (
                    <tr key={entry.kind === "note" ? entry.note.id : entry.item.taskId} className="border-b border-line/60 last:border-0 hover:bg-cream">
                      <td colSpan={5} className="p-0">
                        <button type="button" onClick={() => setDetail(entry)}
                          className="grid w-full grid-cols-[7rem_minmax(0,1fr)_8rem_9rem_9rem] items-center gap-2 px-5 py-2.5 text-left focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-moss">
                          <span className="text-ink-muted">{entry.at ? formatDate(entry.at) : "Undated"}</span>
                          <span className="min-w-0">
                            <span className="flex items-center gap-1.5">
                              {entry.kind === "note" ? <NotebookPen className="h-3.5 w-3.5 shrink-0 text-moss" aria-hidden /> : <CheckSquare className="h-3.5 w-3.5 shrink-0 text-tamarind" aria-hidden />}
                              <span className="truncate font-medium">{entryTitle(entry)}</span>
                            </span>
                            {entry.kind === "item" ? <span className="block truncate text-xs text-ink-faint">{entry.plan.title}</span> : null}
                          </span>
                          <span>{entryStatus(entry) ? <StatusBadge status={entryStatus(entry)!} label={STATUS_LABELS[entryStatus(entry) as TaskStatus]} /> : <span className="text-ink-faint">—</span>}</span>
                          <span className="text-ink-muted">{entry.kind === "item" && entry.item.scheduledFor ? formatDate(entry.item.scheduledFor) : "—"}</span>
                          <span className="truncate text-ink-muted">
                            {entry.kind === "note" ? entry.note.authorName ?? entry.note.authorEmail : entry.item.completedByName ?? entry.item.updatedByName ?? entry.item.createdByName}
                          </span>
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          ))}
        </div>
      )}

      <AddNoteDialog open={noteOpen} onClose={() => setNoteOpen(false)} treeId={treeId} onSaved={() => { setNoteOpen(false); void refresh(); toast.success("Field note saved"); }} />
      <AddChecklistDialog open={planOpen} onClose={() => setPlanOpen(false)} treeId={treeId} onSaved={() => { setPlanOpen(false); void refresh(); toast.success("Maintenance checklist created"); }} />
      {detail ? (
        <EntryDialog
          entry={detail}
          canManage={canManage}
          onClose={() => setDetail(null)}
          onChanged={(message) => { void refresh(); if (message) toast.success(message); }}
        />
      ) : null}
    </Card>
  );
}

// Add note ----------------------------------------------------------------------------------------
function AddNoteDialog({ open, onClose, treeId, onSaved }: { open: boolean; onClose: () => void; treeId: string; onSaved: () => void }) {
  const [content, setContent] = useState("");
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [discardOpen, setDiscardOpen] = useState(false);
  const [error, setError] = useState("");
  const mutation = useMutation({ mutationFn: () => addNote(treeId, { content }) });
  function requestClose() {
    if (mutation.isPending) return;
    if (content.trim()) setDiscardOpen(true);
    else onClose();
  }
  function submit() {
    setError("");
    mutation.mutate(undefined, {
      onSuccess: () => { setContent(""); setConfirmOpen(false); onSaved(); },
      onError: (e) => setError(errorMessage(e)),
    });
  }
  return (
    <>
      <Dialog open={open} onClose={requestClose} title="Add field note" description="A free-text observation about this tree."
        footer={<><Button variant="secondary" onClick={requestClose}>Cancel</Button><Button variant="primary" disabled={!content.trim()} onClick={() => setConfirmOpen(true)}>Save note</Button></>}>
        <Field label="Note" required hint="Condition noted, work done, or a follow-up comment.">
          {(props) => <Textarea {...props} value={content} maxLength={4000} rows={5} onChange={(e) => setContent(e.target.value)} />}
        </Field>
      </Dialog>
      <ConfirmActionDialog open={confirmOpen} onCancel={() => setConfirmOpen(false)} onConfirm={submit} busy={mutation.isPending} error={error}
        title="Save Note" confirmLabel="Save Note" description="The note is added to this tree's maintenance record."
        summary={[{ label: "Note length", value: `${content.trim().length} characters` }, { label: "Visible to", value: "Administrators and field users on this tree" }]}>
        <p className="whitespace-pre-wrap rounded-lg bg-cream px-3 py-2 text-ink">{content.trim()}</p>
      </ConfirmActionDialog>
      <ConfirmActionDialog open={discardOpen} onCancel={() => setDiscardOpen(false)} onConfirm={() => { setDiscardOpen(false); setContent(""); onClose(); }}
        title="Discard Field Note?" confirmLabel="Discard Note" warningTone warning="The unsaved note will be lost."
        description="Close this form without saving the field note?"
        summary={[{ label: "Note length", value: `${content.trim().length} characters` }]} />
    </>
  );
}

// Add checklist -----------------------------------------------------------------------------------
function AddChecklistDialog({ open, onClose, treeId, onSaved }: { open: boolean; onClose: () => void; treeId: string; onSaved: () => void }) {
  const [title, setTitle] = useState("Maintenance checklist");
  const [picked, setPicked] = useState<string[]>(SUGGESTED.map((item) => item.title));
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [error, setError] = useState("");
  const mutation = useMutation({
    mutationFn: () => createPlan(treeId, {
      title,
      items: SUGGESTED.filter((item) => picked.includes(item.title)).map((item) => ({ title: item.title, description: item.description })),
    }),
  });
  function submit() {
    setError("");
    mutation.mutate(undefined, {
      onSuccess: () => { setConfirmOpen(false); onSaved(); },
      onError: (e) => setError(errorMessage(e)),
    });
  }
  return (
    <>
      <Dialog open={open} onClose={onClose} title="Add maintenance checklist" description="Suggested actions for this tree. You can edit them at any time."
        footer={<><Button variant="secondary" onClick={onClose}>Cancel</Button><Button variant="primary" disabled={!title.trim() || !picked.length} onClick={() => setConfirmOpen(true)}>Create checklist</Button></>}>
        <div className="space-y-3">
          <Field label="Checklist title" required>{(props) => <Input {...props} value={title} maxLength={120} onChange={(e) => setTitle(e.target.value)} />}</Field>
          <fieldset className="space-y-2">
            <legend className="text-sm font-medium">Suggested maintenance actions</legend>
            {SUGGESTED.map((item) => (
              <label key={item.title} className="flex items-start gap-2 text-[13px]">
                <input type="checkbox" className="mt-0.5 h-4 w-4 accent-forest" checked={picked.includes(item.title)}
                  onChange={(e) => setPicked((current) => e.target.checked ? [...current, item.title] : current.filter((x) => x !== item.title))} />
                <span><span className="font-medium">{item.title}</span><span className="block text-ink-muted">{item.description}</span></span>
              </label>
            ))}
          </fieldset>
        </div>
      </Dialog>
      <ConfirmActionDialog open={confirmOpen} onCancel={() => setConfirmOpen(false)} onConfirm={submit} busy={mutation.isPending} error={error}
        title="Create Checklist" confirmLabel="Create Checklist" description="Creates an editable checklist for this tree."
        summary={[{ label: "Title", value: title }, { label: "Items", value: `${picked.length}: ${picked.join(", ")}` }, { label: "Scheduled dates", value: "None yet — set a date per item" }]}>
        <p>These are suggested actions, not mandatory instructions.</p>
      </ConfirmActionDialog>
    </>
  );
}

// Entry details -----------------------------------------------------------------------------------
function EntryDialog({ entry, canManage, onClose, onChanged }: { entry: Entry; canManage: boolean; onClose: () => void; onChanged: (message?: string) => void }) {
  if (entry.kind === "note") return <NoteDetail note={entry.note} canManage={canManage} onClose={onClose} onChanged={onChanged} />;
  return <ItemDetail entry={entry} canManage={canManage} onClose={onClose} onChanged={onChanged} />;
}

function ItemDetail({ entry, canManage, onClose, onChanged }: { entry: Extract<Entry, { kind: "item" }>; canManage: boolean; onClose: () => void; onChanged: (message?: string) => void }) {
  const [pending, setPending] = useState<null | { title: string; confirmLabel: string; summary: Array<{ label: string; value: string }>; run: () => void; warning?: string; warningTone?: boolean }>(null);
  const [error, setError] = useState("");
  const { item, plan } = entry;
  const [status, setStatus] = useState<TaskStatus>(item.status);
  const [schedule, setSchedule] = useState(item.scheduledFor ? item.scheduledFor.slice(0, 10) : "");
  const [noteText, setNoteText] = useState(item.completionNote ?? "");
  const [title, setTitle] = useState(item.title);
  const [description, setDescription] = useState(item.description ?? "");
  const [extraTitle, setExtraTitle] = useState("");

  function runUpdate(body: Record<string, unknown>, message: string) {
    return () => updateItem(plan.id, item.taskId, body).then(() => { setPending(null); onChanged(message); onClose(); }, (e) => setError(errorMessage(e)));
  }

  return (
    <>
      <Dialog open onClose={onClose} title={item.title} description={`${plan.title}${plan.assessmentId ? ` · assessment ${plan.assessmentId}` : ""}`} size="md"
        footer={<><Button variant="secondary" onClick={onClose}>Close</Button></>}>
        <div className="space-y-4">
          <dl className="grid grid-cols-2 gap-4">
            <DataItem label="Status"><StatusBadge status={item.status} label={STATUS_LABELS[item.status]} /></DataItem>
            <DataItem label="Scheduled">{item.scheduledFor ? formatDateTime(item.scheduledFor) : "Not scheduled"}</DataItem>
            <DataItem label="Created by">{item.createdByName ?? "—"}<span className="block text-xs text-ink-faint">{formatDateTime(item.createdAt)}</span></DataItem>
            <DataItem label="Completed by">{item.completedByName ?? "Not completed"}<span className="block text-xs text-ink-faint">{item.completedAt ? formatDateTime(item.completedAt) : ""}</span></DataItem>
            <DataItem label="Assessment">{plan.assessmentId ? `${plan.assessmentClass ?? "Result recorded"} · ${plan.assessmentId.slice(0, 8)}…` : "Manual checklist"}</DataItem>
            <DataItem label="Last updated">{item.updatedByName ?? "—"}<span className="block text-xs text-ink-faint">{formatDateTime(item.updatedAt)}</span></DataItem>
          </dl>
          <p className="rounded-lg bg-cream px-3 py-2 text-[13px]">{item.description || "No description."}</p>
          {item.completionNote ? <p className="text-[13px]"><span className="font-medium">Completion note:</span> {item.completionNote}</p> : null}
          {item.history.length ? (
            <details className="text-[13px]">
              <summary className="cursor-pointer font-medium">Completion history ({item.history.length})</summary>
              <ul className="mt-2 space-y-1 text-ink-muted">
                {item.history.map((h) => <li key={`${h.at}-${h.action}`}>{formatDateTime(h.at)} · {h.action} · {h.byName ?? h.by}</li>)}
              </ul>
            </details>
          ) : null}

          {canManage ? (
            <div className="space-y-3 border-t border-line pt-3">
              <Field label="Task status">{(props) => (
                <select {...props} value={status} onChange={(e) => setStatus(e.target.value as TaskStatus)} className="h-9 rounded-md border border-line-strong bg-surface px-2 text-sm">
                  {(Object.keys(STATUS_LABELS) as TaskStatus[]).map((key) => <option key={key} value={key}>{STATUS_LABELS[key]}</option>)}
                </select>
              )}</Field>
              <div className="flex flex-wrap gap-2">
                <Button size="sm" disabled={status === item.status} onClick={() => setPending({
                  title: "Update Task Status", confirmLabel: "Change Status",
                  summary: [{ label: "Tree", value: plan.treeId }, { label: "Task", value: item.title }, { label: "New status", value: STATUS_LABELS[status] }],
                  run: runUpdate({ status }, "Task status updated"),
                })}>Save status</Button>
              </div>
              <Field label="Scheduled date" hint="Leave empty and use Clear to remove the schedule.">{(props) => (
                <Input {...props} type="date" value={schedule} onChange={(e) => setSchedule(e.target.value)} />
              )}</Field>
              <div className="flex flex-wrap gap-2">
                <Button size="sm" disabled={!schedule} onClick={() => setPending({
                  title: "Confirm Schedule Change", confirmLabel: "Change Schedule",
                  summary: [{ label: "Tree", value: plan.treeId }, { label: "Task", value: item.title }, { label: "New date", value: schedule }],
                  run: runUpdate({ scheduledFor: new Date(`${schedule}T09:00:00`).toISOString() }, "Schedule updated"),
                })}>Save schedule</Button>
                <Button size="sm" variant="ghost" disabled={!item.scheduledFor} onClick={() => setPending({
                  title: "Clear Schedule", confirmLabel: "Clear Schedule",
                  summary: [{ label: "Tree", value: plan.treeId }, { label: "Task", value: item.title }, { label: "Current date", value: item.scheduledFor ? formatDateTime(item.scheduledFor) : "—" }],
                  run: runUpdate({ clearSchedule: true }, "Schedule cleared"),
                })}>Clear schedule</Button>
              </div>
              <Field label="Completion / task note">{(props) => <Textarea {...props} value={noteText} rows={2} maxLength={1000} onChange={(e) => setNoteText(e.target.value)} />}</Field>
              <Button size="sm" variant="secondary" disabled={noteText === (item.completionNote ?? "")} onClick={() => setPending({
                title: "Save Task Note", confirmLabel: "Save Note",
                summary: [{ label: "Tree", value: plan.treeId }, { label: "Task", value: item.title }],
                run: runUpdate({ completionNote: noteText }, "Task note saved"),
              })}>Save task note</Button>
              <details className="text-[13px]">
                <summary className="cursor-pointer font-medium">Edit wording</summary>
                <div className="mt-2 space-y-2">
                  <Input aria-label="Task title" value={title} maxLength={120} onChange={(e) => setTitle(e.target.value)} />
                  <Textarea aria-label="Task description" value={description} rows={2} maxLength={1000} onChange={(e) => setDescription(e.target.value)} />
                  <Button size="sm" variant="secondary" disabled={!title.trim()} onClick={() => setPending({
                    title: "Save Checklist Item", confirmLabel: "Save Item",
                    summary: [{ label: "Tree", value: plan.treeId }, { label: "New title", value: title }],
                    run: runUpdate({ title, description }, "Checklist item updated"),
                  })}>Save item</Button>
                </div>
              </details>
              <Field label="Add another item to this checklist">{(props) => <Input {...props} value={extraTitle} maxLength={120} onChange={(e) => setExtraTitle(e.target.value)} />}</Field>
              <div className="flex flex-wrap gap-2">
                <Button size="sm" icon={Plus} disabled={!extraTitle.trim()} onClick={() => setPending({
                  title: "Add Checklist Item", confirmLabel: "Add Item",
                  summary: [{ label: "Tree", value: plan.treeId }, { label: "New item", value: extraTitle }],
                  run: () => addItem(plan.id, { title: extraTitle }).then(() => { setExtraTitle(""); setPending(null); onChanged("Checklist item added"); }, (e) => setError(errorMessage(e))),
                })}>Add item</Button>
                <Button size="sm" variant="ghost" icon={Trash2} className="text-danger hover:bg-danger-soft" onClick={() => setPending({
                  title: "Remove Checklist Item", confirmLabel: "Remove Item", warningTone: true,
                  warning: "This removes the item, including its completion record, from the checklist.",
                  summary: [{ label: "Tree", value: plan.treeId }, { label: "Item", value: item.title }, { label: "Status", value: STATUS_LABELS[item.status] }],
                  run: () => removeItem(plan.id, item.taskId).then(() => { setPending(null); onChanged("Checklist item removed"); onClose(); }, (e) => setError(errorMessage(e))),
                })}>Remove item</Button>
                <Button size="sm" variant="ghost" icon={Trash2} className="text-danger hover:bg-danger-soft" onClick={() => setPending({
                  title: "Delete Maintenance Checklist", confirmLabel: "Delete Checklist", warningTone: true,
                  warning: "This removes the checklist and all of its tasks and completion records for this tree.",
                  summary: [{ label: "Tree", value: plan.treeId }, { label: "Checklist", value: plan.title }, { label: "Items", value: `${plan.items.length}` }],
                  run: () => deletePlan(plan.id).then(() => { setPending(null); onChanged("Maintenance checklist deleted"); onClose(); }, (e) => setError(errorMessage(e))),
                })}>Delete checklist</Button>
              </div>
            </div>
          ) : null}
        </div>
      </Dialog>
      <ConfirmActionDialog open={Boolean(pending)} onCancel={() => { setPending(null); setError(""); }} onConfirm={() => pending?.run()} error={error}
        title={pending?.title ?? ""} confirmLabel={pending?.confirmLabel ?? "Confirm"} summary={pending?.summary ?? []}
        warning={pending?.warning} warningTone={pending?.warningTone}
        description="Confirm the change to this checklist item." />
    </>
  );
}

function NoteDetail({ note, canManage, onClose, onChanged }: { note: FieldNote; canManage: boolean; onClose: () => void; onChanged: (message?: string) => void }) {
  const [content, setContent] = useState(note.content);
  const [pending, setPending] = useState<null | "save" | "delete">(null);
  const [error, setError] = useState("");
  return (
    <>
      <Dialog open onClose={onClose} title="Field note" description={`${note.authorName ?? note.authorEmail ?? "Unknown author"} · ${formatDateTime(note.createdAt)}`}
        footer={<><Button variant="secondary" onClick={onClose}>Close</Button></>}>
        <div className="space-y-3">
          <p className="whitespace-pre-wrap rounded-lg bg-cream px-3 py-2 text-sm">{note.content}</p>
          <DataItem label="Last updated">{note.updatedByName ?? "Not edited"}<span className="block text-xs text-ink-faint">{note.updatedAt ? formatDateTime(note.updatedAt) : ""}</span></DataItem>
          {canManage ? (
            <>
              <Field label="Edit note">{(props) => <Textarea {...props} value={content} rows={4} maxLength={4000} onChange={(e) => setContent(e.target.value)} />}</Field>
              <div className="flex flex-wrap gap-2">
                <Button size="sm" disabled={!content.trim() || content === note.content} onClick={() => { setError(""); setPending("save"); }}>Save changes</Button>
                <Button size="sm" variant="ghost" icon={Trash2} className="text-danger hover:bg-danger-soft" onClick={() => { setError(""); setPending("delete"); }}>Delete note</Button>
              </div>
            </>
          ) : null}
        </div>
      </Dialog>
      <ConfirmActionDialog open={Boolean(pending)} onCancel={() => { setPending(null); setError(""); }} error={error}
        title={pending === "delete" ? "Delete Field Note" : "Save Note"} confirmLabel={pending === "delete" ? "Delete Note" : "Save Note"}
        warningTone={pending === "delete"} warning={pending === "delete" ? "The note is removed for everyone. This cannot be undone." : undefined}
        summary={[{ label: "Tree", value: note.treeId }, { label: "Author", value: note.authorName ?? note.authorEmail ?? "Unknown" }]}
        onConfirm={() => {
          if (pending === "save") void updateNote(note.id, content).then(() => { setPending(null); onChanged("Field note updated"); }, (e) => setError(errorMessage(e)));
          else void deleteNote(note.id).then(() => { setPending(null); onChanged("Field note deleted"); onClose(); }, (e) => setError(errorMessage(e)));
        }} />
    </>
  );
}
