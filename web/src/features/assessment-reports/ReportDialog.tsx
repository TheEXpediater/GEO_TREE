import { useEffect, useMemo, useRef, useState } from "react";
import { request } from "@/api/client";
import { Button } from "@/components/ui/Button";
import { Dialog } from "@/components/ui/Overlay";
import { AuthImage } from "@/components/AuthImage";
import { AreaMapPicker } from "./AreaMapPicker";

type Assessment = { assessmentId: string; status: string; className: string | null; confidence: number | null; modelDisplayName: string | null; modelVersion: number | null; createdAt: string | null; imageUrl: string | null };
type Report = { scope: string; generatedAt: string; treeCount: number; assessmentCounts: Record<string, number>; items: Array<{ id: string; treeCode: string; latitude: number | null; longitude: number | null; accuracyMeters: number | null; altitudeMeters: number | null; locationCapturedAt: string | null; assessments: Assessment[] }> };

export function ReportDialog({ open, onClose, ids }: { open: boolean; onClose: () => void; ids: string[] }) {
  const [scope, setScope] = useState<"selected" | "campus" | "area">("selected");
  const [points, setPoints] = useState<Array<[number, number]>>([]); const [finished, setFinished] = useState(false); const [areaCount, setAreaCount] = useState<number | null>(null);
  const [report, setReport] = useState<Report | null>(null); const [error, setError] = useState(""); const [loading, setLoading] = useState(false); const requestId = useRef(0);
  const selectionKey = useMemo(() => [...ids].sort().join(","), [ids]);
  useEffect(() => { requestId.current += 1; setReport(null); setError(""); setLoading(false); setScope("selected"); setPoints([]); setFinished(false); setAreaCount(null); }, [open, selectionKey]);
  function changeScope(next: typeof scope) { requestId.current += 1; setScope(next); setReport(null); setError(""); setPoints([]); setFinished(false); setAreaCount(null); }
  async function countArea() {
    if (points.length < 3) { setError("Draw at least three polygon points before finishing the area."); return; }
    const ring: Array<[number, number]> = [...points, points[0]];
    try { setError(""); const result = await request<{ treeCount: number }>("/api/v1/admin/assessment-reports/area/count", { method: "POST", json: { scope: "area", polygon: ring.map(([lat, lon]) => [lon, lat]) } }); setAreaCount(result.treeCount); setFinished(true); }
    catch (e) { setError((e as Error).message); }
  }
  async function generate() {
    const id = ++requestId.current; setLoading(true); setError(""); setReport(null);
    const polygon = scope === "area" ? [...points, points[0]].map(([lat, lon]) => [lon, lat]) : undefined;
    try {
      const result = await request<Report>("/api/v1/admin/assessment-reports/preview", { method: "POST", json: { scope, treeIds: ids, polygon } });
      if (requestId.current === id) setReport(result);
    } catch (e) { if (requestId.current === id) setError((e as Error).message); }
    finally { if (requestId.current === id) setLoading(false); }
  }
  return <Dialog open={open} onClose={onClose} title="Assessment report" description="Uses saved historical assessment records and stored model details." size="xl" className="report-dialog" footer={<><Button variant="secondary" onClick={onClose}>Close</Button>{report ? <Button variant="primary" onClick={() => window.print()}>Print / Save PDF</Button> : <Button variant="primary" disabled={loading || (scope === "selected" && !ids.length) || (scope === "area" && (!finished || areaCount === 0))} onClick={() => void generate()}>{loading ? "Generating…" : "Generate report"}</Button>}</>}>
    <div className="space-y-4">
      <label className="text-sm">Report scope <select value={scope} onChange={e => changeScope(e.target.value as typeof scope)} className="ml-2 rounded border p-2"><option value="selected">Selected trees ({ids.length})</option><option value="area">Selected map area</option><option value="campus">Entire Campus (active trees)</option></select></label>
      {scope === "area" && !report ? <section className="space-y-2"><p className="text-sm text-ink-muted">Click the map to add polygon vertices. Finish the polygon to see the number of active trees inside it.</p><AreaMapPicker points={points} onPoint={point => { setPoints(p => [...p, point]); setFinished(false); setAreaCount(null); }} /><div className="flex flex-wrap gap-2"><Button size="sm" disabled={finished || points.length < 3} onClick={() => void countArea()}>Finish area</Button><Button size="sm" variant="secondary" disabled={!points.length} onClick={() => { setPoints(p => p.slice(0, -1)); setFinished(false); setAreaCount(null); }}>Undo point</Button><Button size="sm" variant="ghost" disabled={!points.length} onClick={() => { setPoints([]); setFinished(false); setAreaCount(null); }}>Clear area</Button>{finished ? <span role="status" className="self-center text-sm">{areaCount} active tree(s) in this area</span> : null}</div>{finished && areaCount ? <p className="text-sm">Area points: {points.map(([lat, lon]) => `${lat.toFixed(5)}, ${lon.toFixed(5)}`).join("; ")}</p> : null}</section> : null}
      {error ? <p role="alert" className="text-danger">{error}</p> : null}
      {loading ? <p role="status">Preparing report data…</p> : null}
      {report ? <article className="report-print"><h1 className="text-2xl font-semibold">GEO Tree Assessment Report</h1><p>Scope: {report.scope === "campus" ? "Entire Campus — active registered trees" : report.scope === "area" ? "Selected geographic area" : "Selected trees"}</p><p>Generated {new Date(report.generatedAt).toLocaleString()} · {report.treeCount} trees · {report.assessmentCounts.completed} completed, {report.assessmentCounts.uncertain} uncertain, {report.assessmentCounts.failed} failed assessments</p>
        {report.items.map(tree => <section key={tree.id} className="my-5 border-t pt-3"><h2 className="text-lg font-semibold">{tree.treeCode} · {tree.id}</h2><p>Coordinates: {tree.latitude ?? "Not recorded"}, {tree.longitude ?? "Not recorded"} · accuracy {tree.accuracyMeters == null ? "Not recorded" : `${tree.accuracyMeters} m`}</p>{tree.assessments.length ? tree.assessments.map(a => <div key={a.assessmentId} className="my-3 grid grid-cols-[120px_1fr] gap-3 break-inside-avoid">{a.imageUrl ? <AuthImage src={a.imageUrl} alt={`Leaf image for ${a.assessmentId}`} className="max-h-36 rounded object-contain" /> : <span>Image unavailable</span>}<div><p>Status: {a.status}</p>{a.status === "COMPLETED" || a.status === "UNCERTAIN" ? <><p>{a.className ?? "Condition not recorded"} · {a.confidence == null ? "Confidence not recorded" : `${(a.confidence * 100).toFixed(1)}%`}</p></> : <p>No classification recorded for this failed assessment.</p>}<p>{a.createdAt ? new Date(a.createdAt).toLocaleString() : "Date not recorded"}</p><p>{a.modelDisplayName ?? (a.modelVersion ? `Model v${a.modelVersion}` : "Model not recorded")}</p></div></div>) : <p>No assessment records.</p>}</section>)}</article> : null}
    </div>
    <style>{`@media print { body * { visibility:hidden !important } .fixed:has(.report-dialog) { position:static !important; inset:auto !important; display:block !important; height:auto !important; overflow:visible !important; padding:0 !important } .report-dialog { visibility:visible !important; position:static !important; display:block !important; width:100% !important; max-width:none !important; max-height:none !important; overflow:visible !important; box-shadow:none !important; border:0 !important; animation:none !important } .report-dialog > div:first-child,.report-dialog > div:last-child { display:none !important } .report-dialog > div:nth-child(2) { display:block !important; overflow:visible !important; max-height:none !important; padding:0 !important } .report-print,.report-print * { visibility:visible !important } .report-print { display:block !important; position:static !important; width:100% !important } .report-print section { break-inside:auto } .report-print img { max-height:5cm; object-fit:contain } }`}</style>
  </Dialog>;
}
