import { BrainCircuit, DatabaseBackup, Smartphone } from "lucide-react";
import { useEffect } from "react";

import { isSuperAdminRole, useAuth } from "@/auth/AuthContext";
import { PageHeader } from "@/components/ui/Display";
import { Tabs } from "@/components/ui/Navigation";
import { ModelTab } from "@/features/mobile/ModelTab";
import { ReleaseTab } from "@/features/mobile/ReleaseTab";
import { useUrlState } from "@/lib/hooks";

import { BackupRestoreTab } from "./BackupRestoreTab";

type Section = "backup" | "release" | "model";

const SUPER_TABS: Array<{ id: Section; label: string; icon: typeof DatabaseBackup }> = [
  { id: "backup", label: "Backup & Restore", icon: DatabaseBackup },
  { id: "release", label: "App Release", icon: Smartphone },
  { id: "model", label: "AI Models", icon: BrainCircuit },
];

const ADMIN_TABS = SUPER_TABS.filter((tab) => tab.id !== "backup");

export function SettingsPage() {
  const { user } = useAuth();
  const superAdmin = isSuperAdminRole(user?.role);
  const tabs = superAdmin ? SUPER_TABS : ADMIN_TABS;
  const defaultTab: Section = superAdmin ? "backup" : "release";
  const [state, setState] = useUrlState({ tab: "" });
  const requested = state.tab as Section;
  // Unauthorized or unknown tab selections are served the role's default tab, and the URL is
  // normalized so a shared link cannot leave a normal Admin on a privileged-looking URL.
  const tab = tabs.some((item) => item.id === requested) ? requested : defaultTab;

  useEffect(() => {
    if (state.tab && !tabs.some((item) => item.id === state.tab)) setState({ tab: defaultTab }, false);
  }, [state.tab, defaultTab, tabs, setState]);

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Administration"
        title="Settings"
        description={superAdmin
          ? "Create and restore complete VANE backups, download application releases, and review model versions."
          : "Download published application releases and review model versions."}
      />
      <div data-tour="settings" className="space-y-4">
        <Tabs<Section>
          label="Settings sections"
          value={tab}
          onChange={(next) => setState({ tab: next })}
          items={tabs.map((item) => ({ id: item.id, label: item.label, icon: item.icon }))}
        />
        <div role="tabpanel" aria-label={tab}>
          {tab === "backup" && superAdmin ? <BackupRestoreTab /> : null}
          {tab === "release" ? <ReleaseTab /> : null}
          {tab === "model" ? <ModelTab /> : null}
        </div>
      </div>
    </div>
  );
}
