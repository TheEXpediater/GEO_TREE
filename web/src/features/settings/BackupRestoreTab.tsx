import {
  AlertTriangle,
  CheckCircle2,
  DatabaseBackup,
  Download,
  Eye,
  HardDrive,
  Info,
  RotateCcw,
  ShieldCheck,
  Trash2,
  Upload,
  XCircle,
} from "lucide-react";
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";

import { ApiError, downloadProtectedFile } from "@/api/client";
import {
  useBackupOverview,
  useBackups,
  useCreateBackup,
  useDeleteBackup,
  useRestoreBackup,
  useRestoreBackupUpload,
  useValidateBackup,
  useValidateBackupUpload,
} from "@/api/hooks";
import type { BackupRecord, BackupValidation, RestoreResult } from "@/api/hooks";
import { Button } from "@/components/ui/Button";
import {
  Badge,
  Card,
  CardHeader,
  DataItem,
  EmptyState,
  ErrorState,
  Notice,
  ProgressBar,
  Spinner,
  StatusBadge,
  errorMessage,
} from "@/components/ui/Display";
import { Field, Input, Select } from "@/components/ui/Form";
import { OverflowMenu, Pagination, Table, Td, Th } from "@/components/ui/Navigation";
import { Dialog } from "@/components/ui/Overlay";
import { useToast } from "@/components/ui/Toast";
import { cn } from "@/lib/cn";
import { formatBytes, formatCount, formatDateTime } from "@/lib/format";

const BASE = "/api/v1/admin/backups";

const COMPONENT_LABELS: Record<string, string> = {
  database: "Database",
  tree_images: "Tree photos",
  leaf_assessments: "Leaf assessment photos",
  ai_runtime: "AI model assets",
};

/** Mirrors the four components the backend always writes into a complete VANE archive. */
const BACKUP_COMPONENTS = [
  { id: "database", label: "Database", help: "Accounts, trees, assessments, tags, and activity records." },
  { id: "tree_images", label: "Tree photos", help: "Central tree photographs stored on the VANE server." },
  { id: "leaf_assessments", label: "Leaf assessment photos", help: "Assessment photos attached to leaf records." },
  { id: "ai_runtime", label: "AI model assets", help: "The active classifier artifact and the cached runtime weights." },
];

const COMPONENT_IDS = BACKUP_COMPONENTS.map((component) => component.id);

/** A download asked for from the success notification after the tab was left. */
let pendingDownloadRecord: BackupRecord | null = null;

function componentText(components: string[]): string {
  const labels = components.map((component) => COMPONENT_LABELS[component] ?? component);
  return labels.length ? labels.join(" · ") : "—";
}

function countText(value: number | undefined): string {
  return value === undefined ? "—" : formatCount(value);
}

function isPasswordError(error: unknown): boolean {
  return error instanceof ApiError && error.code === "INCORRECT_PASSWORD";
}

function CurrentPasswordField({ value, onChange, error }: { value: string; onChange: (value: string) => void; error: string | null }) {
  return (
    <Field label="Current password" required error={error} hint="Verified by the server against your Super Admin account. It is not stored or logged.">
      {(props) => (
        <Input
          {...props}
          type="password"
          autoComplete="current-password"
          value={value}
          onChange={(event) => onChange(event.target.value)}
          data-autofocus
        />
      )}
    </Field>
  );
}

function DetailsRow({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-0.5 border-b border-line py-2 last:border-b-0 sm:flex-row sm:items-baseline sm:justify-between sm:gap-6">
      <dt className="text-[13px] text-ink-muted">{label}</dt>
      <dd className="min-w-0 break-words text-sm text-ink sm:text-right">{children}</dd>
    </div>
  );
}

function IssueText({ children }: { children: ReactNode }) {
  return (
    <Notice tone="red" icon={AlertTriangle} title="The archive was rejected">
      <span className="break-words">{children}</span>
    </Notice>
  );
}

function ValidationResultDialog({
  open,
  onClose,
  report,
  error,
}: {
  open: boolean;
  onClose: () => void;
  report: BackupValidation | null;
  error: string | null;
}) {
  const passed = Boolean(report) && !error;
  return (
    <Dialog
      open={open}
      onClose={onClose}
      size="lg"
      title={passed ? "Archive validation passed" : "Archive validation failed"}
      description="Validation inspects the archive only. No database, photo, or model data was changed."
      footer={<Button onClick={onClose}>Close</Button>}
    >
      <div className="space-y-4">
        {error ? <IssueText>{error}</IssueText> : null}
        {passed && report ? (
          <>
            <Notice tone="green" icon={CheckCircle2} title="Archive is restorable">
              The structure, manifest, checksums, and required components were verified.
            </Notice>
            <dl>
              <DetailsRow label="Archive name">
                <span className="break-all font-mono text-[13px]">{report.name}</span>
              </DetailsRow>
              <DetailsRow label="Created">{formatDateTime(report.createdAt)}</DetailsRow>
              <DetailsRow label="Database">{report.database ?? "—"}</DetailsRow>
              <DetailsRow label="File size">{formatBytes(report.bytes)}</DetailsRow>
              <DetailsRow label="Components">{componentText(report.components)}</DetailsRow>
              <DetailsRow label="Checksum">
                <span className="break-all font-mono text-[12px]">{report.sha256}</span>
              </DetailsRow>
            </dl>
          </>
        ) : null}
      </div>
    </Dialog>
  );
}

export function BackupRestoreTab() {
  const toast = useToast();
  const navigate = useNavigate();
  const alive = useRef(true);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const overview = useBackupOverview();
  const history = useBackups({ page, pageSize });
  // The restore selector must offer every restorable archive, not only the visible history page.
  const options = useBackups({ page: 1, pageSize: 100 });
  const create = useCreateBackup();
  const remove = useDeleteBackup();
  const validateStored = useValidateBackup();
  const validateUpload = useValidateBackupUpload();
  const restoreStored = useRestoreBackup();
  const restoreUpload = useRestoreBackupUpload();

  const [createStep, setCreateStep] = useState<"closed" | "intro" | "contents" | "confirm">("closed");
  const [createPassword, setCreatePassword] = useState("");
  const [createError, setCreateError] = useState<string | null>(null);
  const [selectedComponents, setSelectedComponents] = useState<string[]>(COMPONENT_IDS);

  const [detailsTarget, setDetailsTarget] = useState<BackupRecord | null>(null);

  const [downloadTarget, setDownloadTarget] = useState<BackupRecord | null>(null);
  const [downloadPassword, setDownloadPassword] = useState("");
  const [downloadError, setDownloadError] = useState<string | null>(null);
  const [downloading, setDownloading] = useState(false);

  const [deleteTarget, setDeleteTarget] = useState<BackupRecord | null>(null);
  const [deletePassword, setDeletePassword] = useState("");
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const [validateTarget, setValidateTarget] = useState<BackupRecord | null>(null);
  const [historyValidation, setHistoryValidation] = useState<BackupValidation | null>(null);
  const [historyValidationError, setHistoryValidationError] = useState<string | null>(null);
  const [historyValidationOpen, setHistoryValidationOpen] = useState(false);

  const [mode, setMode] = useState<"stored" | "upload">("stored");
  const [selectedId, setSelectedId] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [fileKey, setFileKey] = useState(0);
  const [panelValidation, setPanelValidation] = useState<{ kind: "stored" | "upload"; id?: string; key?: number; report: BackupValidation } | null>(null);
  const [panelValidationError, setPanelValidationError] = useState<string | null>(null);
  const [panelResultOpen, setPanelResultOpen] = useState(false);
  const [validatePromptOpen, setValidatePromptOpen] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);

  const [restorePromptOpen, setRestorePromptOpen] = useState(false);
  const [restorePassword, setRestorePassword] = useState("");
  const [restoreError, setRestoreError] = useState<string | null>(null);
  const [restoreOutcome, setRestoreOutcome] = useState<
    { ok: true; result: RestoreResult } | { ok: false; message: string; recovered: boolean | null } | null
  >(null);

  const fileInput = useRef<HTMLInputElement>(null);
  const restoreCard = useRef<HTMLDivElement>(null);

  useEffect(() => () => { alive.current = false; }, []);
  useEffect(() => {
    if (pendingDownloadRecord) {
      setDownloadTarget(pendingDownloadRecord);
      pendingDownloadRecord = null;
    }
  }, []);

  const items = history.data?.items ?? [];
  // Only archives that are present and checksum-clean can be restored; failed or unavailable
  // archives stay visible in history but are never offered for restore.
  const restorable = (options.data?.items ?? []).filter((item) => item.status === "SUCCESS");
  // An explicitly chosen archive is never silently swapped for a different one.
  const selected = selectedId ? restorable.find((item) => item.id === selectedId) ?? null : restorable[0] ?? null;
  const restoreBusy = restoreStored.isPending || restoreUpload.isPending;
  const busy = create.isPending || restoreBusy;
  const panelValidated = Boolean(
    panelValidation
      && (panelValidation.kind === "upload"
        ? mode === "upload" && file !== null && panelValidation.key === fileKey
        : mode === "stored" && selected !== null && panelValidation.id === selected.id),
  );
  const restoreArchiveName = mode === "upload" ? file?.name ?? "—" : panelValidation?.report.name ?? selected?.name ?? "—";
  const restoreComponents = panelValidation?.report.components ?? [];
  const restoreExcluded = COMPONENT_IDS.filter((id) => !restoreComponents.includes(id));
  const restoreDatabaseWithoutPhotos = restoreComponents.includes("database")
    && (!restoreComponents.includes("tree_images") || !restoreComponents.includes("leaf_assessments"));
  const allComponentsSelected = selectedComponents.length === COMPONENT_IDS.length;
  const excludedComponents = COMPONENT_IDS.filter((id) => !selectedComponents.includes(id));
  const databaseWithoutPhotos = selectedComponents.includes("database")
    && (!selectedComponents.includes("tree_images") || !selectedComponents.includes("leaf_assessments"));

  function resetCreate() {
    setCreatePassword("");
    setCreateError(null);
  }

  function closeCreate() {
    setCreateStep("closed");
    resetCreate();
  }

  function startCreate() {
    resetCreate();
    setSelectedComponents(COMPONENT_IDS);
    setCreateStep("intro");
  }

  function toggleComponent(id: string) {
    setSelectedComponents((current) =>
      COMPONENT_IDS.filter((component) => (component === id ? !current.includes(component) : current.includes(component))),
    );
  }

  async function submitCreate(event: FormEvent) {
    event.preventDefault();
    if (!createPassword) {
      setCreateError("Enter your current password.");
      return;
    }
    const password = createPassword;
    closeCreate();
    const toastId = toast.pending("Creating VANE backup...", "The archive is assembled and verified on the server. Large backups can take a minute.");
    try {
      const record = await create.mutateAsync({ password, components: selectedComponents });
      setPage(1);
      toast.update(toastId, {
        tone: "success",
        title: "Backup created",
        description: `${record.name} · ${formatBytes(record.size)}`,
        action: {
          label: "Download backup",
          onClick: () => {
            if (alive.current) {
              setDownloadTarget(record);
              return;
            }
            // The notification is global: return to Backup & Restore and reopen the download modal there.
            pendingDownloadRecord = record;
            navigate("/settings?tab=backup");
          },
        },
      });
    } catch (error) {
      if (isPasswordError(error)) {
        setCreatePassword("");
        setCreateError("Incorrect password. Backup creation was cancelled.");
        setCreateStep("confirm");
        toast.update(toastId, { tone: "error", title: "Backup not created", description: "Incorrect password. Backup creation was cancelled." });
        return;
      }
      toast.update(toastId, { tone: "error", title: "Backup creation failed", description: errorMessage(error) });
    }
  }

  function closeDownload() {
    setDownloadTarget(null);
    setDownloadPassword("");
    setDownloadError(null);
  }

  async function submitDownload(event: FormEvent) {
    event.preventDefault();
    if (!downloadTarget) return;
    if (!downloadPassword) {
      setDownloadError("Enter your current password.");
      return;
    }
    setDownloading(true);
    setDownloadError(null);
    try {
      await downloadProtectedFile(`${BASE}/${downloadTarget.id}/download`, downloadTarget.name, {
        method: "POST",
        json: { password: downloadPassword },
      });
      toast.success("Download started", downloadTarget.name);
      closeDownload();
    } catch (error) {
      setDownloadPassword("");
      if (isPasswordError(error)) {
        setDownloadError("Incorrect password. The download was cancelled.");
      } else {
        setDownloadError(errorMessage(error));
        toast.error("Couldn't download the backup", errorMessage(error));
      }
    } finally {
      setDownloading(false);
    }
  }

  function closeDelete() {
    setDeleteTarget(null);
    setDeletePassword("");
    setDeleteError(null);
  }

  async function submitDelete(event: FormEvent) {
    event.preventDefault();
    if (!deleteTarget) return;
    if (!deletePassword) {
      setDeleteError("Enter your current password.");
      return;
    }
    try {
      await remove.mutateAsync({ id: deleteTarget.id, password: deletePassword });
      toast.success("Backup deleted", deleteTarget.name);
      if (selectedId === deleteTarget.id) setSelectedId("");
      closeDelete();
    } catch (error) {
      setDeletePassword("");
      if (isPasswordError(error)) {
        setDeleteError("Incorrect password. Nothing was deleted.");
        return;
      }
      setDeleteError(errorMessage(error));
      toast.error("Couldn't delete the backup", errorMessage(error));
    }
  }

  async function runHistoryValidation() {
    if (!validateTarget) return;
    const record = validateTarget;
    setValidateTarget(null);
    const toastId = toast.pending("Validating archive...", `${record.name} · structure, manifest, and checksums`);
    try {
      const report = await validateStored.mutateAsync(record.id);
      setHistoryValidation(report);
      setHistoryValidationError(null);
      toast.update(toastId, { tone: "success", title: "Archive validated", description: record.name });
    } catch (error) {
      setHistoryValidation(null);
      setHistoryValidationError(errorMessage(error));
      toast.update(toastId, { tone: "error", title: "Archive validation failed", description: errorMessage(error) });
    } finally {
      setHistoryValidationOpen(true);
    }
  }

  function clearPanelValidation() {
    setPanelValidation(null);
    setPanelValidationError(null);
    setUploadProgress(0);
  }

  function chooseExisting(id: string) {
    setMode("stored");
    setSelectedId(id);
    setFile(null);
    if (fileInput.current) fileInput.current.value = "";
    clearPanelValidation();
    setRestoreOutcome(null);
  }

  function chooseFile(next: File | null) {
    setFile(next);
    setFileKey((key) => key + 1);
    if (fileInput.current) fileInput.current.value = "";
    setMode(next ? "upload" : "stored");
    if (next) setSelectedId("");
    clearPanelValidation();
    setRestoreOutcome(null);
  }

  function openRestoreWorkspace(record: BackupRecord) {
    if (record.status !== "SUCCESS") {
      toast.error("Restore unavailable", "That archive is failed or unavailable. Validate it before attempting a restore.");
      return;
    }
    setMode("stored");
    setSelectedId(record.id);
    setFile(null);
    clearPanelValidation();
    setRestoreOutcome(null);
    restoreCard.current?.scrollIntoView?.({ behavior: "smooth", block: "start" });
  }

  async function validatePanel() {
    const usingUpload = mode === "upload" && file !== null;
    setValidatePromptOpen(false);
    if (!usingUpload && !selected) return;
    const name = usingUpload ? file!.name : selected!.name;
    const toastId = toast.pending("Validating archive...", `${name} · structure, manifest, and checksums`);
    try {
      const report = usingUpload
        ? await validateUpload.mutateAsync({ file: file!, onProgress: setUploadProgress })
        : await validateStored.mutateAsync(selected!.id);
      setPanelValidation(usingUpload ? { kind: "upload", key: fileKey, report } : { kind: "stored", id: selected!.id, report });
      setPanelValidationError(null);
      toast.update(toastId, { tone: "success", title: "Archive validated", description: report.name });
    } catch (error) {
      setPanelValidation(null);
      setPanelValidationError(errorMessage(error));
      toast.update(toastId, { tone: "error", title: "Archive validation failed", description: errorMessage(error) });
    } finally {
      setPanelResultOpen(true);
    }
  }

  async function submitRestore(event: FormEvent) {
    event.preventDefault();
    if (!panelValidation) return;
    if (!restorePassword) {
      setRestoreError("Enter your current password.");
      return;
    }
    const password = restorePassword;
    const target = panelValidation;
    const uploadedFile = file;
    setRestorePromptOpen(false);
    setRestorePassword("");
    setRestoreError(null);
    setUploadProgress(0);
    const toastId = toast.pending("Restoring VANE environment...", "A safety backup is created first, then the selected archive is applied.");
    try {
      const result = target.kind === "upload" && uploadedFile
        ? await restoreUpload.mutateAsync({ file: uploadedFile, password, onProgress: setUploadProgress })
        : await restoreStored.mutateAsync({ id: target.id ?? "", password });
      setRestoreOutcome({ ok: true, result });
      setMode("stored");
      setSelectedId("");
      setFile(null);
      if (fileInput.current) fileInput.current.value = "";
      clearPanelValidation();
      toast.update(toastId, { tone: "success", title: "Restore completed", description: `Safety backup: ${result.safetyBackup.name}` });
    } catch (error) {
      if (isPasswordError(error)) {
        setRestorePassword("");
        setRestoreError("Incorrect password. Restore was cancelled.");
        setRestorePromptOpen(true);
        toast.update(toastId, { tone: "error", title: "Restore not started", description: "Incorrect password. Restore was cancelled." });
        return;
      }
      const recovery = error instanceof ApiError ? String(error.details.recovery ?? "") : "";
      setRestoreOutcome({
        ok: false,
        message: errorMessage(error),
        recovered: recovery === "SUCCEEDED" ? true : recovery === "FAILED" ? false : null,
      });
      toast.update(toastId, { tone: "error", title: "Restore failed", description: errorMessage(error) });
    }
  }

  return (
    <div className="space-y-6">
      <Notice tone="amber" title="Android offline data">
        Ensure Android devices have synchronized pending tree records, leaf assessments, and photographs. This backup
        protects centrally stored VANE data and does not automatically include unsynchronized information remaining only
        on individual devices.
      </Notice>

      <Card>
        <CardHeader icon={ShieldCheck} title="Backup overview" description="Protection status for the central VANE environment." />
        <dl className="grid gap-5 p-5 sm:grid-cols-2 lg:grid-cols-4">
          <DataItem label="Last successful backup">
            {overview.data?.lastSuccessful ? (
              <span>{formatDateTime(overview.data.lastSuccessful.createdAt)}<span className="block truncate text-xs text-ink-muted">{overview.data.lastSuccessful.name}</span></span>
            ) : "None yet"}
          </DataItem>
          <DataItem label="Available backups">{overview.isLoading ? "…" : overview.data?.total ?? 0}</DataItem>
          <DataItem label="Storage location">{overview.data?.storageLocation ?? "Not configured"}</DataItem>
          <DataItem label="Service status">
            {overview.data?.serviceAvailable ? <Badge tone="green" dot>Available</Badge> : <Badge tone="red" dot>Unavailable</Badge>}
          </DataItem>
        </dl>
      </Card>

      <Card>
        <CardHeader
          icon={DatabaseBackup}
          title="Create backup"
          description="Choose which parts of the environment to include: the database, central photos, and model assets used for leaf inference."
          action={
            <Button
              variant="primary"
              icon={DatabaseBackup}
              loading={create.isPending}
              disabled={busy || overview.data?.serviceAvailable === false}
              onClick={startCreate}
            >
              Create Backup
            </Button>
          }
        />
        <div className="space-y-4 p-5">
          <ul className="flex flex-wrap gap-2">
            {BACKUP_COMPONENTS.map((component) => (
              <li key={component.id} className="rounded-full bg-sand px-3 py-1 text-[13px] text-ink-muted">{component.label}</li>
            ))}
          </ul>
          <p className="text-xs text-ink-muted">
            Choose the components to include, confirm the selection, and enter your current Super Admin password. You
            can keep using VANE while the archive is being produced.
          </p>
        </div>
      </Card>

      <Card>
        <CardHeader icon={HardDrive} title="Backup history" description="Archives stored in private server backup storage." />
        {history.isLoading ? (
          <div className="flex min-h-40 items-center justify-center" role="status"><Spinner label="Loading backups..." /></div>
        ) : history.error ? (
          <ErrorState error={history.error} onRetry={() => history.refetch()} className="m-5" />
        ) : items.length === 0 ? (
          <EmptyState className="m-4" title="No backups yet" description="Create the first VANE backup to protect the database, central photos, or model assets." />
        ) : (
          <>
            <Table label="Backup history">
              <thead>
                <tr>
                  <Th>Backup name</Th>
                  <Th>Date and time</Th>
                  <Th>File size</Th>
                  <Th>Components</Th>
                  <Th>Status</Th>
                  <Th align="right"><span className="sr-only">Actions</span></Th>
                </tr>
              </thead>
              <tbody>
                {items.map((record) => (
                  <tr key={record.id} className="hover:bg-cream">
                    <Td className="min-w-56">
                      <span className="block truncate font-mono text-[13px] font-medium">{record.name}</span>
                      {record.kind === "SAFETY" ? <span className="text-xs text-ink-faint">Automatic safety backup</span> : null}
                      {record.error ? <span className="block text-xs text-danger">{record.error}</span> : null}
                    </Td>
                    <Td className="whitespace-nowrap">{formatDateTime(record.createdAt)}</Td>
                    <Td className="num whitespace-nowrap">{formatBytes(record.size)}</Td>
                    <Td className="min-w-52 text-ink-muted">{componentText(record.components)}</Td>
                    <Td><StatusBadge status={record.status} /></Td>
                    <Td align="right">
                      <OverflowMenu
                        label={`Actions for ${record.name}`}
                        items={[
                          { label: "View Details", icon: Eye, onSelect: () => setDetailsTarget(record) },
                          { label: "Download Backup", icon: Download, disabled: record.status === "FAILED", onSelect: () => setDownloadTarget(record) },
                          { label: "Validate Archive", icon: ShieldCheck, disabled: record.status === "FAILED", onSelect: () => setValidateTarget(record) },
                          { label: "Restore Backup", icon: RotateCcw, disabled: record.status !== "SUCCESS", onSelect: () => openRestoreWorkspace(record) },
                          { label: "Delete Backup", icon: Trash2, danger: true, onSelect: () => setDeleteTarget(record) },
                        ]}
                      />
                    </Td>
                  </tr>
                ))}
              </tbody>
            </Table>
            <div className="border-t border-line px-4 py-3">
              <Pagination
                page={page}
                pageSize={pageSize}
                total={history.data?.total ?? 0}
                loading={history.isFetching}
                onPage={setPage}
                onPageSizeChange={(size) => { setPage(1); setPageSize(size); }}
                noun="backups"
              />
            </div>
          </>
        )}
      </Card>

      <div ref={restoreCard}>
        <Card>
          <CardHeader icon={RotateCcw} title="Restore backup" description="Validate a stored archive or an uploaded ZIP, then restore only the components it contains." />
          <div className="space-y-5 p-5">
            <div className="grid min-w-0 gap-4 lg:grid-cols-2">
              <section
                aria-labelledby="restore-existing-heading"
                className={cn("min-w-0 rounded-lg border p-4", mode === "stored" ? "border-moss/50 bg-moss-soft/20" : "border-line")}
              >
                <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                  <h3 id="restore-existing-heading" className="text-sm font-semibold">Option A — Existing backup</h3>
                  {mode === "stored" ? <Badge tone="green">Selected</Badge> : null}
                </div>
                <label htmlFor="restore-backup-select" className="block text-[13px] text-ink-muted">Choose a stored backup</label>
                <Select
                  id="restore-backup-select"
                  className="mt-1"
                  value={selected?.id ?? ""}
                  onChange={(event) => chooseExisting(event.target.value)}
                  disabled={options.isLoading}
                >
                  {restorable.length === 0 ? <option value="">{options.isLoading ? "Loading backups…" : "No restorable backups"}</option> : null}
                  {restorable.map((record) => (
                    <option key={record.id} value={record.id}>{record.name} · {formatDateTime(record.createdAt)}</option>
                  ))}
                </Select>
                <p className="mt-2 text-xs text-ink-faint">Failed or unavailable archives cannot be restored.</p>
              </section>

              <section
                aria-labelledby="restore-upload-heading"
                className={cn("min-w-0 rounded-lg border p-4", mode === "upload" ? "border-moss/50 bg-moss-soft/20" : "border-line")}
              >
                <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                  <h3 id="restore-upload-heading" className="text-sm font-semibold">Option B — Upload backup ZIP</h3>
                  {mode === "upload" ? <Badge tone="green">Selected</Badge> : null}
                </div>
                <input
                  ref={fileInput}
                  type="file"
                  accept=".zip,application/zip"
                  aria-label="Choose a VANE backup ZIP file"
                  className="sr-only"
                  onChange={(event) => chooseFile(event.target.files?.[0] ?? null)}
                />
                <div className="mt-1 flex flex-wrap items-center gap-2">
                  <Button icon={Upload} onClick={() => fileInput.current?.click()}>
                    {file ? "Replace backup file" : "Choose Backup File"}
                  </Button>
                  <span className="text-xs text-ink-faint">Accepted format: .zip</span>
                </div>
                <p className="mt-2 min-w-0 break-all text-sm text-ink">
                  {file ? `${file.name} · ${formatBytes(file.size)}` : <span className="text-ink-muted">No file selected</span>}
                </p>
                {file ? (
                  <Button size="sm" variant="ghost" className="mt-1" onClick={() => chooseFile(null)}>Remove file</Button>
                ) : null}
              </section>
            </div>

            <div className="flex flex-wrap items-center gap-2 border-t border-line pt-4">
              <Button
                icon={ShieldCheck}
                variant="secondary"
                disabled={mode === "upload" ? !file : !selected}
                onClick={() => setValidatePromptOpen(true)}
              >
                Validate archive
              </Button>
              <Button
                icon={RotateCcw}
                variant="danger"
                disabled={!panelValidated || restoreBusy}
                onClick={() => { setRestorePassword(""); setRestoreError(null); setRestorePromptOpen(true); }}
              >
                Restore backup
              </Button>
              <span className="text-xs text-ink-muted">
                {panelValidated ? "Archive validated. Restore is available." : "Validate the selected archive to enable restore."}
              </span>
            </div>

            {mode === "upload" && file && (validateUpload.isPending || restoreUpload.isPending) ? (
              <div className="space-y-1">
                <ProgressBar value={uploadProgress} label="Upload progress" />
                <p className="num text-xs text-ink-muted">{Math.round(uploadProgress * 100)}%</p>
              </div>
            ) : null}

            <p className="text-xs text-ink-muted">
              A complete safety backup of the current environment is created automatically before anything is replaced.
              If the restore fails, VANE attempts to recover from that safety backup.
            </p>
          </div>
        </Card>
      </div>

      <Dialog
        open={createStep === "intro"}
        onClose={closeCreate}
        size="sm"
        title="Create a VANE Backup"
        description="Step 1 of 3"
        footer={
          <>
            <Button onClick={closeCreate} data-autofocus>Cancel</Button>
            <Button variant="primary" onClick={() => setCreateStep("contents")}>Continue</Button>
          </>
        }
      >
        <div className="space-y-3 text-sm text-ink-muted">
          <p>
            This creates a complete backup of the centrally stored VANE data, including the database, photos, and AI
            runtime assets.
          </p>
          <p>
            This is an important administrative operation. The archive contains the central database and account
            information, and is written only to private server backup storage.
          </p>
        </div>
      </Dialog>

      <Dialog
        open={createStep === "contents"}
        onClose={closeCreate}
        size="md"
        title="Backup Contents"
        description="Step 2 of 3"
        footer={
          <>
            <Button onClick={() => setCreateStep("intro")}>Back</Button>
            <Button variant="primary" onClick={() => setCreateStep("confirm")} disabled={selectedComponents.length === 0}>Continue</Button>
          </>
        }
      >
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-[13px] text-ink-muted">
              {selectedComponents.length} of {COMPONENT_IDS.length} components included
            </p>
            <Button size="sm" variant="ghost" onClick={() => setSelectedComponents(COMPONENT_IDS)} disabled={allComponentsSelected}>
              Select all
            </Button>
          </div>
          <ul className="space-y-2">
            {BACKUP_COMPONENTS.map((component) => {
              const checked = selectedComponents.includes(component.id);
              return (
                <li key={component.id}>
                  <label
                    className={cn(
                      "flex cursor-pointer items-start gap-3 rounded-lg border p-3 transition-colors",
                      checked ? "border-moss/50 bg-moss-soft/25" : "border-line bg-surface hover:bg-sand/40",
                    )}
                  >
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() => toggleComponent(component.id)}
                      className="mt-0.5 h-4 w-4 shrink-0 accent-forest"
                    />
                    <span className="min-w-0">
                      <span className="block text-sm font-medium">{component.label}</span>
                      <span className="block text-[13px] text-ink-muted">{component.help}</span>
                    </span>
                  </label>
                </li>
              );
            })}
          </ul>
          {selectedComponents.length === 0 ? (
            <p role="alert" className="text-[13px] text-danger">Select at least one component to continue.</p>
          ) : null}
          <p className="flex gap-2 text-[13px] text-ink-muted">
            <Info className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
            Unchecked components are not written to the archive. The database records photo references, so excluding a
            photo component can leave those references without matching files if the archive is restored.
          </p>
          <Notice tone="amber" title="Android offline data">
            Unsynchronized Android records and photos that exist only on individual devices are not part of this
            central backup.
          </Notice>
        </div>
      </Dialog>

      <Dialog
        open={createStep === "confirm"}
        onClose={closeCreate}
        size="sm"
        title="Confirm Backup Creation"
        description="Step 3 of 3"
        footer={
          <>
            <Button onClick={closeCreate}>Cancel</Button>
            <Button type="submit" form="create-backup-form" variant="primary">Create Backup</Button>
          </>
        }
      >
        <form id="create-backup-form" onSubmit={(event) => void submitCreate(event)} className="space-y-4" noValidate>
          <p className="text-sm text-ink-muted">
            The archive will contain only the components listed below and will be saved in private server backup storage.
          </p>
          <div className="rounded-lg border border-line p-3">
            <p className="text-[13px] font-semibold">Included in this backup</p>
            <ul className="mt-1.5 space-y-1 text-sm">
              {selectedComponents.map((id) => (
                <li key={id} className="flex items-center gap-2">
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-tamarind" aria-hidden />
                  {COMPONENT_LABELS[id] ?? id}
                </li>
              ))}
            </ul>
            {excludedComponents.length ? (
              <>
                <p className="mt-3 text-[13px] font-semibold">Not included</p>
                <ul className="mt-1.5 space-y-1 text-sm text-ink-muted">
                  {excludedComponents.map((id) => (
                    <li key={id} className="flex items-center gap-2">
                      <XCircle className="h-4 w-4 shrink-0" aria-hidden />
                      {COMPONENT_LABELS[id] ?? id}
                    </li>
                  ))}
                </ul>
                <p className="mt-3 text-[13px] text-ink-muted">
                  Unchecked components will not be included in the generated archive.
                </p>
              </>
            ) : null}
          </div>
          {databaseWithoutPhotos ? (
            <Notice tone="amber" icon={AlertTriangle} title="Database without every photo component">
              The database contains references to tree and assessment photos. Because a photo component is excluded,
              restoring this archive will replace the database while the existing photo storage remains unchanged, so
              the two may not be a perfectly matched set.
            </Notice>
          ) : null}
          <CurrentPasswordField
            value={createPassword}
            onChange={(value) => { setCreatePassword(value); setCreateError(null); }}
            error={createError}
          />
        </form>
      </Dialog>

      <Dialog
        open={Boolean(detailsTarget)}
        onClose={() => setDetailsTarget(null)}
        size="lg"
        title="Backup details"
        description={detailsTarget?.name}
        footer={<Button onClick={() => setDetailsTarget(null)}>Close</Button>}
      >
        {detailsTarget ? (
          <dl>
            <DetailsRow label="Archive name"><span className="break-all font-mono text-[13px]">{detailsTarget.name}</span></DetailsRow>
            <DetailsRow label="Creation date and time">{formatDateTime(detailsTarget.createdAt)}</DetailsRow>
            <DetailsRow label="File size">{formatBytes(detailsTarget.size)}</DetailsRow>
            <DetailsRow label="Database">{detailsTarget.database ?? "—"}</DetailsRow>
            <DetailsRow label="Backup type">{detailsTarget.kind === "SAFETY" ? "Automatic safety backup" : "Manual backup"}</DetailsRow>
            <DetailsRow label="Status"><StatusBadge status={detailsTarget.status} /></DetailsRow>
            <DetailsRow label="Creator">{detailsTarget.createdBy ?? "—"}</DetailsRow>
            <DetailsRow label="Included components">{componentText(detailsTarget.components)}</DetailsRow>
            <DetailsRow label="Tree photos">{countText(detailsTarget.counts.treeImages)}</DetailsRow>
            <DetailsRow label="Leaf assessment photos">{countText(detailsTarget.counts.leafAssessments)}</DetailsRow>
            <DetailsRow label="AI runtime files">{countText(detailsTarget.counts.aiRuntimeFiles)}</DetailsRow>
            <DetailsRow label="Database collections">{countText(detailsTarget.counts.collections)}</DetailsRow>
            <DetailsRow label="Database documents">{countText(detailsTarget.counts.documents)}</DetailsRow>
            <DetailsRow label="Last restored">{detailsTarget.lastRestoredAt ? formatDateTime(detailsTarget.lastRestoredAt) : "Never"}</DetailsRow>
            <DetailsRow label="Checksum">
              <span className="break-all font-mono text-[12px]">{detailsTarget.sha256 ?? "—"}</span>
            </DetailsRow>
            {detailsTarget.error ? <DetailsRow label="Error"><span className="text-danger">{detailsTarget.error}</span></DetailsRow> : null}
          </dl>
        ) : null}
      </Dialog>

      <Dialog
        open={Boolean(downloadTarget)}
        onClose={closeDownload}
        size="sm"
        title="Download Backup Archive"
        description={downloadTarget?.name}
        footer={
          <>
            <Button onClick={closeDownload} disabled={downloading}>Cancel</Button>
            <Button type="submit" form="download-backup-form" variant="primary" loading={downloading}>Download backup</Button>
          </>
        }
      >
        <form id="download-backup-form" onSubmit={(event) => void submitDownload(event)} className="space-y-4" noValidate>
          <p className="text-sm text-ink-muted">
            You are exporting a VANE backup archive
            {downloadTarget ? ` (${downloadTarget.name}, ${formatBytes(downloadTarget.size)})` : ""}. It may contain the
            central database and potentially sensitive account information, so the download must be authorized.
          </p>
          <CurrentPasswordField
            value={downloadPassword}
            onChange={(value) => { setDownloadPassword(value); setDownloadError(null); }}
            error={downloadError}
          />
        </form>
      </Dialog>

      <Dialog
        open={Boolean(deleteTarget)}
        onClose={closeDelete}
        size="sm"
        title="Delete Backup"
        description={deleteTarget?.name}
        footer={
          <>
            <Button onClick={closeDelete} disabled={remove.isPending}>Cancel</Button>
            <Button type="submit" form="delete-backup-form" variant="danger" loading={remove.isPending}>Delete backup</Button>
          </>
        }
      >
        <form id="delete-backup-form" onSubmit={(event) => void submitDelete(event)} className="space-y-4" noValidate>
          <Notice tone="red" icon={AlertTriangle} title="This cannot be undone">
            <span className="break-all font-mono text-[13px]">{deleteTarget?.name}</span> will be permanently removed
            from private server backup storage. The most recent remaining backup is protected from deletion.
          </Notice>
          <CurrentPasswordField
            value={deletePassword}
            onChange={(value) => { setDeletePassword(value); setDeleteError(null); }}
            error={deleteError}
          />
        </form>
      </Dialog>

      <Dialog
        open={Boolean(validateTarget)}
        onClose={() => setValidateTarget(null)}
        size="sm"
        title="Validate Backup Archive"
        description={validateTarget?.name}
        footer={
          <>
            <Button onClick={() => setValidateTarget(null)}>Cancel</Button>
            <Button variant="primary" icon={ShieldCheck} onClick={() => void runHistoryValidation()}>Validate archive</Button>
          </>
        }
      >
        <p className="text-sm text-ink-muted">
          Validation checks the archive structure, manifest, checksums, and required components. It does not restore or
          modify the current environment, so no password is required.
        </p>
      </Dialog>

      <ValidationResultDialog
        open={historyValidationOpen}
        onClose={() => setHistoryValidationOpen(false)}
        report={historyValidation}
        error={historyValidationError}
      />

      <Dialog
        open={validatePromptOpen}
        onClose={() => setValidatePromptOpen(false)}
        size="sm"
        title="Validate Selected Archive"
        footer={
          <>
            <Button onClick={() => setValidatePromptOpen(false)}>Cancel</Button>
            <Button variant="primary" icon={ShieldCheck} onClick={() => void validatePanel()}>Validate archive</Button>
          </>
        }
      >
        <p className="text-sm text-ink-muted">
          The archive will be inspected for its structure, manifest, checksums, and required components. The current
          database, photos, and model assets will not be changed. No password is required.
        </p>
      </Dialog>

      <ValidationResultDialog
        open={panelResultOpen}
        onClose={() => setPanelResultOpen(false)}
        report={panelValidation?.report ?? null}
        error={panelValidationError}
      />

      <Dialog
        open={restorePromptOpen}
        onClose={() => { setRestorePromptOpen(false); setRestorePassword(""); setRestoreError(null); }}
        size="md"
        title="Confirm Restore"
        footer={
          <>
            <Button onClick={() => { setRestorePromptOpen(false); setRestorePassword(""); setRestoreError(null); }}>Cancel</Button>
            <Button type="submit" form="restore-backup-form" variant="danger">Restore Backup</Button>
          </>
        }
      >
        <form id="restore-backup-form" onSubmit={(event) => void submitRestore(event)} className="space-y-4" noValidate>
          <Notice tone="amber" icon={AlertTriangle} title="This replaces part of the current environment">
            You are about to replace the current VANE environment with the contents of the selected backup. Only the
            components included in this archive are replaced; everything else stays as it is.
          </Notice>
          <Notice tone="sky" icon={Info} title="Partial restore">
            Only the components included in this archive will be restored. Components not included will remain
            unchanged in the current VANE environment.
          </Notice>
          <div className="rounded-lg border border-line p-3 text-sm">
            <p className="text-[13px] font-semibold">Included in this archive</p>
            <p className="mt-1">{componentText(restoreComponents)}</p>
            {restoreExcluded.length ? (
              <>
                <p className="mt-3 text-[13px] font-semibold">Not included</p>
                <p className="mt-1 text-ink-muted">{componentText(restoreExcluded)}</p>
              </>
            ) : null}
          </div>
          {restoreDatabaseWithoutPhotos ? (
            <Notice tone="amber" icon={AlertTriangle} title="Database without matching photos">
              The database will be restored while the existing excluded photo storage remains unchanged. Photo
              references in the restored database may not match the current photos.
            </Notice>
          ) : null}
          <ul className="list-disc space-y-1 pl-5 text-sm text-ink-muted">
            <li>A complete safety backup is created automatically before replacement.</li>
            <li>If restoration fails, VANE attempts to recover from that safety backup.</li>
            <li>Restoring account data may require users to sign in again.</li>
          </ul>
          <p className="text-sm text-ink">
            Selected archive: <span className="break-all font-mono text-[13px]">{restoreArchiveName}</span>
          </p>
          <CurrentPasswordField
            value={restorePassword}
            onChange={(value) => { setRestorePassword(value); setRestoreError(null); }}
            error={restoreError}
          />
        </form>
      </Dialog>

      <Dialog
        open={Boolean(restoreOutcome)}
        onClose={() => setRestoreOutcome(null)}
        size="md"
        title={restoreOutcome?.ok ? "Restore completed" : "Restore failed"}
        footer={<Button onClick={() => setRestoreOutcome(null)}>Close</Button>}
      >
        {restoreOutcome?.ok ? (
          <div className="space-y-4">
            <Notice tone="green" icon={CheckCircle2} title="Environment restored">
              {restoreOutcome.result.name} was restored from the validated archive.
            </Notice>
            <dl>
              {restoreOutcome.result.components?.length ? (
                <DetailsRow label="Restored components">{componentText(restoreOutcome.result.components)}</DetailsRow>
              ) : null}
              <DetailsRow label="Safety backup"><span className="break-all font-mono text-[13px]">{restoreOutcome.result.safetyBackup.name}</span></DetailsRow>
              <DetailsRow label="Collections verified">{formatCount(restoreOutcome.result.verification.collections)}</DetailsRow>
              <DetailsRow label="Photo references checked">{formatCount(restoreOutcome.result.verification.imagePathsChecked)}</DetailsRow>
              <DetailsRow label="Pre-existing missing photo references">{formatCount(restoreOutcome.result.verification.imagePathsMissing)}</DetailsRow>
              <DetailsRow label="AI runtime files">{formatCount(restoreOutcome.result.verification.aiRuntimeFiles)}</DetailsRow>
            </dl>
            <p className="text-sm text-ink-muted">If the restored accounts differ from the current ones, you may be asked to sign in again.</p>
          </div>
        ) : restoreOutcome ? (
          <div className="space-y-3">
            <Notice tone="red" icon={XCircle} title="The restore did not complete">
              <span className="break-words">{restoreOutcome.message}</span>
            </Notice>
            <p className="text-sm text-ink-muted">
              {restoreOutcome.recovered === true
                ? "The previous environment was recovered from the safety backup."
                : restoreOutcome.recovered === false
                  ? "Automatic recovery also failed. Restore the safety backup manually before continuing."
                  : "Check the server log before retrying."}
            </p>
          </div>
        ) : null}
      </Dialog>
    </div>
  );
}
