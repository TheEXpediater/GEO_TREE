import {
  Activity,
  ArrowRight,
  CheckCircle2,
  Crosshair,
  Leaf,
  LockKeyhole,
  Map,
  ScanSearch,
  TreePine,
  type LucideIcon,
} from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";

import { useDashboard } from "@/api/hooks";
import type { Dashboard } from "@/api/types";
import { AccuracyBar, BarList, WeeklyColumns } from "@/components/charts/Charts";
import { Card, CardHeader, ErrorState, PageHeader, Skeleton, StatusBadge } from "@/components/ui/Display";
import { formatCount } from "@/lib/format";

function Metric({ icon: Icon, label, value, detail, to }: { icon: LucideIcon; label: string; value: string; detail?: ReactNode; to?: string }) {
  const body = (
    <Card className="group h-full p-5 transition-shadow hover:shadow-raised">
      <div className="flex items-start justify-between gap-3">
        <p className="text-[13px] font-medium text-ink-muted">{label}</p>
        <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-moss-soft text-forest">
          <Icon className="h-4 w-4" aria-hidden />
        </span>
      </div>
      <p className="num mt-2 text-[28px] font-semibold leading-none tracking-tight text-ink">{value}</p>
      {detail ? <p className="mt-2 text-[13px] text-ink-muted">{detail}</p> : null}
    </Card>
  );
  return to ? (
    <Link to={to} className="block rounded-xl focus-visible:outline-offset-4">
      {body}
    </Link>
  ) : (
    body
  );
}

function DashboardSkeleton() {
  return (
    <div className="space-y-8" aria-busy="true" aria-label="Loading dashboard">
      {[0, 1].map((section) => (
        <section key={section}>
          <Skeleton className="mb-4 h-6 w-56" />
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {Array.from({ length: 3 }, (_, i) => (
              <Card key={i} className="p-5">
                <Skeleton className="h-4 w-32" />
                <Skeleton className="mt-4 h-7 w-16" />
                <Skeleton className="mt-3 h-3 w-36" />
              </Card>
            ))}
          </div>
        </section>
      ))}
      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="h-72 p-5 lg:col-span-2"><Skeleton className="h-full w-full" /></Card>
        <Card className="h-72 p-5"><Skeleton className="h-full w-full" /></Card>
      </div>
    </div>
  );
}

function QuickLink({ to, icon: Icon, children }: { to: string; icon: LucideIcon; children: ReactNode }) {
  return (
    <Link to={to} className="inline-flex min-h-10 items-center gap-2 rounded-lg border border-line bg-surface px-3 py-2 text-sm font-medium text-forest transition-colors hover:bg-cream focus-visible:outline-offset-2">
      <Icon className="h-4 w-4" aria-hidden />
      {children}
      <ArrowRight className="h-3.5 w-3.5" aria-hidden />
    </Link>
  );
}

function ModelCard({ model }: { model: Dashboard["model"] }) {
  const trainedDate = model.trainedAt
    ? new Intl.DateTimeFormat("en-US", { month: "long", day: "numeric", year: "numeric", timeZone: "Asia/Shanghai" }).format(new Date(model.trainedAt))
    : "Unavailable";

  return (
    <Card>
      <CardHeader icon={LockKeyhole} title="AI Model" action={<StatusBadge status="READY" label="LOCKED" />} />
      <div className="grid gap-4 p-5 sm:grid-cols-[auto_1fr] sm:items-start">
        <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-moss-soft text-forest" aria-hidden>
          <LockKeyhole className="h-5 w-5" />
        </span>
        <div>
          <dl className="flex flex-wrap gap-x-8 gap-y-3">
            <div>
              <dt className="text-xs text-ink-faint">Model version</dt>
              <dd className="mt-0.5 text-sm font-semibold text-ink">{model.activeVersion === null ? "Unavailable" : `Version ${model.activeVersion}`}</dd>
            </div>
            <div>
              <dt className="text-xs text-ink-faint">Training date</dt>
              <dd className="mt-0.5 text-sm font-semibold text-ink">{trainedDate}</dd>
            </div>
          </dl>
          <p className="mt-3 max-w-3xl text-sm leading-relaxed text-ink-muted">
            This is the AI model currently used by VANE to analyze leaf images and support leaf condition assessments.
          </p>
        </div>
      </div>
    </Card>
  );
}

export function DashboardPage() {
  const { data, isLoading, error, refetch } = useDashboard();

  return (
    <div data-tour="dashboard-overview" className="space-y-8">
      <PageHeader
        title="VANE Dashboard"
        description="Monitor registered tamarind trees, GPS locations, and leaf assessment results in one place."
      />
      {isLoading ? <DashboardSkeleton /> : error || !data ? <ErrorState error={error} onRetry={() => refetch()} /> : <DashboardBody data={data} />}
    </div>
  );
}

function DashboardBody({ data }: { data: Dashboard }) {
  const { trees, assessments } = data;
  const goodGpsRecords = trees.accuracy.good;
  const completed = assessments.byStatus.COMPLETED ?? 0;
  const uncertain = assessments.byStatus.UNCERTAIN ?? 0;

  return (
    <>
      <section data-tour="dashboard-geotagging" aria-labelledby="geotagging-heading" className="space-y-4">
        <div>
          <h2 id="geotagging-heading" className="text-lg font-semibold text-ink">Geo-tagging and Tree Registration</h2>
          <p className="mt-1 max-w-3xl text-sm leading-relaxed text-ink-muted">
            Field researchers register tamarind trees and record their geographical locations. GPS coordinates and field information help teams review each tree.
          </p>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          <Metric icon={TreePine} label="Total registered trees" value={formatCount(trees.total)} to="/trees" />
          <Metric icon={TreePine} label="New tree registrations" value={formatCount(trees.registeredLast7Days)} detail="In the last 7 days" to="/trees" />
          <Metric icon={Crosshair} label="Trees with good GPS accuracy" value={formatCount(goodGpsRecords)} detail="Location recorded within 5 m" to="/trees/map" />
        </div>

        <div className="grid gap-4 lg:grid-cols-3">
          <Card className="lg:col-span-2">
            <CardHeader icon={TreePine} title="Tree Registration Overview" description="New trees registered over the last 12 weeks" />
            <div className="space-y-4 p-5">
              <WeeklyColumns data={trees.weekly} label="Tree registrations over the last 12 weeks" unit="trees registered" />
              <div className="flex flex-wrap gap-2 border-t border-line pt-4">
                <QuickLink to="/trees" icon={TreePine}>View Tree Records</QuickLink>
                <QuickLink to="/trees/map" icon={Map}>Open Field Map</QuickLink>
              </div>
              <p className="text-xs text-ink-muted">Open a tree record to review its GPS coordinates and field details.</p>
            </div>
          </Card>

          <Card>
            <CardHeader icon={Crosshair} title="GPS Accuracy and Location" description="How precisely a tree location was captured" />
            <div className="space-y-4 p-5">
              <p className="text-[13px] leading-relaxed text-ink-muted">
                GPS information shows where each tree was recorded in the field. Better accuracy means a more precise recorded location.
              </p>
              <AccuracyBar {...trees.accuracy} />
              <div className="border-t border-line pt-3">
                <p className="text-[13px] font-medium text-ink">GPS locations recorded within 10 m</p>
                <p className="mt-0.5 text-sm text-ink-muted">
                  {formatCount(trees.completeness.criteria.accuracy)} of {formatCount(trees.total)} active tree records have good or acceptable GPS accuracy.
                </p>
              </div>
            </div>
          </Card>
        </div>
      </section>

      <section data-tour="dashboard-assessments" aria-labelledby="assessment-heading" className="space-y-4">
        <div>
          <h2 id="assessment-heading" className="text-lg font-semibold text-ink">Leaf Assessment</h2>
          <p className="mt-1 max-w-3xl text-sm leading-relaxed text-ink-muted">
            Leaf Assessment allows users to review images of tamarind leaves and receive AI-assisted predictions about their condition. Each assessment is saved as a historical record so users can monitor changes over time.
          </p>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          <Metric icon={ScanSearch} label="Total leaf assessments" value={formatCount(assessments.total)} detail={`${formatCount(assessments.last7Days)} recorded in the last 7 days`} to="/assessments" />
          <Metric icon={CheckCircle2} label="Completed assessments" value={formatCount(completed)} to="/assessments" />
          <Metric icon={ScanSearch} label="Uncertain assessments" value={formatCount(uncertain)} detail="Results that need careful review" to="/assessments" />
        </div>

        <div className="grid gap-4 lg:grid-cols-3">
          <Card className="lg:col-span-2">
            <CardHeader icon={ScanSearch} title="Assessment Activity" description="Leaf assessments recorded over the last 12 weeks" />
            <div className="p-5">
              <WeeklyColumns data={assessments.weekly} label="Leaf assessments recorded over the last 12 weeks" unit="assessments" />
            </div>
          </Card>
          <Card>
            <CardHeader icon={Leaf} title="Assessment Results" description="Recorded leaf conditions from completed or uncertain assessments" />
            <div className="p-5">
              <BarList
                label="Recorded leaf conditions"
                emptyText="No assessment results recorded yet."
                items={assessments.byPredictedClass.map((result) => ({ label: result.className, value: result.count }))}
              />
            </div>
          </Card>
        </div>
        <div className="flex flex-wrap gap-2">
          <QuickLink to="/assessments" icon={ScanSearch}>View Assessments</QuickLink>
        </div>
      </section>

      <section aria-labelledby="model-heading">
        <h2 id="model-heading" className="sr-only">AI Model information</h2>
        <ModelCard model={data.model} />
      </section>

      <section aria-labelledby="activity-heading">
        <Card>
          <CardHeader icon={Activity} title={<span id="activity-heading">Recent Activity</span>} action={<Link to="/activity" className="text-[13px] font-medium text-forest hover:underline">View All</Link>} />
          <ul className="divide-y divide-line">
            {data.recentActivity.length === 0 ? <li className="px-5 py-6 text-center text-sm text-ink-faint">No activity recorded yet.</li> : null}
            {data.recentActivity.slice(0, 6).map((entry) => (
              <li key={entry.id} className="px-5 py-3">
                <p className="line-clamp-2 text-[13px] text-ink">{entry.summary}</p>
                <p className="mt-0.5 text-xs text-ink-faint">{entry.actorEmail} · {new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(new Date(entry.at))}</p>
              </li>
            ))}
          </ul>
        </Card>
      </section>
    </>
  );
}
