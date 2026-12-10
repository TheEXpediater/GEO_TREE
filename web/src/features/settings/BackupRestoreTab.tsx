import { CheckCircle2, DatabaseBackup, Download, HardDrive, RotateCcw, ShieldCheck, Trash2 } from "lucide-react";
import { useRef, useState } from "react";

import { downloadProtectedFile } from "@/api/client";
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
import { Pagination, Table, Td, Th } from "@/components/ui/Navigation";
import { ConfirmDialog } from "@/components/ui/Overlay";
import { useToast } from "@/components/ui/Toast";
import { formatBytes, formatDateTime } from "@/lib/format";

const BASE = "/api/v1/admin/backups";

const COMPONENT_LABELS: Record<string, string> = {
  database: "Database",
  tree_images: "Tree photos",
  leaf_assessments: "Assessment photos",
  ai_runtime: "AI model assets",
};

function componentText(components: string[]): string {
  const labels = components.map((component) => COMPONENT_LABELS[component] ?? component);
  return labels.length ? labels.join(" · ") : "—";
}

export function BackupRestoreTab() {
  const toast = useToast();
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const overview = useBackupOverview();
  const history = useBackups({ page, pageSize });
  const create = useCreateBackup();
  const remove = useDeleteBackup();
  const validateStored = useValidateBackup();
  const validateUpload = useValidateBackupUpload();
  const restoreStored = useRestoreBackup();
  const restoreUpload = useRestoreBackupUpload();

  const [created, setCreated] = useState<BackupRecord | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<BackupRecord | null>(null);
  const [selectedId, setSelectedId] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [validation, setValidation] = useState<BackupValidation | null>(null);
  const [validatedSource, setValidatedSource] = useState<"stored" | "upload" | null>(null);
  const [restoreOpen, setRestoreOpen] = useState(false);
  const [restoreResult, setRestoreResult] = useState<RestoreResult | null>(null);
  const [progress, setProgress] = useState(0);
  const restoreCard = useRef<HTMLDivElement>(null);

  const items = history.data?.items ?? [];
  const restorable = items.filter((item) => item.status !== "FAILED");
  const effectiveId = selectedId || restorable[0]?.id || "";
  const selected = items.find((item) => item.id === effectiveId) ?? null;
  const validationMatches = validatedSource === "upload" ? Boolean(file) : Boolean(validation) && validation?.backupId === selected?.id;
  const busy = create.isPending || restoreStored.isPending || restoreUpload.isPending;

  async function download(record: BackupRecord) {
    try {
      await downloadProtectedFile(`${BASE}/${record.id}/download`, record.name);
    } catch (error) {
      toast.error("Couldn't download the backup", errorMessage(error));
    }
  }

  async function createBackup() {
    try {
      const record = await create.mutateAsync();
      setCreated(record);
      setPage(1);
      toast.success("Backup created", record.name);
    } catch (error) {
      toast.error("Backup creation failed", errorMessage(error));
    }
  }

  async function validateExisting(id: string) {
    setSelectedId(id);
    setFile(null);
    setValidation(null);
    setValidatedSource(null);
    setRestoreResult(null);
    try {
      const report = await validateStored.mutateAsync(id);
      setValidation(report);
      setValidatedSource("stored");
      toast.success("Archive validated", report.name);
    } catch (error) {
      toast.error("Archive validation failed", errorMessage(error));
    }
  }

  async function validateUploaded() {
    if (!file) return;
    setValidation(null);
    setValidatedSource(null);
    setRestoreResult(null);
    setProgress(0);
    try {
      const report = await validateUpload.mutateAsync({ file, onProgress: setProgress });
      setValidation(report);
      setValidatedSource("upload");
      toast.success("Archive validated", report.name);
    } catch (error) {
      toast.error("Archive validation failed", errorMessage(error));
    }
  }

  function startRestore(record?: BackupRecord) {
    if (record) {
      setSelectedId(record.id);
      setFile(null);
      setValidation(null);
      setValidatedSource(null);
      setRestoreResult(null);
      void validateExisting(record.id);
    }
    restoreCard.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  async function confirmRestore() {
    setProgress(0);
    try {
      const result = file && validatedSource === "upload"
        ? await restoreUpload.mutateAsync({ file, onProgress: setProgress })
        : await restoreStored.mutateAsync(selected?.id ?? effectiveId);
      setRestoreResult(result);
      setValidation(null);
      setValidatedSource(null);
      setRestoreOpen(false);
      toast.success("Restore completed", `Recovery point: ${result.safetyBackup.name}`);
    } catch (error) {
      setRestoreOpen(false);
      toast.error("Restore failed", errorMessage(error));
    }
  }

  async function confirmDelete() {
    if (!deleteTarget) return;
    try {
      await remove.mutateAsync(deleteTarget.id);
      toast.success("Backup deleted", deleteTarget.name);
      if (created?.id === deleteTarget.id) setCreated(null);
      if (selectedId === deleteTarget.id) setSelectedId("");
    } catch (error) {
      toast.error("Couldn't delete the backup", errorMessage(error));
    } finally {
      setDeleteTarget(null);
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
          description="One archive with the complete database, central tree and assessment photos, and the model assets used for leaf inference."
          action={
            <Button variant="primary" icon={DatabaseBackup} loading={create.isPending} disabled={busy || overview.data?.serviceAvailable === false} onClick={() => void createBackup()}>
              Create Backup
            </Button>
          }
        />
        <div className="space-y-4 p-5">
          <ul className="flex flex-wrap gap-2">
            {["Database", "Tree photos", "Assessment photos", "AI model assets"].map((label) => (
              <li key={label} className="rounded-full bg-sand px-3 py-1 text-[13px] text-ink-muted">{label}</li>
            ))}
          </ul>
          {create.isPending ? <p role="status" className="text-sm text-ink-muted">Creating the archive and verifying its checksums… large backups can take a minute.</p> : null}
          {created ? (
            <Notice tone="green" icon={CheckCircle2} title="Backup created">
              <span className="flex flex-wrap items-center gap-3">
                <span>{created.name} · {formatBytes(created.size)}</span>
                <Button size="sm" icon={Download} onClick={() => void download(created)}>Download backup</Button>
              </span>
            </Notice>
          ) : null}
        </div>
      </Card>

      <Card>
        <CardHeader icon={HardDrive} title="Backup history" description="Archives stored in private server backup storage." />
        {history.isLoading ? (
          <div className="flex min-h-40 items-center justify-center" role="status"><Spinner label="Loading backups..." /></div>
        ) : history.error ? (
          <ErrorState error={history.error} onRetry={() => history.refetch()} className="m-5" />
        ) : items.length === 0 ? (
          <EmptyState className="m-4" title="No backups yet" description="Create the first complete VANE backup to protect the database and central photos." />
        ) : (
          <>
            <Table label="Backup history">
              <thead>
                <tr><Th>Backup name</Th><Th>Date and time</Th><Th>File size</Th><Th>Components</Th><Th>Status</Th><Th>Actions</Th></tr>
              </thead>
              <tbody>
                {items.map((record) => (
                  <tr key={record.id}>
                    <Td className="min-w-52">
                      <span className="block truncate font-mono text-[13px] font-medium">{record.name}</span>
                      {record.kind === "SAFETY" ? <span className="text-xs text-ink-faint">Automatic safety backup</span> : null}
                      {record.error ? <span className="block text-xs text-danger">{record.error}</span> : null}
                    </Td>
                    <Td className="whitespace-nowrap">{formatDateTime(record.createdAt)}</Td>
                    <Td className="num whitespace-nowrap">{formatBytes(record.size)}</Td>
                    <Td className="min-w-56 text-ink-muted">{componentText(record.components)}</Td>
                    <Td><StatusBadge status={record.status} /></Td>
                    <Td>
                      <div className="flex flex-wrap gap-1.5">
                        <Button size="sm" icon={Download} disabled={record.status === "FAILED"} onClick={() => void download(record)}>Download</Button>
                        <Button size="sm" icon={RotateCcw} disabled={record.status === "FAILED"} onClick={() => startRestore(record)}>Restore</Button>
                        <Button size="sm" variant="ghost" icon={Trash2} onClick={() => setDeleteTarget(record)}>Delete</Button>
                      </div>
                    </Td>
                  </tr>
                ))}
              </tbody>
            </Table>
            <div className="px-5 py-3">
              <Pagination page={page} pageSize={pageSize} total={history.data?.total ?? 0} onPage={setPage}
                onPageSizeChange={(size) => { setPage(1); setPageSize(size); }} noun="backups" />
            </div>
          </>
        )}
      </Card>

      <div ref={restoreCard}>
        <Card>
          <CardHeader icon={RotateCcw} title="Restore backup" description="Validate an archive, review what it contains, then replace the current environment." />
          <div className="space-y-5 p-5">
            <div className="grid gap-4 md:grid-cols-2">
              <label className="block text-sm">
                <span className="mb-1 block font-medium text-ink">Existing backup</span>
                <select
                  aria-label="Backup to restore"
                  value={effectiveId}
                  onChange={(event) => { setSelectedId(event.target.value); setFile(null); setValidation(null); setValidatedSource(null); setRestoreResult(null); }}
                  className="h-10 w-full rounded-lg border border-line-strong bg-surface px-3 text-ink"
                >
                  {restorable.length === 0 ? <option value="">No backups available</option> : null}
                  {restorable.map((record) => (
                    <option key={record.id} value={record.id}>{record.name} · {formatDateTime(record.createdAt)}</option>
                  ))}
                </select>
              </label>
              <label className="block text-sm">
                <span className="mb-1 block font-medium text-ink">Or upload a previously downloaded ZIP</span>
                <input
                  type="file"
                  accept=".zip,application/zip"
                  aria-label="Upload a VANE backup archive"
                  onChange={(event) => {
                    setFile(event.target.files?.[0] ?? null);
                    setValidation(null);
                    setValidatedSource(null);
                    setRestoreResult(null);
                  }}
                  className="block w-full text-sm text-ink-muted file:mr-3 file:rounded-lg file:border file:border-line-strong file:bg-surface file:px-3 file:py-2 file:text-sm file:font-medium file:text-ink"
                />
              </label>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button icon={ShieldCheck} variant="secondary" loading={validateStored.isPending || validateUpload.isPending}
                disabled={file ? validateUpload.isPending : !effectiveId || validateStored.isPending}
                onClick={() => void (file ? validateUploaded() : validateExisting(effectiveId))}>
                Validate archive
              </Button>
              <Button icon={RotateCcw} variant="danger" disabled={!validationMatches || busy || !validation} onClick={() => setRestoreOpen(true)}>
                Restore
              </Button>
            </div>
            {file && (validateUpload.isPending || (restoreUpload.isPending && progress < 1)) ? (
              <div className="space-y-1"><ProgressBar value={progress} label="Upload progress" /><p className="num text-xs text-ink-muted">{Math.round(progress * 100)}%</p></div>
            ) : null}
            {validation ? (
              <Notice tone="green" icon={CheckCircle2} title="Archive validated">
                <dl className="mt-2 grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-3">
                  <DataItem label="Archive">{validation.name}</DataItem>
                  <DataItem label="Created">{formatDateTime(validation.createdAt)}</DataItem>
                  <DataItem label="Database">{validation.database}</DataItem>
                  <DataItem label="File size">{formatBytes(validation.bytes)}</DataItem>
                  <DataItem label="Components">{componentText(validation.components)}</DataItem>
                  <DataItem label="Checksum" mono>{validation.sha256.slice(0, 16)}…</DataItem>
                </dl>
              </Notice>
            ) : null}
            {restoreResult ? (
              <Notice tone="green" icon={CheckCircle2} title="Restore completed">
                <p>{restoreResult.name} was restored. Safety backup: {restoreResult.safetyBackup.name}.</p>
                <p className="mt-1">Verified {restoreResult.verification.collections} collections and {restoreResult.verification.imagePathsChecked} photo references
                  {restoreResult.verification.imagePathsMissing ? ` (${restoreResult.verification.imagePathsMissing} pre-existing missing photo references)` : ""}.</p>
                <p className="mt-1">If the restored accounts differ from the current ones, you may be asked to sign in again.</p>
              </Notice>
            ) : null}
            <p className="text-xs text-ink-muted">
              A complete safety backup of the current environment is created automatically before anything is replaced.
              If the restore fails, VANE attempts to recover from that safety backup.
            </p>
          </div>
        </Card>
      </div>

      <ConfirmDialog
        open={restoreOpen}
        onCancel={() => setRestoreOpen(false)}
        onConfirm={() => void confirmRestore()}
        title="Restore this backup?"
        confirmLabel="Restore backup"
        busy={restoreStored.isPending || restoreUpload.isPending}
      >
        <p>This replaces the current database, tree photos, assessment photos, and runtime model assets with the contents of the selected archive.</p>
        {validation ? <p><strong>{validation.name}</strong> · {formatDateTime(validation.createdAt)} · {formatBytes(validation.bytes)}</p> : null}
        <p>A safety backup is created first. Automatic recovery is attempted if the restore fails, but this is still a destructive operation.</p>
      </ConfirmDialog>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => void confirmDelete()}
        title="Delete this backup?"
        confirmLabel="Delete backup"
        busy={remove.isPending}
      >
        <p>{deleteTarget?.name} will be removed from backup storage. This cannot be undone.</p>
        <p>The most recent remaining backup is protected from deletion.</p>
      </ConfirmDialog>
    </div>
  );
}
