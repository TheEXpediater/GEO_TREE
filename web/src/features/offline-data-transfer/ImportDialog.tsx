import { useRef, useState } from "react";

import { Button } from "@/components/ui/Button";
import { Field, Input } from "@/components/ui/Form";
import { ConfirmActionDialog, Dialog } from "@/components/ui/Overlay";
import { cancelImport, commitImport, validateImport, type ImportPreview, type ImportResult } from "./api";

export function ImportDialog({ open, onClose, superAdmin, onComplete }: { open: boolean; onClose: () => void; superAdmin: boolean; onComplete: () => void }) {
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<ImportPreview | null>(null);
  const [result, setResult] = useState<ImportResult | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [confirmError, setConfirmError] = useState("");
  const [password, setPassword] = useState("");
  const generation = useRef(0);
  const stagedToken = useRef<string | null>(null);

  async function validate() {
    if (!file) return;
    const requestId = ++generation.current;
    setBusy(true); setError(""); setPreview(null);
    if (stagedToken.current) await cancelImport(stagedToken.current).catch(() => undefined);
    stagedToken.current = null;
    try {
      const next = await validateImport(file);
      if (requestId !== generation.current) { void cancelImport(next.stageToken).catch(() => undefined); return; }
      stagedToken.current = next.stageToken;
      setPreview(next);
      setResult(null);
    } catch (e) {
      if (requestId === generation.current) setError((e as Error).message);
    } finally {
      if (requestId === generation.current) setBusy(false);
    }
  }

  function close() {
    generation.current += 1;
    if (stagedToken.current && !result) void cancelImport(stagedToken.current).catch(() => undefined);
    stagedToken.current = null;
    setPreview(null); setResult(null); setPassword(""); setConfirmOpen(false); setConfirmError(""); setBusy(false); setError("");
    onClose();
  }

  async function apply() {
    if (!preview || !superAdmin || !password) return;
    const token = preview.stageToken;
    setBusy(true); setConfirmError("");
    const secret = password;
    setPassword("");
    try {
      const applied = await commitImport(token, secret);
      stagedToken.current = null;
      setResult(applied);
      setConfirmOpen(false);
      onComplete();
    } catch (e) {
      setConfirmError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const counts = preview?.counts ?? {};
  const skipped = (counts.duplicate ?? 0) + (counts.conflict ?? 0);

  return (
    <>
      <Dialog
        open={open}
        onClose={close}
        title="Import VANE tree data"
        description="Validate a workbook or package before any record is written."
        footer={
          <>
            <Button variant="secondary" onClick={close}>Close</Button>
            {preview && !result ? (
              <Button variant="primary" disabled={!superAdmin || busy} onClick={() => { setConfirmError(""); setConfirmOpen(true); }}>
                Continue to confirmation
              </Button>
            ) : null}
          </>
        }
      >
        <div className="space-y-4">
          <p className="text-sm text-ink-muted">
            Imports need a live server connection. Choosing a file and validating it changes nothing. Historical activity entries are checked but never replayed
            into the live activity log.
          </p>
          <input
            type="file"
            accept=".xlsx,.zip,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,application/zip"
            aria-label="Choose a VANE workbook or data package"
            className="block w-full text-sm"
            onChange={(e) => { setFile(e.target.files?.[0] ?? null); setPreview(null); setResult(null); setError(""); }}
          />
          <Button disabled={!file || busy} loading={busy} onClick={() => void validate()}>{busy ? "Validating…" : "Validate file"}</Button>
          {error ? <p role="alert" className="text-sm text-danger">{error}</p> : null}

          {preview ? (
            <section className="space-y-2">
              <h3 className="font-semibold">Import preview</h3>
              <dl className="divide-y divide-line overflow-hidden rounded-lg border border-line text-[13px]">
                {[
                  ["File", file?.name ?? "Selected file"],
                  ["Format", preview.format === "xlsx" ? "Excel workbook (.xlsx)" : "ZIP data package"],
                  ["New tree records", `${counts.create ?? 0}`],
                  ["Related assessments", `${counts.assessments ?? 0}`],
                  ["Duplicates (skipped)", `${counts.duplicate ?? 0}`],
                  ["Conflicts (rejected)", `${counts.conflict ?? 0}`],
                  ["Invalid records", "0 — the whole file is rejected if any record is invalid"],
                  ["Activity entries reviewed", `${counts.activityLogs ?? 0} (not replayed)`],
                ].map(([label, value]) => (
                  <div key={label} className="flex items-start justify-between gap-3 px-3 py-2">
                    <dt className="text-ink-muted">{label}</dt>
                    <dd className="text-right font-medium">{value}</dd>
                  </div>
                ))}
              </dl>
              {preview.rows.length ? (
                <ul className="max-h-40 overflow-auto text-[13px]">
                  {preview.rows.map((row) => (
                    <li key={row.id} className="flex justify-between gap-3 border-b border-line/60 py-1">
                      <span className="font-mono">{row.tree_code}</span>
                      <span className={row.outcome === "create" ? "text-tamarind" : row.outcome === "duplicate" ? "text-ink-muted" : "text-danger"}>{row.outcome}</span>
                    </li>
                  ))}
                </ul>
              ) : null}
              {!superAdmin ? <p className="text-sm text-ink-muted">Super Admin permission is required to apply this import.</p> : null}
            </section>
          ) : null}

          {result ? (
            <p role="status" className="rounded-lg bg-moss-soft/70 px-3 py-2 text-sm">
              Import complete: {result.created} tree(s) created, {result.assessments} assessment(s) added, {result.skipped} duplicate(s) skipped,{" "}
              {result.conflicts.length} conflict(s) rejected.
            </p>
          ) : null}
        </div>
      </Dialog>

      <ConfirmActionDialog
        open={confirmOpen}
        onCancel={() => { if (!busy) { setConfirmOpen(false); setConfirmError(""); setPassword(""); } }}
        onConfirm={() => void apply()}
        busy={busy}
        error={confirmError}
        confirmDisabled={!password}
        title="Confirm Import"
        confirmLabel="Confirm Import"
        description="Final confirmation before any record is written."
        warning="Existing records are never overwritten. Trees with an id or Tree Code that already exists are skipped or rejected."
        summary={[
          { label: "File", value: file?.name ?? "Selected file" },
          { label: "New tree records", value: `${counts.create ?? 0}` },
          { label: "Related assessments", value: `${counts.assessments ?? 0}` },
          { label: "Skipped duplicates", value: `${counts.duplicate ?? 0}` },
          { label: "Rejected conflicts", value: `${counts.conflict ?? 0}` },
          { label: "Total rows examined", value: `${(counts.create ?? 0) + skipped}` },
        ]}
      >
        <p>A successful import creates only the new records and keeps every existing record unchanged.</p>
        <Field label="Current password" required hint="Confirm your Super Admin password to apply the import.">
          {(props) => <Input {...props} type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />}
        </Field>
        {!password ? <p className="text-xs text-ink-faint">The Confirm button needs your current password.</p> : null}
      </ConfirmActionDialog>
    </>
  );
}
