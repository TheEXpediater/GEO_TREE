import { CheckCircle2, Circle, Download, FileText, Map as MapIcon, TreePine, Upload } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { useTrees } from "@/api/hooks";
import type { Tree } from "@/api/types";
import { AuthImage } from "@/components/AuthImage";
import { Button } from "@/components/ui/Button";
import { Badge, Card, EmptyState, ErrorState, PageHeader, Skeleton, StatusBadge } from "@/components/ui/Display";
import { SearchInput, Select } from "@/components/ui/Form";
import { OverflowMenu, Pagination, Segmented, Table, Td, Th } from "@/components/ui/Navigation";
import { ImportDialog } from "@/features/offline-data-transfer/ImportDialog";
import { exportTrees } from "@/features/offline-data-transfer/api";
import { ReportDialog } from "@/features/assessment-reports/ReportDialog";
import { useToast } from "@/components/ui/Toast";
import { useAuth, isSuperAdminRole } from "@/auth/AuthContext";
import { useSearchBox, useUrlState } from "@/lib/hooks";
import { formatCoordinate, formatDate, formatMeters, formatPercent } from "@/lib/format";


/** Path plus only the non-empty parameters (no trailing "?"). */
export function withQuery(path: string, params: Record<string, string>): string {
  const query = new URLSearchParams(Object.entries(params).filter(([, v]) => v)).toString();
  return query ? `${path}?${query}` : path;
}

const ACCURACY_LABELS = { GOOD: "Good", ACCEPTABLE: "Acceptable", LOW: "Low" };

export function AccuracyBadge({ tree }: { tree: Pick<Tree, "accuracyLevel" | "accuracyMeters"> }) {
  return <StatusBadge status={tree.accuracyLevel} label={`${ACCURACY_LABELS[tree.accuracyLevel]} · ${formatMeters(tree.accuracyMeters)}`} />;
}

function Completeness({ tree }: { tree: Tree }) {
  const checks: Array<[string, boolean]> = [
    ["Photo", tree.completeness.photo],
    ["GPS ≤ 10 m", tree.completeness.accuracy],
    ["Details", tree.completeness.descriptive],
  ];
  return (
    <span className="flex items-center gap-1" aria-label={`Completeness: ${checks.filter(([, ok]) => ok).map(([l]) => l).join(", ") || "none"}`}>
      {checks.map(([label, ok]) =>
        ok ? <CheckCircle2 key={label} className="h-4 w-4 text-tamarind" aria-hidden /> : <Circle key={label} className="h-4 w-4 text-line-strong" aria-hidden />,
      )}
    </span>
  );
}

function LatestAssessment({ tree }: { tree: Tree }) {
  const latest = tree.latestAssessment;
  if (!latest) return <span className="text-ink-faint">No scans</span>;
  return (
    <span className="flex flex-col">
      <span className="text-ink">
        {latest.className ?? "Failed attempt"}
        {latest.confidence !== null ? <span className="num ml-1 text-ink-muted">{formatPercent(latest.confidence, 0)}</span> : null}
      </span>
      <span className="text-xs text-ink-faint">{tree.assessmentCount} scan{tree.assessmentCount === 1 ? "" : "s"} · {formatDate(latest.createdAt)}</span>
    </span>
  );
}

export function TreesPage() {
  const navigate = useNavigate();
  const toast = useToast();
  const { user } = useAuth();
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [importOpen, setImportOpen] = useState(false);
  const [reportOpen, setReportOpen] = useState(false);
  const superAdmin = isSuperAdminRole(user?.role);
  const [state, update] = useUrlState({ q: "", status: "active", photo: "", sort: "-createdAt", page: "1", pageSize: "10" });
  const [search, setSearch] = useSearchBox(state.q, (q) => { setSelectedIds([]); update({ q }); });
  const trees = useTrees({
    q: state.q,
    status: state.status,
    hasImage: state.photo === "" ? undefined : state.photo === "yes",
    sort: state.sort,
    page: Number(state.page),
    pageSize: Number(state.pageSize),
  });
  async function exportSelection(ids: string[]) { try { await exportTrees(ids); toast.success("Tree data export started", `${ids.length} tree record(s)`); } catch (error) { toast.error("Export failed", (error as Error).message); } }
  function actionsFor(tree: Tree) { return [
    { label: "Export Tree Data", icon: Download, onSelect: () => void exportSelection([tree.id]) },
    { label: "Generate Assessment Report", icon: FileText, onSelect: () => { setSelectedIds([tree.id]); setReportOpen(true); } },
  ]; }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Field data"
        title="Tree records"
        description="Trees registered and geotagged with the Android field app. GPS coordinates are field evidence and cannot be edited here. Data packages are assembled online and can be opened offline after download."
        actions={
          <div className="flex gap-2"><Button variant="secondary" icon={Download} disabled={!selectedIds.length} aria-label="Export selected tree records" onClick={() => void exportSelection(selectedIds)}>Export Data{selectedIds.length ? ` (${selectedIds.length})` : ""}</Button><Button variant="secondary" icon={Upload} onClick={() => setImportOpen(true)}>Import Data</Button><Button variant="primary" icon={MapIcon} onClick={() => navigate(withQuery("/trees/map", { status: state.status === "active" ? "" : state.status, q: state.q }))}>View Map</Button></div>
        }
      />
      <Card data-tour="tree-records">
        <div className="flex flex-col gap-3 border-b border-line p-4 lg:flex-row lg:items-center">
          <SearchInput className="lg:w-72" label="Search by Tree Code" placeholder="Search Tree Code…" value={search} onChange={setSearch} />
          <Segmented
            label="Record status"
            value={state.status as "active" | "archived" | "all"}
            onChange={(status) => { setSelectedIds([]); update({ status }); }}
            options={[{ id: "active", label: "Active" }, { id: "archived", label: "Archived" }, { id: "all", label: "All" }]}
          />
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:ml-auto lg:flex">
            <Select aria-label="Filter by photo" value={state.photo} onChange={(e) => { setSelectedIds([]); update({ photo: e.target.value }); }} className="lg:w-40">
              <option value="">Any photo</option>
              <option value="yes">With photo</option>
              <option value="no">Without photo</option>
            </Select>
            <Select aria-label="Sort" value={state.sort} onChange={(e) => { setSelectedIds([]); update({ sort: e.target.value }); }} className="col-span-2 sm:col-span-1 lg:w-44">
              <option value="-createdAt">Newest first</option>
              <option value="createdAt">Oldest first</option>
              <option value="-updatedAt">Recently updated</option>
              <option value="treeCode">Tree Code A–Z</option>
              <option value="-treeCode">Tree Code Z–A</option>
            </Select>
          </div>
        </div>
        {selectedIds.length ? <div className="flex flex-wrap items-center gap-2 border-b border-line bg-cream px-4 py-3"><strong>{selectedIds.length} selected on this page</strong><Button size="sm" icon={Download} onClick={() => void exportSelection(selectedIds)}>Export selected data</Button><Button size="sm" icon={FileText} onClick={() => setReportOpen(true)}>Assessment report</Button><Button size="sm" variant="ghost" onClick={() => setSelectedIds([])}>Clear selection</Button></div> : null}

        {trees.isLoading ? (
          <div className="space-y-3 p-4" aria-busy="true" aria-label="Loading trees">
            {Array.from({ length: 6 }, (_, i) => <Skeleton key={i} className="h-14 w-full" />)}
          </div>
        ) : trees.error ? (
          <ErrorState className="m-4" error={trees.error} onRetry={() => trees.refetch()} />
        ) : trees.data && trees.data.items.length === 0 ? (
          <EmptyState
            className="m-4"
            icon={TreePine}
            title={state.q || state.photo ? "No trees match these filters" : state.status === "archived" ? "No archived trees" : "No trees registered yet"}
            description={state.q || state.photo ? "Clear a filter or search for another Tree Code." : "Trees appear here after the field app syncs them to the server."}
          />
        ) : trees.data ? (
          <>
            <div className="hidden md:block">
              <Table label="Tree records">
                <thead>
                  <tr>
                    <Th><input aria-label="Select all trees on this page" type="checkbox" checked={trees.data.items.length > 0 && trees.data.items.every(t => selectedIds.includes(t.id))} onChange={e => { const pageIds = trees.data!.items.map(t => t.id); setSelectedIds(e.target.checked ? Array.from(new Set([...selectedIds, ...pageIds])) : selectedIds.filter(id => !pageIds.includes(id))); }} /></Th>
                    <Th>Tree</Th>
                    <Th>Location</Th>
                    <Th>GPS accuracy</Th>
                    <Th>Leaf condition</Th>
                    <Th>Complete</Th>
                    <Th>Registered</Th>
                    <Th><span className="sr-only">Actions</span></Th>
                  </tr>
                </thead>
                <tbody className={trees.isFetching ? "opacity-70 transition-opacity" : undefined}>
                  {trees.data.items.map((tree) => (
                    <tr key={tree.id} className="cursor-pointer transition-colors hover:bg-cream" onClick={(event) => { if ((event.target as HTMLElement).closest("button,a,input,label,[role=menu]")) return; navigate(`/trees/${tree.id}`); }}>
                      <Td className="!p-0" onClick={e => e.stopPropagation()}><label className="flex min-h-12 min-w-12 cursor-pointer items-center justify-center p-3"><input aria-label={`Select ${tree.treeCode}`} type="checkbox" className="h-5 w-5" checked={selectedIds.includes(tree.id)} onChange={e => setSelectedIds(current => e.target.checked ? [...new Set([...current, tree.id])] : current.filter(id => id !== tree.id))} /></label></Td>
                      <Td>
                        <div className="flex items-center gap-3">
                          <AuthImage src={tree.imageUrl} alt={`Tree ${tree.treeCode}`} className="h-11 w-11 shrink-0 rounded-lg" />
                          <div className="min-w-0">
                            <Link to={`/trees/${tree.id}`} onClick={(e) => e.stopPropagation()} className="font-mono text-[13px] font-semibold text-forest hover:underline">
                              {tree.treeCode}
                            </Link>
                            <div className="mt-1 flex flex-wrap gap-1">
                              {tree.archived ? <Badge tone="neutral">Archived</Badge> : null}
                            </div>
                          </div>
                        </div>
                      </Td>
                      <Td className="num font-mono text-[13px] text-ink-muted">
                        {formatCoordinate(tree.latitude)}
                        <br />
                        {formatCoordinate(tree.longitude)}
                      </Td>
                      <Td><AccuracyBadge tree={tree} /></Td>
                      <Td className="text-[13px]"><LatestAssessment tree={tree} /></Td>
                      <Td><Completeness tree={tree} /></Td>
                      <Td className="whitespace-nowrap text-[13px] text-ink-muted">{formatDate(tree.createdAt)}</Td>
                      <Td align="right"><OverflowMenu stopPropagation label={`Actions for ${tree.treeCode}`} items={actionsFor(tree)} /></Td>
                    </tr>
                  ))}
                </tbody>
              </Table>
            </div>
            <ul className="divide-y divide-line md:hidden">
              {trees.data.items.map((tree) => (
                <li key={tree.id}>
                  <div className="flex items-start gap-3 p-4">
                    <label className="flex min-h-12 min-w-12 cursor-pointer items-center justify-center" onClick={e => e.stopPropagation()}><input type="checkbox" className="h-5 w-5" aria-label={`Select ${tree.treeCode}`} checked={selectedIds.includes(tree.id)} onChange={e => setSelectedIds(current => e.target.checked ? [...new Set([...current, tree.id])] : current.filter(id => id !== tree.id))} /></label>
                    <Link to={`/trees/${tree.id}`} className="flex min-w-0 flex-1 gap-3 transition-colors hover:bg-cream">
                      <AuthImage src={tree.imageUrl} alt={`Tree ${tree.treeCode}`} className="h-16 w-16 shrink-0 rounded-lg" />
                      <div className="min-w-0 flex-1 space-y-1"><span className="font-mono text-[13px] font-semibold text-forest">{tree.treeCode}</span><AccuracyBadge tree={tree} /><div className="text-[13px]"><LatestAssessment tree={tree} /></div></div>
                    </Link>
                    <OverflowMenu label={`Actions for ${tree.treeCode}`} items={actionsFor(tree)} />
                  </div>
                </li>
              ))}
            </ul>
            <div className="border-t border-line px-4 py-3">
              <Pagination page={trees.data.page} pageSize={trees.data.pageSize} total={trees.data.total} loading={trees.isFetching} onPage={(page) => { setSelectedIds([]); update({ page: String(page) }, false); }} onPageSizeChange={(pageSize) => { setSelectedIds([]); update({ pageSize: String(pageSize), page: "1" }, false); }} noun="trees" />
            </div>
          </>
        ) : null}
      </Card>
      <ImportDialog open={importOpen} onClose={() => setImportOpen(false)} superAdmin={superAdmin} onComplete={() => { setSelectedIds([]); void trees.refetch(); }} />
      <ReportDialog open={reportOpen} onClose={() => setReportOpen(false)} ids={selectedIds} />
    </div>
  );
}
