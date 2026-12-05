import { Cpu } from "lucide-react";
import { useState } from "react";

import { isSuperAdminRole, useAuth } from "@/auth/AuthContext";
import { AccessRestricted } from "@/components/AccessRestricted";
import { Button } from "@/components/ui/Button";
import { PageHeader } from "@/components/ui/Display";
import { Field, Input } from "@/components/ui/Form";
import { OverflowMenu, Tabs } from "@/components/ui/Navigation";
import { Dialog } from "@/components/ui/Overlay";
import { useUrlState } from "@/lib/hooks";

import { ClassifiersPage } from "../classifiers/ClassifiersPage";
import { ModelsPage } from "./ModelsPage";

type Tab = "classifier" | "models";
type Action = "add" | "rebuild";

export function AIModelPage() {
  const { user } = useAuth();
  const isSuperAdmin = isSuperAdminRole(user?.role);
  const [state, update] = useUrlState({ tab: "classifier" });
  const tab: Tab = state.tab === "models" ? "models" : "classifier";
  const [pending, setPending] = useState<Action | null>(null);
  const [confirmation, setConfirmation] = useState("");
  const [addRequest, setAddRequest] = useState(0);
  const [rebuildTrigger, setRebuildTrigger] = useState(0);

  function openAction(action: Action) {
    setPending(action);
    setConfirmation("");
  }

  function confirmAction() {
    if (confirmation !== "Rebuild" || !pending) return;
    if (pending === "add") {
      setAddRequest((value) => value + 1);
      update({ tab: "classifier" });
    } else {
      setRebuildTrigger((value) => value + 1);
      update({ tab: "models" });
    }
    setPending(null);
  }

  // Model retraining is Super Admin only. A normal Admin keeps classifier management but cannot
  // view training history or trigger a rebuild, via the UI or a direct URL.
  if (tab === "models" && !isSuperAdmin) {
    return (
      <div className="space-y-6">
        <PageHeader eyebrow="Leaf classifier" title="AI Model" description="Manage classifier labels and training images." />
        <AccessRestricted feature="Model Retraining" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Leaf classifier"
        title="AI Model"
        description="Manage classifier labels and training images, inspect model versions and results, and start controlled rebuilds."
        actions={
          <OverflowMenu
            label="AI Model settings"
            items={[
              { label: "Add Classifier", onSelect: () => openAction("add") },
              ...(isSuperAdmin ? [{ label: "Train / Rebuild Model", onSelect: () => openAction("rebuild") }] : []),
            ]}
          />
        }
      />
      <Tabs<Tab>
        label="AI Model sections"
        value={tab}
        onChange={(next) => update({ tab: next })}
        items={[{ id: "classifier", label: "Classifier", icon: Cpu }, ...(isSuperAdmin ? [{ id: "models" as const, label: "Models & Training" }] : [])]}
      />
      <div role="tabpanel" aria-label={tab === "classifier" ? "Classifier" : "Models & Training"} data-tour={tab === "classifier" ? "classifiers" : "models"}>
        <div hidden={tab !== "classifier"}><ClassifiersPage embedded requestAdd={addRequest} /></div>
        <div hidden={tab !== "models"}><ModelsPage embedded rebuildTrigger={rebuildTrigger} /></div>
      </div>
      <Dialog
        open={Boolean(pending)}
        onClose={() => setPending(null)}
        size="sm"
        title={pending === "add" ? "Add a classifier?" : "Rebuild the model?"}
        description="This change may affect the currently approved model. The active model continues serving until the existing safe activation flow succeeds."
        footer={
          <>
            <Button onClick={() => setPending(null)}>Cancel</Button>
            <Button variant="primary" disabled={confirmation !== "Rebuild"} onClick={confirmAction}>Continue</Button>
          </>
        }
      >
        <div className="space-y-3">
          <p className="text-sm text-ink-muted">{pending === "add"
            ? "After confirmation, the existing classifier form will open. Adding a label does not update the active model; that happens only after a rebuild succeeds."
            : "Training creates a new candidate. The currently active model remains in use unless the existing safe activation flow succeeds."}</p>
          <Field label="Type Rebuild to continue">
            {(props) => <Input {...props} value={confirmation} onChange={(event) => setConfirmation(event.target.value)} autoComplete="off" data-autofocus />}
          </Field>
        </div>
      </Dialog>
    </div>
  );
}
