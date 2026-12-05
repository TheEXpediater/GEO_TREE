import { BrainCircuit, Smartphone } from "lucide-react";

import { PageHeader } from "@/components/ui/Display";
import { Tabs } from "@/components/ui/Navigation";
import { useUrlState } from "@/lib/hooks";

import { ModelTab } from "./ModelTab";
import { ReleaseTab } from "./ReleaseTab";

type Section = "release" | "model";

export function MobileSettingsPage() {
  const [state, setState] = useUrlState({ tab: "release" });
  const tab = (["release", "model"].includes(state.tab) ? state.tab : "release") as Section;

  return (
    <div className="space-y-6">
      <PageHeader
          eyebrow="Application distribution"
          title="APK Settings"
        description="Manage APK releases and distribution information."
      />
      <div data-tour="mobile-settings" className="space-y-4">
      <Tabs<Section>
        label="APK Settings sections"
        value={tab}
        onChange={(next) => setState({ tab: next })}
        items={[
          { id: "release", label: "App release", icon: Smartphone },
          { id: "model", label: "AI models", icon: BrainCircuit },
        ]}
      />
      <div role="tabpanel" aria-label={tab}>
        {tab === "release" ? <ReleaseTab /> : <ModelTab />}
      </div>
      </div>
    </div>
  );
}
