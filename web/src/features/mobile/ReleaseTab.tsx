import { Archive, Download, Eye, PackageCheck, Smartphone } from "lucide-react";
import { useState, type ReactNode } from "react";

import { downloadProtectedFile } from "@/api/client";
import { useLocalModelVersions, useLocalReleases } from "@/api/hooks";
import type { LocalModelVersion, LocalRelease } from "@/api/hooks";
import { Button } from "@/components/ui/Button";
import { Card, CardHeader, EmptyState, ErrorState, Spinner, StatusBadge, errorMessage } from "@/components/ui/Display";
import { OverflowMenu, Pagination, Table, Td, Th } from "@/components/ui/Navigation";
import { Dialog } from "@/components/ui/Overlay";
import { useToast } from "@/components/ui/Toast";
import { formatBytes, formatDateTime } from "@/lib/format";

function isPublished(release: LocalRelease): boolean {
  return release.status === "READY"
    && release.modelApprovalStatus !== "NOT_APPROVED_CANDIDATE"
    && release.releaseStatus !== "EXPERIMENTAL";
}

/**
 * The current published release: the newest published build. Unapproved candidates are excluded by
 * `isPublished`, and the verified baseline only stands in while it is the newest published build,
 * so a newer approved model release is not hidden behind the baseline record.
 */
function publishedRelease(releases: LocalRelease[]): LocalRelease | null {
  const published = releases.filter(isPublished);
  if (!published.length) return null;
  return [...published].sort((a, b) => Date.parse(b.createdAt) - Date.parse(a.createdAt))[0] ?? null;
}

function architectureOf(release: LocalRelease, models: LocalModelVersion[]): string {
  if (release.modelArchitecture) return release.modelArchitecture;
  const model = models.find((item) => item.version === release.modelVersion);
  return model?.manifest.modelDisplayName ?? model?.manifest.architecture ?? "—";
}

function value(text: string | number | null | undefined): ReactNode {
  if (text === null || text === undefined || text === "") return "—";
  return text;
}

function ReleaseDetailsDialog({ release, models, onClose }: { release: LocalRelease | null; models: LocalModelVersion[]; onClose: () => void }) {
  return (
    <Dialog
      open={Boolean(release)}
      onClose={onClose}
      size="lg"
      title="Release details"
      description={release ? `Model v${release.modelVersion}` : undefined}
      footer={<Button onClick={onClose}>Close</Button>}
    >
      {release ? (
        <dl className="divide-y divide-line">
          <div className="grid gap-1 py-2.5 sm:grid-cols-[11rem_minmax(0,1fr)] sm:gap-4">
            <dt className="text-[13px] text-ink-muted">App version</dt>
            <dd className="min-w-0 break-words font-mono text-[13px]">{value(release.appVersion)}</dd>
          </div>
          <div className="grid gap-1 py-2.5 sm:grid-cols-[11rem_minmax(0,1fr)] sm:gap-4">
            <dt className="text-[13px] text-ink-muted">Bundled model</dt>
            <dd className="min-w-0 text-sm">{release.modelVersion ? `v${release.modelVersion}` : "—"}</dd>
          </div>
          <div className="grid gap-1 py-2.5 sm:grid-cols-[11rem_minmax(0,1fr)] sm:gap-4">
            <dt className="text-[13px] text-ink-muted">Architecture</dt>
            <dd className="min-w-0 text-sm">{architectureOf(release, models)}</dd>
          </div>
          <div className="grid gap-1 py-2.5 sm:grid-cols-[11rem_minmax(0,1fr)] sm:gap-4">
            <dt className="text-[13px] text-ink-muted">Build status</dt>
            <dd><StatusBadge status={release.status} /></dd>
          </div>
          <div className="grid gap-1 py-2.5 sm:grid-cols-[11rem_minmax(0,1fr)] sm:gap-4">
            <dt className="text-[13px] text-ink-muted">APK size</dt>
            <dd className="min-w-0 text-sm">{formatBytes(release.apkSize)}</dd>
          </div>
          <div className="grid gap-1 py-2.5 sm:grid-cols-[11rem_minmax(0,1fr)] sm:gap-4">
            <dt className="text-[13px] text-ink-muted">Release date</dt>
            <dd className="min-w-0 text-sm">{formatDateTime(release.createdAt)}</dd>
          </div>
          <div className="grid gap-1 py-2.5 sm:grid-cols-[11rem_minmax(0,1fr)] sm:gap-4">
            <dt className="text-[13px] text-ink-muted">Package name</dt>
            <dd className="min-w-0 break-words text-sm">{value(release.packageName)}</dd>
          </div>
          <div className="grid gap-1 py-2.5 sm:grid-cols-[11rem_minmax(0,1fr)] sm:gap-4">
            <dt className="text-[13px] text-ink-muted">Version code</dt>
            <dd className="min-w-0 num text-sm">{value(release.versionCode)}</dd>
          </div>
          <div className="grid gap-1 py-2.5 sm:grid-cols-[11rem_minmax(0,1fr)] sm:gap-4">
            <dt className="text-[13px] text-ink-muted">Checksum</dt>
            <dd className="min-w-0 break-all font-mono text-[12px]">{value(release.apkSha256)}</dd>
          </div>
          <div className="grid gap-1 py-2.5 sm:grid-cols-[11rem_minmax(0,1fr)] sm:gap-4">
            <dt className="text-[13px] text-ink-muted">Signing identity</dt>
            <dd className="min-w-0 break-all font-mono text-[12px]">{value(release.signerSha256)}</dd>
          </div>
        </dl>
      ) : null}
    </Dialog>
  );
}

export function ReleaseTab() {
  const models = useLocalModelVersions();
  const releases = useLocalReleases();
  const toast = useToast();
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [details, setDetails] = useState<LocalRelease | null>(null);

  const releaseRows = releases.data?.items ?? [];
  const modelRows = models.data?.items ?? [];
  const latest = publishedRelease(releaseRows);
  const previous = releaseRows.filter((release) => release.id !== latest?.id);

  async function downloadRelease(release: LocalRelease, archive: boolean) {
    const suffix = archive ? "zip" : "apk";
    try {
      await downloadProtectedFile(
        `/api/v1/local-model-console/releases/${release.id}/${archive ? "download-zip" : "download"}`,
        `GEO-Tree-${release.appVersion}-model-v${release.modelVersion}.${suffix}`,
      );
      toast.success(`${archive ? "ZIP archive" : "APK"} download started`);
    } catch (error) {
      toast.error(`Couldn't download ${archive ? "ZIP archive" : "APK"}`, errorMessage(error));
    }
  }

  function rowActions(release: LocalRelease) {
    return [
      { label: "Download APK", icon: Download, onSelect: () => void downloadRelease(release, false) },
      ...(release.zipSha256 ? [{ label: "Download ZIP", icon: Archive, onSelect: () => void downloadRelease(release, true) }] : []),
      { label: "More Details", icon: Eye, onSelect: () => setDetails(release) },
    ];
  }

  if (models.isLoading || releases.isLoading) {
    return (
      <div className="flex min-h-72 flex-col items-center justify-center gap-3 rounded-xl border border-line bg-surface" role="status">
        <Spinner label={models.isLoading ? "Loading release information..." : "Loading releases..."} />
      </div>
    );
  }
  if (releases.error) return <ErrorState error={releases.error} onRetry={() => releases.refetch()} />;

  const pages = Math.max(1, Math.ceil(previous.length / pageSize));
  const currentPage = Math.min(page, pages);
  const pageItems = previous.slice((currentPage - 1) * pageSize, currentPage * pageSize);

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader
          icon={Smartphone}
          title="Latest Release"
          description="The currently published GEO Tree release. Release creation and build controls are not available here."
        />
        {latest ? (
          <>
            <Table label="Latest release">
              <thead>
                <tr>
                  <Th>Model</Th>
                  <Th>APK Size</Th>
                  <Th>Bundled Model</Th>
                  <Th>Architecture</Th>
                  <Th>Status</Th>
                  <Th align="right"><span className="sr-only">Actions</span></Th>
                </tr>
              </thead>
              <tbody>
                <tr className="hover:bg-cream">
                  <Td className="whitespace-nowrap font-semibold">Model v{latest.modelVersion}</Td>
                  <Td className="num whitespace-nowrap">{formatBytes(latest.apkSize)}</Td>
                  <Td className="whitespace-nowrap">{latest.modelVersion ? `v${latest.modelVersion}` : "—"}</Td>
                  <Td>{architectureOf(latest, modelRows)}</Td>
                  <Td><StatusBadge status={latest.status} /></Td>
                  <Td align="right">
                    <OverflowMenu label={`Actions for model v${latest.modelVersion}`} items={rowActions(latest)} />
                  </Td>
                </tr>
              </tbody>
            </Table>
            <p className="border-t border-line px-4 py-3 text-xs text-ink-muted">
              Published {formatDateTime(latest.createdAt)} · {latest.packageName ?? "—"} · version code {latest.versionCode ?? "—"}
            </p>
          </>
        ) : (
          <div className="p-5">
            <EmptyState
              icon={PackageCheck}
              title="No published release yet"
              description="The verified release will appear here once it is registered. Unapproved candidates are never shown as the latest release."
            />
          </div>
        )}
      </Card>

      <Card>
        <CardHeader icon={Archive} title="Previous Releases" description="Earlier release artifacts remain available for rollback." />
        {previous.length === 0 ? (
          <EmptyState className="m-4" icon={PackageCheck} title="No earlier releases" description="Former releases appear here and stay downloadable." />
        ) : (
          <>
            <Table label="Previous releases">
              <thead>
                <tr>
                  <Th>Model</Th>
                  <Th>APK Size</Th>
                  <Th>Bundled Model</Th>
                  <Th>Architecture</Th>
                  <Th>Status</Th>
                  <Th align="right"><span className="sr-only">Actions</span></Th>
                </tr>
              </thead>
              <tbody>
                {pageItems.map((release) => (
                  <tr key={release.id} className="hover:bg-cream">
                    <Td className="whitespace-nowrap font-semibold">Model v{release.modelVersion}</Td>
                    <Td className="num whitespace-nowrap">{formatBytes(release.apkSize)}</Td>
                    <Td className="whitespace-nowrap">{release.modelVersion ? `v${release.modelVersion}` : "—"}</Td>
                    <Td>{architectureOf(release, modelRows)}</Td>
                    <Td><StatusBadge status={release.status} /></Td>
                    <Td align="right">
                      <OverflowMenu label={`Actions for model v${release.modelVersion}`} items={rowActions(release)} />
                    </Td>
                  </tr>
                ))}
              </tbody>
            </Table>
            <div className="border-t border-line px-4 py-3">
              <Pagination
                page={currentPage}
                pageSize={pageSize}
                total={previous.length}
                onPage={setPage}
                onPageSizeChange={(size) => { setPage(1); setPageSize(size); }}
                noun="releases"
              />
            </div>
          </>
        )}
      </Card>

      <ReleaseDetailsDialog release={details} models={modelRows} onClose={() => setDetails(null)} />
    </div>
  );
}
