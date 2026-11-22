import { BrainCircuit } from "lucide-react";
import { useMemo, useState } from "react";

import { useAllModelVersions, useLocalModelVersions } from "@/api/hooks";
import { Card, CardHeader, EmptyState, ErrorState, Spinner } from "@/components/ui/Display";
import { Pagination, Table, Td, Th } from "@/components/ui/Navigation";
import { formatDateTime } from "@/lib/format";

type ModelHistoryItem = { key: string; version: number; createdAt: string; architecture: string; labels: string; registry: string };

export function sortModelHistory<T extends { createdAt: string }>(items: T[], direction: "newest" | "oldest"): T[] {
  return [...items].sort((a, b) => {
    const delta = Date.parse(a.createdAt) - Date.parse(b.createdAt);
    return direction === "newest" ? -delta : delta;
  });
}

export function ModelTab() {
  const versions = useAllModelVersions();
  const localVersions = useLocalModelVersions();
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);
  const [sort, setSort] = useState<"newest" | "oldest">("newest");
  const items = useMemo<ModelHistoryItem[]>(() => {
    const byVersion = new Map<number, ModelHistoryItem>();
    for (const item of versions.data?.items ?? []) byVersion.set(item.modelVersion, {
      key: `model-${item.modelVersion}`, version: item.modelVersion, createdAt: item.trainedAt,
      architecture: item.modelDisplayName || item.model, labels: item.classes.map((entry) => entry.name).join(", "), registry: "Classifier",
    });
    for (const item of localVersions.data?.items ?? []) if (!byVersion.has(item.version)) byVersion.set(item.version, {
      key: `model-${item.version}`, version: item.version, createdAt: item.createdAt,
      architecture: item.manifest.modelDisplayName ?? item.manifest.architecture ?? "Registered model",
      labels: item.manifest.classOrder?.join(", ") ?? "", registry: "Local training",
    });
    return [...byVersion.values()];
  }, [versions.data, localVersions.data]);
  const sortedItems = useMemo(() => sortModelHistory(items, sort), [items, sort]);

  if (versions.isLoading || localVersions.isLoading) return <div className="flex min-h-56 items-center justify-center rounded-xl border border-line bg-surface" role="status"><Spinner label="Loading APK settings..." /></div>;
  if (versions.error) return <ErrorState error={versions.error} onRetry={() => versions.refetch()} />;
  if (localVersions.error) return <ErrorState error={localVersions.error} onRetry={() => localVersions.refetch()} />;

  const pageItems = sortedItems.slice((page - 1) * pageSize, page * pageSize);
  return (
    <Card>
      <CardHeader icon={BrainCircuit} title="Registered model versions" description="Version history from the model registry." />
      {sortedItems.length === 0 ? (
        <EmptyState className="m-4" title="No model versions recorded" description="Versions appear here after a training run is registered." />
      ) : (
        <>
          <div className="px-5 pb-3">
            <label className="inline-flex items-center gap-2 text-sm text-ink-muted">
              <span>Sort model versions</span>
              <select aria-label="Sort model versions" value={sort} onChange={(event) => { setSort(event.target.value as "newest" | "oldest"); setPage(1); }} className="h-9 rounded-md border border-line-strong bg-surface px-2 text-ink">
                <option value="newest">Newest first</option>
                <option value="oldest">Oldest first</option>
              </select>
            </label>
          </div>
          <Table label="Registered model versions">
            <thead><tr><Th>Version</Th><Th>Registry</Th><Th>Created</Th><Th>Architecture</Th><Th>Class labels</Th></tr></thead>
            <tbody>
              {pageItems.map((item) => (
                <tr key={item.key}>
                  <Td className="num whitespace-nowrap font-mono font-semibold">v{item.version}</Td>
                  <Td>{item.registry}</Td>
                  <Td className="whitespace-nowrap">{formatDateTime(item.createdAt)}</Td>
                  <Td>{item.architecture}</Td>
                  <Td className="min-w-56 text-ink-muted">{item.labels || "—"}</Td>
                </tr>
              ))}
            </tbody>
          </Table>
          <div className="px-5 py-3">
            <Pagination page={page} pageSize={pageSize} total={sortedItems.length} onPage={setPage}
              onPageSizeChange={(size) => { setPage(1); setPageSize(size); }} noun="versions" />
          </div>
        </>
      )}
    </Card>
  );
}
