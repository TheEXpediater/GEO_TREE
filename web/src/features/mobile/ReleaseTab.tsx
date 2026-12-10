import { Archive, Download, PackageCheck, Smartphone } from "lucide-react";

import { downloadProtectedFile } from "@/api/client";
import { useLocalModelVersions, useLocalReleases } from "@/api/hooks";
import type { LocalModelVersion, LocalRelease } from "@/api/hooks";
import { Button } from "@/components/ui/Button";
import { Card, CardHeader, DataItem, EmptyState, ErrorState, Spinner, errorMessage } from "@/components/ui/Display";
import { useToast } from "@/components/ui/Toast";
import { formatBytes, formatDateTime } from "@/lib/format";

function architecture(model: LocalModelVersion) {
  return model.manifest.modelDisplayName ?? model.manifest.architecture ?? "Registered model";
}

export function ReleaseTab() {
  const models = useLocalModelVersions();
  const releases = useLocalReleases();
  const toast = useToast();
  const releaseRows = releases.data?.items ?? [];
  const baselineRelease = releaseRows.find((release) => release.releaseType === "BASELINE") ?? null;
  const androidRelease = releaseRows.find((release) => release.releaseType !== "BASELINE") ?? baselineRelease ?? releaseRows[0] ?? null;
  const releaseModel = models.data?.items.find((model) => model.version === androidRelease?.modelVersion);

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

  if (models.isLoading || releases.isLoading) return <div className="flex min-h-72 flex-col items-center justify-center gap-3 rounded-xl border border-line bg-surface" role="status"><Spinner label={models.isLoading ? "Loading APK settings..." : "Loading release information..."} /></div>;
  if (releases.error) return <ErrorState error={releases.error} onRetry={() => releases.refetch()} />;

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader icon={Smartphone} title="APK releases" description="Download the published GEO Tree APK and ZIP packages. Release creation and build controls are not available here." />
        {androidRelease ? (
          <div className="grid gap-4 p-5 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-center">
            <div>
              <p className="font-semibold text-ink">{androidRelease.releaseType === "BASELINE" ? "Baseline release" : "Latest release"}</p>
              <p className="mt-1 text-sm text-ink-muted">Model v{androidRelease.modelVersion} · {androidRelease.packageName} · version code {androidRelease.versionCode}</p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button variant="primary" icon={Download} onClick={() => void downloadRelease(androidRelease, false)}>Download APK</Button>
              {androidRelease.zipSha256 ? <Button variant="secondary" icon={Archive} onClick={() => void downloadRelease(androidRelease, true)}>Download ZIP</Button> : null}
            </div>
            <dl className="grid gap-4 sm:col-span-2 sm:grid-cols-2 lg:grid-cols-4">
              <DataItem label="App version">{androidRelease.appVersion}</DataItem>
              <DataItem label="Bundled model">v{androidRelease.modelVersion}</DataItem>
              <DataItem label="Architecture">{releaseModel ? architecture(releaseModel) : "Architecture not recorded"}</DataItem>
              <DataItem label="Build status">{androidRelease.status}</DataItem>
              <DataItem label="APK size">{formatBytes(androidRelease.apkSize)}</DataItem>
              <DataItem label="Release date">{formatDateTime(androidRelease.createdAt)}</DataItem>
              <DataItem label="Checksum" mono>{androidRelease.apkSha256}</DataItem>
              <DataItem label="Signing identity" mono>{androidRelease.signerSha256 ?? "Not recorded"}</DataItem>
            </dl>
          </div>
        ) : (
          <div className="p-5">
            <EmptyState icon={PackageCheck} title="No verified APK release yet" description="The registered Android baseline will appear here after its signed APK is stored and verified." />
          </div>
        )}
      </Card>

      {releaseRows.length > 1 ? (
        <Card>
          <CardHeader icon={Archive} title="Previous releases" description="Earlier release artifacts remain available for rollback." />
          <ul className="divide-y divide-line">
            {releaseRows.filter((release) => release.id !== androidRelease?.id).map((release) => (
              <li key={release.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-4">
                <div><p className="font-medium">v{release.appVersion} · model v{release.modelVersion}</p><p className="text-sm text-ink-muted">{formatDateTime(release.createdAt)} · {formatBytes(release.apkSize)}{release.modelApprovalStatus === "NOT_APPROVED_CANDIDATE" ? " · unapproved candidate" : ""}</p></div>
                <div className="flex gap-2"><Button variant="secondary" size="sm" icon={Download} onClick={() => void downloadRelease(release, false)}>APK</Button>{release.zipSha256 ? <Button variant="secondary" size="sm" icon={Archive} onClick={() => void downloadRelease(release, true)}>ZIP</Button> : null}</div>
              </li>
            ))}
          </ul>
        </Card>
      ) : null}
    </div>
  );
}
