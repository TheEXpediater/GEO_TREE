import { BrainCircuit } from "lucide-react";
import { useMemo, useState } from "react";

import { useAllModelVersions, useLocalModelVersions, useLocalReleases } from "@/api/hooks";
import type { LocalModelVersion, LocalRelease } from "@/api/hooks";
import { Card, CardHeader, EmptyState, ErrorState, Spinner, StatusBadge } from "@/components/ui/Display";
import { Pagination, Table, Td, Th } from "@/components/ui/Navigation";
import { formatBytes } from "@/lib/format";

/** Kept for the table regression test; the compact table is always newest-first. */
export function sortModelHistory<T extends { createdAt: string }>(items: T[], direction: "newest" | "oldest"): T[] {
  return [...items].sort((a, b) => {
    const delta = Date.parse(a.createdAt) - Date.parse(b.createdAt);
    return direction === "newest" ? -delta : delta;
  });
}

interface ModelRow {
  version: number;
  architecture: string;
  apkSize: number | null;
  bundledVersion: number | null;
  status: string;
  createdAt: string;
}

function architectureOf(model: LocalModelVersion): string {
  return model.manifest.modelDisplayName ?? model.manifest.architecture ?? "";
}

function newestRelease(releases: LocalRelease[], version: number): LocalRelease | undefined {
  return releases
    .filter((release) => release.modelVersion === version)
    .sort((a, b) => Date.parse(b.createdAt) - Date.parse(a.createdAt))[0];
}

export function ModelTab() {
  const versions = useAllModelVersions();
  const localVersions = useLocalModelVersions();
  const releases = useLocalReleases();
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);

  const rows = useMemo<ModelRow[]>(() => {
    const localByVersion = new Map<number, LocalModelVersion>();
    for (const item of localVersions.data?.items ?? []) localByVersion.set(item.version, item);
    const releaseRows = releases.data?.items ?? [];
    const bundled = localVersions.data?.bundledAndroidModel?.version ?? null;
    const versionsSeen = new Set<number>();

    const merged: ModelRow[] = [];
    for (const item of versions.data?.items ?? []) {
      versionsSeen.add(item.modelVersion);
      const local = localByVersion.get(item.modelVersion);
      const release = newestRelease(releaseRows, item.modelVersion);
      merged.push({
        version: item.modelVersion,
        architecture: local ? architectureOf(local) || item.modelDisplayName : item.modelDisplayName,
        apkSize: release?.apkSize ?? null,
        bundledVersion: release ? release.modelVersion : bundleFor(item.modelVersion, bundled),
        status: release?.status ?? (item.active ? "READY" : item.status ?? "—"),
        createdAt: item.trainedAt,
      });
    }
    for (const local of localVersions.data?.items ?? []) {
      if (versionsSeen.has(local.version)) continue;
      const release = newestRelease(releaseRows, local.version);
      merged.push({
        version: local.version,
        architecture: architectureOf(local),
        apkSize: release?.apkSize ?? null,
        bundledVersion: release ? release.modelVersion : bundleFor(local.version, bundled),
        status: release?.status ?? local.status,
        createdAt: local.createdAt,
      });
    }
    return merged.sort((a, b) => b.version - a.version);
  }, [versions.data, localVersions.data, releases.data]);

  if (versions.isLoading || localVersions.isLoading || releases.isLoading) {
    return <div className="flex min-h-56 items-center justify-center rounded-xl border border-line bg-surface" role="status"><Spinner label="Loading model versions..." /></div>;
  }
  if (versions.error) return <ErrorState error={versions.error} onRetry={() => versions.refetch()} />;
  if (localVersions.error) return <ErrorState error={localVersions.error} onRetry={() => localVersions.refetch()} />;
  if (releases.error) return <ErrorState error={releases.error} onRetry={() => releases.refetch()} />;

  const pageItems = rows.slice((page - 1) * pageSize, page * pageSize);
  const bundledVersion = localVersions.data?.bundledAndroidModel?.version ?? null;
  const newestVersion = rows[0]?.version ?? null;
  return (
    <Card>
      <CardHeader icon={BrainCircuit} title="Model versions" description="Read-only version history for the finalized classifier."
        action={<span className="text-2xs font-semibold uppercase tracking-wider text-ink-faint">{bundledVersion ? `Android APK model v${bundledVersion}` : "Android APK model unknown"}</span>} />
      <p className="border-b border-line px-5 py-3 text-[13px] text-ink-muted">
        Bundled Model is the version baked into the Android APK assets. Status is the release or approval state of that version — it is not the model used for Web inference.
        {bundledVersion === null && newestVersion !== null ? ` The newest recorded version is v${newestVersion}, but no bundled Android model was detected.` : ""}
      </p>
      {rows.length === 0 ? (
        <EmptyState className="m-4" title="No model versions recorded" description="Versions appear here after a training run is registered." />
      ) : (
        <>
          <Table label="Model versions">
            <thead>
              <tr><Th>Model</Th><Th>APK Size</Th><Th>Bundled Model</Th><Th>Architecture</Th><Th>Status</Th></tr>
            </thead>
            <tbody>
              {pageItems.map((row) => (
                <tr key={row.version}>
                  <Td className="whitespace-nowrap font-semibold">Model v{row.version}</Td>
                  <Td className="num whitespace-nowrap">{row.apkSize === null ? "—" : formatBytes(row.apkSize)}</Td>
                  <Td className="whitespace-nowrap">{row.bundledVersion === null ? "—" : `v${row.bundledVersion}`}</Td>
                  <Td>{row.architecture || "—"}</Td>
                  <Td><StatusBadge status={row.status} /></Td>
                </tr>
              ))}
            </tbody>
          </Table>
          <div className="px-5 py-3">
            <Pagination page={page} pageSize={pageSize} total={rows.length} onPage={setPage}
              onPageSizeChange={(size) => { setPage(1); setPageSize(size); }} noun="versions" />
          </div>
        </>
      )}
    </Card>
  );
}

function bundleFor(version: number, bundled: number | null): number | null {
  return bundled === version ? version : null;
}
