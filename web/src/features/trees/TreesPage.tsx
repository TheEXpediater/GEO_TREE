import { CheckCircle2, Circle, Download, Eye, FileText, Map as MapIcon, Settings, TreePine, Upload } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { useTrees } from "@/api/hooks";
import type { Tree } from "@/api/types";
import { AuthImage } from "@/components/AuthImage";
import { Button } from "@/components/ui/Button";
import { Badge, Card, EmptyState, ErrorState, PageHeader, Skeleton, StatusBadge } from "@/components/ui/Display";
import { SearchInput, Select } from "@/components/ui/Form";
import { OverflowMenu, Pagination, Segmented, Table, Td, Th, type MenuItem } from "@/components/ui/Navigation";
import { ConfirmActionDialog } from "@/components/ui/Overlay";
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
const MAX_CODE_LIST = 8;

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

/** A compact, normal-sized checkbox. Selection never navigates away from the list. */
function SelectBox({ tree, selected, onChange, className = "" }: { tree: Tree; selected: boolean; onChange: (checked: boolean) => void; className?: string }) {
  return (
    <label className={`flex min-h-11 min-w-11 cursor-pointer items-center justify-center ${className}`}>
      <input
        type="checkbox"
        aria-label={`Select ${tree.treeCode}`}
        className="h-4 w-4 cursor-pointer accent-forest"
        checked={selected}
        onClick={(event) => event.stopPropagation()}
        onChange={(event) => onChange(event.target.checked)}
      />
    </label>
  );
}

export function TreesPage() {
  const navigate = useNavigate();
  const toast = useToast();
  const { user } = useAuth();
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [importOpen, setImportOpen] = useState(false);
  const [reportOpen, setReportOpen] = useState(false);
  const [exportOpen, setExportOpen] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState("");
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

  const selectedTrees = (trees.data?.items ?? []).filter((tree) => selectedIds.includes(tree.id));
  const selectedCodes = selectedTrees.map((tree) => tree.treeCode);
  const codeSummary = selectedCodes.length > MAX_CODE_LIST
    ? `${selectedCodes.slice(0, MAX_CODE_LIST).join(", ")} +${selectedCodes.length - MAX_CODE_LIST} more`
    : selectedCodes.join(", ");

  function toggle(tree: Tree, checked: boolean) {
    setSelectedIds((current) => checked ? [...new Set([...current, tree.id])] : current.filter((id) => id !== tree.id));
  }

  /**
   * A click anywhere on ordinary row content toggles selection once. Interactive controls
   * (checkbox, menu trigger, menu items) handle their own click and never toggle by bubbling.
   */
  function toggleFromRow(event: React.MouseEvent, tree: Tree) {
    if (event.defaultPrevented) return;
    const target = event.target as HTMLElement | null;
    if (target?.closest("a, button, input, label, [role='menu']")) return;
    toggle(tree, !selectedIds.includes(tree.id));
  }

  function requestExport() {
    if (!selectedIds.length) {
      toast.error("Select tree records first", "Tick the box next to one or more trees, then choose Export Data again.");
      return;
    }
    setExportError("");
    setExportOpen(true);
  }

  async function runExport() {
    setExporting(true);
    setExportError("");
    try {
      await exportTrees(selectedIds);
      toast.success("Export downloaded", `${selectedIds.length} tree record(s) as an Excel workbook.`);
      setExportOpen(false);
    } catch (error) {
      setExportError((error as Error).message);
    } finally {
      setExporting(false);
    }
  }

  const rowActions = (tree: Tree): MenuItem[] => [
    { label: "View", icon: Eye, onSelect: () => navigate(`/trees/${tree.id}`) },
    { label: "Export Tree Data", icon: Download, onSelect: () => { setSelectedIds([tree.id]); setExportError(""); setExportOpen(true); } },
    { label: "Generate Assessment Report", icon: FileText, onSelect: () => { setSelectedIds([tree.id]); setReportOpen(true); } },
  ];

  const settingsItems: MenuItem[] = [
    { label: selectedIds.length ? `Export Data (${selectedIds.length})` : "Export Data", icon: Download, onSelect: requestExport },
    { label: "Import Data", icon: Upload, onSelect: () => setImportOpen(true) },
    { label: "Generate Report", icon: FileText, onSelect: () => setReportOpen(true) },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Field data"
        title="Tree records"
        description="Trees registered and geotagged with the Android field app. GPS coordinates are field evidence and cannot be edited here. Data packages are assembled online and can be opened offline after download."
        actions={
          <div className="flex items-center gap-2">
            <Button variant="primary" icon={MapIcon} onClick={() => navigate(withQuery("/trees/map", { status: state.status === "active" ? "" : state.status, q: state.q }))}>View Map</Button>
            <OverflowMenu label="Tree data actions" triggerIcon={Settings} items={settingsItems} />
          </div>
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
                    <Th>
                      <input
                        aria-label="Select all trees on this page"
                        type="checkbox"
                        className="h-4 w-4 cursor-pointer accent-forest"
                        checked={trees.data.items.length > 0 && trees.data.items.every((t) => selectedIds.includes(t.id))}
                        onChange={(e) => {
                          const pageIds = trees.data!.items.map((t) => t.id);
                          setSelectedIds(e.target.checked ? Array.from(new Set([...selectedIds, ...pageIds])) : selectedIds.filter((id) => !pageIds.includes(id)));
                        }}
                      />
                    </Th>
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
                    <tr key={tree.id} data-tour-tree-id={tree.id} onClick={(event) => toggleFromRow(event, tree)} className="cursor-pointer transition-colors hover:bg-cream">
                      <Td className="!p-0">
                        <SelectBox tree={tree} selected={selectedIds.includes(tree.id)} onChange={(checked) => toggle(tree, checked)} />
                      </Td>
                      <Td>
                        <div className="flex items-center gap-3">
                          <AuthImage src={tree.imageUrl} alt={`Tree ${tree.treeCode}`} className="h-11 w-11 shrink-0 rounded-lg" />
                          <div className="min-w-0">
                            <span className="font-mono text-[13px] font-semibold text-forest">{tree.treeCode}</span>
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
                      <Td align="right"><OverflowMenu stopPropagation label={`Actions for ${tree.treeCode}`} items={rowActions(tree)} /></Td>
                    </tr>
                  ))}
                </tbody>
              </Table>
            </div>
            <ul className="divide-y divide-line md:hidden">
              {trees.data.items.map((tree) => (
                <li key={tree.id} data-tour-tree-id={tree.id} onClick={(event) => toggleFromRow(event, tree)} className="flex cursor-pointer items-start gap-2 p-4">
                  <SelectBox tree={tree} selected={selectedIds.includes(tree.id)} onChange={(checked) => toggle(tree, checked)} className="-ml-2" />
                  <div className="flex min-w-0 flex-1 items-start gap-3">
                    <AuthImage src={tree.imageUrl} alt={`Tree ${tree.treeCode}`} className="h-14 w-14 shrink-0 rounded-lg" />
                    <div className="min-w-0 flex-1 space-y-1">
                      <span className="font-mono text-[13px] font-semibold text-forest">{tree.treeCode}</span>
                      <AccuracyBadge tree={tree} />
                      <div className="text-[13px]"><LatestAssessment tree={tree} /></div>
                    </div>
                  </div>
                  <OverflowMenu stopPropagation label={`Actions for ${tree.treeCode}`} items={rowActions(tree)} />
                </li>
              ))}
            </ul>
            <div className="border-t border-line px-4 py-3">
              <Pagination page={trees.data.page} pageSize={trees.data.pageSize} total={trees.data.total} loading={trees.isFetching} onPage={(page) => { setSelectedIds([]); update({ page: String(page) }, false); }} onPageSizeChange={(pageSize) => { setSelectedIds([]); update({ pageSize: String(pageSize), page: "1" }, false); }} noun="trees" />
            </div>
          </>
        ) : null}
      </Card>

      <ConfirmActionDialog
        open={exportOpen}
        onCancel={() => { if (!exporting) { setExportOpen(false); setExportError(""); } }}
        onConfirm={() => void runExport()}
        busy={exporting}
        error={exportError}
        title="Export Data"
        description="Creates a downloadable workbook from the selected tree records."
        confirmLabel="Confirm Export"
        summary={[
          { label: "Selected trees", value: `${selectedIds.length}` },
          { label: "Tree codes", value: codeSummary || "None" },
          { label: "Includes", value: "Tree records, coordinates, assessment history, related activity log entries, tag references" },
          { label: "Format", value: "Excel workbook (.xlsx)" },
          { label: "Images", value: "Not included — image references only" },
        ]}
        warning="The workbook is a copy of the selected records. It does not change any tree."
      >
        <p>Only the selected trees are exported. Choose Cancel to keep the current records untouched.</p>
      </ConfirmActionDialog>

      <ImportDialog open={importOpen} onClose={() => setImportOpen(false)} superAdmin={superAdmin} onComplete={() => { setSelectedIds([]); void trees.refetch(); }} />
      <ReportDialog open={reportOpen} onClose={() => setReportOpen(false)} ids={selectedIds} />
    </div>
  );
}
