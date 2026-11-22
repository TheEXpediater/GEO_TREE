import { Archive, Download, PackageCheck, Smartphone } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { downloadProtectedFile } from "@/api/client";
import { useLocalApkBuilds, useLocalModelVersions, useLocalReleases, usePrepareLocalApk } from "@/api/hooks";
import type { LocalApkBuild, LocalModelVersion, LocalRelease } from "@/api/hooks";
import { Button } from "@/components/ui/Button";
import { Card, CardHeader, DataItem, EmptyState, ErrorState, Notice, Spinner, errorMessage } from "@/components/ui/Display";
import { Field, Select } from "@/components/ui/Form";
import { Dialog } from "@/components/ui/Overlay";
import { useToast } from "@/components/ui/Toast";
import { formatBytes, formatDateTime } from "@/lib/format";

function architecture(model: LocalModelVersion) {
  return model.manifest.modelDisplayName ?? model.manifest.architecture ?? "Registered model";
}

export function ReleaseTab() {
  const models = useLocalModelVersions();
  const releases = useLocalReleases();
  const builds = useLocalApkBuilds();
  const prepare = usePrepareLocalApk();
  const toast = useToast();
  const eligible = useMemo(() => (models.data?.items ?? []).filter((model) => model.eligibleForApk), [models.data]);
  const baselineVersion = models.data?.bundledAndroidModel?.version ?? null;
  const [selected, setSelected] = useState<number | null>(null);
  const [outputFormat, setOutputFormat] = useState<"APK" | "ZIP">("APK");
  const [confirmOpen, setConfirmOpen] = useState(false);

  useEffect(() => {
    if (eligible.some((model) => model.version === selected)) return;
    const defaultModel = eligible[0] ?? eligible.find((model) => model.version === baselineVersion);
    setSelected(defaultModel?.version ?? null);
  }, [eligible, baselineVersion, selected]);

  const selectedModel = eligible.find((model) => model.version === selected) ?? null;
  const releaseRows = releases.data?.items ?? [];
  const baselineRelease = releaseRows.find((release) => release.releaseType === "BASELINE") ?? null;
  const selectedBuild: LocalApkBuild | null = (builds.data?.items ?? []).find((build) => build.modelVersion === selected) ?? null;
  const busy = selectedBuild?.status === "QUEUED" || selectedBuild?.status === "RUNNING" || prepare.isPending;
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

  async function confirmBuild() {
    if (selected === null) return;
    try {
      const result = await prepare.mutateAsync({ modelVersion: selected, outputFormat });
      setConfirmOpen(false);
      if (result.status === "COMPLETE") {
        toast.success("The selected model already has a verified release.");
        await releases.refetch();
      } else {
        toast.success("APK release preparation started");
      }
    } catch (error) {
      toast.error("Couldn't prepare APK release", errorMessage(error));
    }
  }

  if (models.isLoading || releases.isLoading) return <div className="flex min-h-72 flex-col items-center justify-center gap-3 rounded-xl border border-line bg-surface" role="status"><Spinner label={models.isLoading ? "Loading APK settings..." : "Loading release information..."} /></div>;
  if (models.error) return <ErrorState error={models.error} onRetry={() => models.refetch()} />;
  if (releases.error) return <ErrorState error={releases.error} onRetry={() => releases.refetch()} />;

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader icon={Smartphone} title="APK releases" description="Manage GEO Tree APK releases and distribution." />
        {androidRelease ? (
          <div className="grid gap-4 p-5 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-center">
            <div>
              <p className="font-semibold text-ink">{androidRelease.releaseType === "BASELINE" ? "Baseline release" : "Latest release"}</p>
              <p className="mt-1 text-sm text-ink-muted">Model v{androidRelease.modelVersion} · {androidRelease.packageName} · version code {androidRelease.versionCode}</p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button variant="secondary" icon={Download} onClick={() => void downloadRelease(androidRelease, false)}>Download APK</Button>
              {androidRelease.zipSha256 ? <Button variant="secondary" icon={Archive} onClick={() => void downloadRelease(androidRelease, true)}>Download ZIP</Button> : null}
              <Button variant="primary" icon={PackageCheck} disabled={busy || eligible.length === 0} onClick={() => setConfirmOpen(true)}>Prepare APK</Button>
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
            <div className="mt-4 flex justify-center">
              <Button variant="primary" icon={PackageCheck} disabled={busy || eligible.length === 0} onClick={() => setConfirmOpen(true)}>Prepare APK</Button>
            </div>
          </div>
        )}
      </Card>

      {selectedBuild?.status === "QUEUED" || selectedBuild?.status === "RUNNING" ? (
        <div className="flex min-h-24 items-center justify-center rounded-xl border border-line bg-surface" role="status"><Spinner label="Preparing APK information..." /></div>
      ) : null}
      {selectedBuild?.status === "FAILED" ? (
        <Notice tone="red" title="APK preparation failed">{selectedBuild.error || "The release build failed."} Choose Prepare APK to review the inputs and retry.</Notice>
      ) : null}
      {builds.isLoading ? <div className="flex min-h-20 items-center justify-center" role="status"><Spinner label="Checking APK status..." /></div> : null}
      {builds.error ? <ErrorState error={builds.error} onRetry={() => builds.refetch()} /> : null}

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

      <Dialog open={confirmOpen} onClose={() => setConfirmOpen(false)} title="Prepare APK release" description="Review the selected model and release inputs before starting a build." size="lg" footer={(
        <><Button variant="secondary" disabled={prepare.isPending} onClick={() => setConfirmOpen(false)}>Cancel</Button><Button variant="primary" loading={prepare.isPending} disabled={selected === null} onClick={() => void confirmBuild()}>Confirm and Prepare APK</Button></>
      )}>
        <div className="space-y-5">
          <section aria-labelledby="select-model-version">
            <h3 id="select-model-version" className="mb-3 text-sm font-semibold">Select Model Version</h3>
            <Field label="Model version">
              {(props) => <Select {...props} value={selected ?? ""} onChange={(event) => setSelected(Number(event.target.value))}>
                {eligible.map((model) => <option key={model.version} value={model.version}>v{model.version} · {architecture(model)}</option>)}
              </Select>}
            </Field>
            {selectedModel ? (
              <dl className="mt-3 grid gap-x-5 gap-y-3 rounded-lg border border-line bg-cream/70 p-4 sm:grid-cols-2">
                <DataItem label="Architecture">{architecture(selectedModel)}</DataItem>
                <DataItem label="Class labels">{selectedModel.manifest.classOrder?.join(", ") || "Not recorded"}</DataItem>
                <DataItem label="Training date">{formatDateTime(selectedModel.createdAt)}</DataItem>
                <DataItem label="Evaluation / approval">{selectedModel.isBundledBaseline ? "Current Android baseline · approval not applicable" : selectedModel.approved ? "Approved" : "Not approved"}</DataItem>
                <DataItem label="Artifact availability">{selectedModel.artifactAvailable ? "Available · checksum verified" : "Unavailable"}</DataItem>
                <DataItem label="Android compatibility">{selectedModel.androidCompatibility ?? "Not verified"}</DataItem>
                {selectedModel.releaseAssessment?.evaluation ? <DataItem label="Locked test vs v15">{`${(selectedModel.releaseAssessment.evaluation.accuracy! * 100).toFixed(1)}% accuracy · ${(selectedModel.releaseAssessment.evaluation.balancedAccuracy! * 100).toFixed(1)}% balanced · ${(selectedModel.releaseAssessment.evaluation.macroF1! * 100).toFixed(3)}% macro F1 (n=${selectedModel.releaseAssessment.evaluation.samples})`}</DataItem> : null}
                {selectedModel.releaseAssessment ? <DataItem label="Promotion assessment">{selectedModel.releaseAssessment.status}</DataItem> : null}
              </dl>
            ) : <p className="mt-3 text-sm text-ink-muted">No release-eligible model is available.</p>}
            {selectedModel?.releaseEligibility === "TRAINED_CANDIDATE" ? (
              <Notice className="mt-3" tone="amber" title="Unapproved training candidate">This local APK is for review only. The model remains unapproved; building it does not change its approval status.{selectedModel.releaseAssessment?.reason ? ` ${selectedModel.releaseAssessment.reason}` : ""}</Notice>
            ) : null}
          </section>
          <section aria-labelledby="release-information">
            <h3 id="release-information" className="mb-3 text-sm font-semibold">Release Information</h3>
            <dl className="grid gap-4 rounded-lg border border-line p-4 sm:grid-cols-2">
              <DataItem label="Android application version">{androidRelease?.appVersion ?? "0.8.5"}</DataItem>
              <DataItem label="Android versionCode">{androidRelease?.versionCode ?? "16"}</DataItem>
              <DataItem label="Package name">{androidRelease?.packageName ?? "com.geotree.app"}</DataItem>
              <DataItem label="Selected model version">{selectedModel ? `v${selectedModel.version}` : "—"}</DataItem>
              <DataItem label="Build variant">Release</DataItem>
              <DataItem label="Signing configuration">{androidRelease?.signerSha256 ? "Established release signer verified" : "Checking local signing configuration"}</DataItem>
            </dl>
          </section>
          <Field label="Output format">
            {(props) => <Select {...props} value={outputFormat} onChange={(event) => setOutputFormat(event.target.value as "APK" | "ZIP")}>
              <option value="APK">APK</option><option value="ZIP">ZIP archive</option>
            </Select>}
          </Field>
          {outputFormat === "ZIP" ? <p className="text-xs text-ink-muted">The ZIP contains the signed APK, release manifest, and SHA-256 checksum file.</p> : null}
        </div>
      </Dialog>
    </div>
  );
}
