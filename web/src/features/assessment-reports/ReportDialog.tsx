import { useEffect, useMemo, useRef, useState } from "react";
import { request } from "@/api/client";
import { Button } from "@/components/ui/Button";
import { Dialog, ConfirmActionDialog } from "@/components/ui/Overlay";
import { AreaMapPicker } from "./AreaMapPicker";

type Assessment = { assessmentId: string; status: string; className: string | null; confidence: number | null; createdAt: string | null };
type ReportTree = {
  id: string; treeCode: string; latitude: number | null; longitude: number | null; accuracyMeters: number | null;
  locationCapturedAt: string | null; assessments: Assessment[];
};
type Report = {
  scope: string;
  generatedAt: string;
  generatedBy?: { displayName: string; email: string | null; role: string | null };
  treeCount: number;
  assessmentCounts: Record<string, number>;
  items: ReportTree[];
};

const SCOPES = {
  selected: "Selected trees",
  area: "Selected geographic area",
  campus: "Entire campus",
} as const;

const COLUMNS = ["Tree ID", "Geographic location", "Latest leaf condition", "Confidence", "Assessment date"];

function latestAssessment(tree: ReportTree): Assessment | undefined {
  return tree.assessments.find((item) => item.status === "COMPLETED" || item.status === "UNCERTAIN");
}

function location(tree: ReportTree): string {
  if (tree.latitude === null || tree.longitude === null) return "Not recorded";
  const accuracy = tree.accuracyMeters === null ? "" : ` · ±${tree.accuracyMeters.toFixed(0)} m`;
  return `${tree.latitude.toFixed(6)}, ${tree.longitude.toFixed(6)}${accuracy}`;
}

/**
 * A short, table-based printable report. It uses saved assessment history only — never the current
 * model — and it never embeds tree or leaf images.
 */
export function ReportDialog({ open, onClose, ids }: { open: boolean; onClose: () => void; ids: string[] }) {
  const [scope, setScope] = useState<"selected" | "campus" | "area">("selected");
  const [points, setPoints] = useState<Array<[number, number]>>([]);
  const [finished, setFinished] = useState(false);
  const [areaCount, setAreaCount] = useState<number | null>(null);
  const [prepared, setPrepared] = useState<Report | null>(null);
  const [report, setReport] = useState<Report | null>(null);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const requestId = useRef(0);
  const selectionKey = useMemo(() => [...ids].sort().join(","), [ids]);

  useEffect(() => {
    requestId.current += 1;
    setScope(ids.length ? "selected" : "campus");
    setPoints([]); setFinished(false); setAreaCount(null);
    setPrepared(null); setReport(null); setConfirmOpen(false); setError(""); setLoading(false);
  }, [open, selectionKey]); // eslint-disable-line react-hooks/exhaustive-deps

  function changeScope(next: typeof scope) {
    requestId.current += 1;
    setScope(next); setPrepared(null); setReport(null); setError("");
    setPoints([]); setFinished(false); setAreaCount(null);
  }

  async function countArea() {
    if (points.length < 3) { setError("Add at least three points to close the area."); return; }
    const ring = [...points, points[0]].map(([lat, lon]) => [lon, lat]);
    try {
      setError("");
      const result = await request<{ treeCount: number }>("/api/v1/admin/assessment-reports/area/count", { method: "POST", json: { scope: "area", polygon: ring } });
      setAreaCount(result.treeCount);
      setFinished(true);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  /** Reads the saved records and opens the confirmation; nothing is rendered yet. */
  async function prepare() {
    if (scope === "selected" && !ids.length) { setError("Select at least one tree, or choose another report scope."); return; }
    if (scope === "area" && (!finished || !areaCount)) { setError("Finish the map area first."); return; }
    const id = ++requestId.current;
    setLoading(true); setError(""); setReport(null);
    const polygon = scope === "area" ? [...points, points[0]].map(([lat, lon]) => [lon, lat]) : undefined;
    try {
      const result = await request<Report>("/api/v1/admin/assessment-reports/preview", { method: "POST", json: { scope, treeIds: ids, polygon } });
      if (requestId.current !== id) return;
      if (!result.treeCount) { setError("This scope contains no active tree records."); return; }
      setPrepared(result);
      setConfirmOpen(true);
    } catch (e) {
      if (requestId.current === id) setError((e as Error).message);
    } finally {
      if (requestId.current === id) setLoading(false);
    }
  }

  function generate() {
    setReport(prepared);
    setConfirmOpen(false);
  }

  const scopeLabel = scope === "selected" ? `${SCOPES.selected} (${ids.length})` : SCOPES[scope];
  const assessed = report ? report.items.filter((tree) => latestAssessment(tree)).length : 0;

  return (
    <>
      <Dialog
        open={open}
        onClose={onClose}
        title="Assessment report"
        description="A short printable table built from saved assessment records."
        size="xl"
        className="report-dialog"
        footer={
          <>
            <Button variant="secondary" onClick={onClose}>Close</Button>
            {report ? (
              <Button variant="primary" onClick={() => window.print()}>Print / Save PDF</Button>
            ) : (
              <Button variant="primary" disabled={loading} loading={loading} onClick={() => void prepare()}>
                {loading ? "Preparing…" : "Generate report"}
              </Button>
            )}
          </>
        }
      >
        <div className="space-y-4">
          {!report ? (
            <>
              <label className="flex flex-wrap items-center gap-2 text-sm">
                Report scope
                <select value={scope} onChange={(e) => changeScope(e.target.value as typeof scope)} className="rounded-md border border-line-strong bg-surface px-2 py-1.5">
                  <option value="selected">Selected trees ({ids.length})</option>
                  <option value="area">Selected map area</option>
                  <option value="campus">Entire campus (active trees)</option>
                </select>
              </label>
              <p className="text-[13px] text-ink-muted">
                The report lists Tree ID, geographic location, the latest saved leaf condition, its confidence and the assessment date.
                Images are not included. Archived trees are left out.
              </p>
              {scope === "area" ? (
                <section className="space-y-2">
                  <p className="text-sm text-ink-muted">Click the map to add the corners of the area, then finish the area.</p>
                  <AreaMapPicker points={points} onPoint={(point) => { setPoints((p) => [...p, point]); setFinished(false); setAreaCount(null); }} />
                  <div className="flex flex-wrap gap-2">
                    <Button size="sm" disabled={finished || points.length < 3} onClick={() => void countArea()}>Finish area</Button>
                    <Button size="sm" variant="secondary" disabled={!points.length} onClick={() => { setPoints((p) => p.slice(0, -1)); setFinished(false); setAreaCount(null); }}>Undo point</Button>
                    <Button size="sm" variant="ghost" disabled={!points.length} onClick={() => { setPoints([]); setFinished(false); setAreaCount(null); }}>Clear area</Button>
                    {finished ? <span role="status" className="self-center text-sm">{areaCount} active tree(s) in this area</span> : null}
                  </div>
                </section>
              ) : null}
              {error ? <p role="alert" className="text-sm text-danger">{error}</p> : null}
            </>
          ) : (
            <article className="report-print space-y-3">
              <header className="space-y-2">
                <h1 className="text-2xl font-semibold">VANE Tree Assessment Report</h1>
                <p className="text-sm text-ink-muted">
                  Scope: {report.scope === "campus" ? SCOPES.campus : report.scope === "area" ? SCOPES.area : SCOPES.selected} ·{" "}
                  {report.treeCount} tree(s) · {assessed} with a saved assessment
                </p>
                <dl className="report-attribution grid grid-cols-2 gap-x-6 gap-y-1 border-y border-line py-2 text-sm sm:grid-cols-[minmax(0,0.9fr)_minmax(0,1.3fr)_minmax(0,0.8fr)_minmax(0,1.5fr)]">
                  <div>
                    <dt className="text-2xs uppercase tracking-wider text-ink-faint">Generated by</dt>
                    <dd className="font-medium">{report.generatedBy?.displayName ?? "Unknown user"}</dd>
                  </div>
                  <div>
                    <dt className="text-2xs uppercase tracking-wider text-ink-faint">Account</dt>
                    <dd>{report.generatedBy?.email ?? "—"}</dd>
                  </div>
                  <div>
                    <dt className="text-2xs uppercase tracking-wider text-ink-faint">Role</dt>
                    <dd>{report.generatedBy?.role ?? "—"}</dd>
                  </div>
                  <div>
                    <dt className="text-2xs uppercase tracking-wider text-ink-faint">Generated</dt>
                    <dd>{new Date(report.generatedAt).toLocaleString()}</dd>
                  </div>
                </dl>
              </header>
              <table className="w-full border-collapse text-left text-[13px]">
                <thead>
                  <tr>
                    {COLUMNS.map((column) => <th key={column} className="border-b border-line px-2 py-2 font-semibold">{column}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {report.items.map((tree) => {
                    const latest = latestAssessment(tree);
                    return (
                      <tr key={tree.id} className="break-inside-avoid align-top">
                        <td className="border-b border-line px-2 py-2 font-mono">{tree.treeCode}</td>
                        <td className="border-b border-line px-2 py-2">{location(tree)}</td>
                        <td className="border-b border-line px-2 py-2">{latest?.className ?? "No saved assessment"}</td>
                        <td className="border-b border-line px-2 py-2 num">{latest?.confidence == null ? "—" : `${(latest.confidence * 100).toFixed(1)}%`}</td>
                        <td className="border-b border-line px-2 py-2">{latest?.createdAt ? new Date(latest.createdAt).toLocaleDateString() : "—"}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </article>
          )}
        </div>
        <style>{`@media print {
          @page { margin: 14mm; }
          html, body { height:auto !important; min-height:0 !important; overflow:visible !important; background:#fff !important; }
          body > * { display:none !important; }
          body > div:has(.report-dialog) { display:block !important; position:static !important; inset:auto !important; width:auto !important; height:auto !important; margin:0 !important; padding:0 !important; overflow:visible !important; }
          body > div:has(.report-dialog) > [aria-hidden] { display:none !important; }
          .report-dialog { display:block !important; position:static !important; width:100% !important; max-width:none !important; max-height:none !important; overflow:visible !important; box-shadow:none !important; border:0 !important; border-radius:0 !important; animation:none !important; background:#fff !important; }
          .report-dialog > div:first-child, .report-dialog > div:last-child { display:none !important; }
          .report-dialog > div:nth-child(2) { display:block !important; overflow:visible !important; max-height:none !important; padding:0 !important; }
          .report-print { display:block !important; color:#000 !important; }
          .report-print table { width:100% !important; border-collapse:collapse !important; }
          .report-print thead { display:table-header-group !important; }
          .report-print tr { break-inside:avoid !important; page-break-inside:avoid !important; }
          .report-print .report-attribution { break-inside:avoid !important; page-break-inside:avoid !important; border-color:#bbb !important; }
          .report-print h1, .report-print p, .report-print dt, .report-print dd { color:#000 !important; }
        }`}</style>
      </Dialog>

      <ConfirmActionDialog
        open={confirmOpen}
        onCancel={() => setConfirmOpen(false)}
        onConfirm={generate}
        title="Generate Report"
        description="Generates the printable table for the scope below."
        confirmLabel="Generate Report"
        summary={[
          { label: "Scope", value: scopeLabel },
          { label: "Trees", value: `${prepared?.treeCount ?? 0}` },
          {
            label: "Assessments",
            value: prepared ? `${prepared.assessmentCounts.completed ?? 0} completed · ${prepared.assessmentCounts.uncertain ?? 0} uncertain · ${prepared.assessmentCounts.failed ?? 0} failed` : "—",
          },
          { label: "Columns", value: COLUMNS.join(", ") },
          { label: "Output", value: "Printable page — print or save as PDF in the browser" },
          { label: "Archived trees", value: "Not included" },
        ]}
        warning="The report uses saved assessment records. It does not run the current model or include photos."
      />
    </>
  );
}
