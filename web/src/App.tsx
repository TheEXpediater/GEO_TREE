import { lazy, Suspense, type ReactNode } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";

import { isAdminRole, isSuperAdminRole, useAuth } from "./auth/AuthContext";
import { AccessRestricted } from "./components/AccessRestricted";
import { EmptyState, Skeleton } from "./components/ui/Display";
import { ActivityPage } from "./features/activity/ActivityPage";
import { AssessmentsPage } from "./features/assessments/AssessmentsPage";
import { LoginPage } from "./features/auth/LoginPage";
import { DashboardPage } from "./features/dashboard/DashboardPage";
import { ImagesPage } from "./features/images/ImagesPage";
import { HelpCenterPage } from "./features/help/HelpCenterPage";
import { RemindersPage } from "./features/notifications-reminders/RemindersPage";
import { SettingsPage } from "./features/settings/SettingsPage";
import { TagsPage } from "./features/tags/TagsPage";
import { TreesPage } from "./features/trees/TreesPage";
import { UsersPage } from "./features/users/UsersPage";
import { AppShell } from "./layouts/AppShell";
import { Wordmark } from "./components/Logo";

// Pages with a map load Leaflet on demand, so the rest of the admin stays light.
const TreeMapPage = lazy(() => import("./features/map/TreeMapPage").then((m) => ({ default: m.TreeMapPage })));
const EvidenceMapPage = lazy(() => import("./features/map/EvidenceMapPage").then((m) => ({ default: m.EvidenceMapPage })));
const TreeDetailPage = lazy(() => import("./features/trees/TreeDetailPage").then((m) => ({ default: m.TreeDetailPage })));

function Lazy({ children }: { children: ReactNode }) {
  return <Suspense fallback={<Skeleton className="h-[60vh] w-full" />}>{children}</Suspense>;
}

/** Route guard for the UI only; the API enforces every permission on its own. */
function RequireAdmin({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const location = useLocation();
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  if (!isAdminRole(user.role)) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

/** Old /mobile bookmarks keep working and land on the matching Settings tab. */
function MobileSettingsRedirect() {
  const location = useLocation();
  const requested = new URLSearchParams(location.search).get("tab");
  const tab = requested === "model" || requested === "release" ? `?tab=${requested}` : "";
  return <Navigate to={`/settings${tab}`} replace />;
}

/** Reminders are readable by every signed-in user; only Admins change them. */
function RemindersRoute() {
  const { user } = useAuth();
  return <RemindersPage canManage={isAdminRole(user?.role)} />;
}

/** Super Admin-only pages render an explanation instead of privileged content for normal Admins. */
function RequireSuperAdmin({ children, feature }: { children: ReactNode; feature?: string }) {
  const { user } = useAuth();
  if (!isSuperAdminRole(user?.role)) return <AccessRestricted feature={feature} />;
  return <>{children}</>;
}

export function App() {
  const { isInitializing } = useAuth();
  if (isInitializing) return (
    <main className="survey-grid flex min-h-screen flex-col items-center justify-center gap-6 bg-cream" aria-live="polite" aria-busy="true">
      <Wordmark className="w-48" />
      <div className="h-1 w-40 overflow-hidden rounded-full bg-forest/10" aria-label="Checking your VANE session">
        <div className="h-full w-1/3 animate-pulse rounded-full bg-moss motion-reduce:animate-none" />
      </div>
      <p className="text-sm text-ink-muted">Checking your secure session…</p>
    </main>
  );
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        element={
          <RequireAdmin>
            <AppShell />
          </RequireAdmin>
        }
      >
        <Route index element={<DashboardPage />} />
        <Route path="trees" element={<TreesPage />} />
        <Route path="trees/map" element={<Lazy><TreeMapPage /></Lazy>} />
        <Route path="trees/:treeId" element={<Lazy><TreeDetailPage /></Lazy>} />
        <Route path="field-evidence/map" element={<Lazy><EvidenceMapPage /></Lazy>} />
        <Route path="assessments" element={<AssessmentsPage />} />
        <Route path="reminders" element={<RemindersRoute />} />
        <Route path="tags" element={<TagsPage />} />
        <Route path="images" element={<ImagesPage />} />
        <Route path="help" element={<HelpCenterPage />} />
        {/* Classifier, training, and APK-build pages are retired; bookmarked URLs return to the Dashboard. */}
        <Route path="ai-model" element={<Navigate to="/" replace />} />
        <Route path="classifiers" element={<Navigate to="/" replace />} />
        <Route path="classifiers/:classId" element={<Navigate to="/" replace />} />
        <Route path="models" element={<Navigate to="/" replace />} />
        <Route path="mobile" element={<MobileSettingsRedirect />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="users" element={<RequireSuperAdmin feature="Account Management"><UsersPage /></RequireSuperAdmin>} />
        <Route path="activity" element={<ActivityPage />} />
        <Route path="*" element={<EmptyState title="Page not found" description="This page does not exist in VANE." />} />
      </Route>
    </Routes>
  );
}
