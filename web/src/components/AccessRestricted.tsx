import { ShieldX } from "lucide-react";
import { useNavigate } from "react-router-dom";

import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Display";

/**
 * Shown when an authenticated Admin opens a Super Admin-only page directly. The API enforces the
 * same rule, so this is a clear explanation rather than the security boundary.
 */
export function AccessRestricted({ feature }: { feature?: string }) {
  const navigate = useNavigate();
  return (
    <Card className="mx-auto max-w-xl">
      <div className="survey-grid flex flex-col items-center px-6 py-12 text-center">
        <span className="flex h-12 w-12 items-center justify-center rounded-full border border-line bg-surface text-clay shadow-card">
          <ShieldX className="h-5 w-5" aria-hidden />
        </span>
        <h1 className="mt-4 text-lg font-semibold">Access Restricted</h1>
        <p className="mt-2 max-w-md text-sm text-ink-muted">
          This activity is available to Super Admins only. Your current Admin role does not have permission to access
          this feature.
          {feature ? <span className="mt-1 block text-ink-faint">{feature}</span> : null}
        </p>
        <Button variant="primary" className="mt-5" onClick={() => navigate("/")}>
          Return to Dashboard
        </Button>
      </div>
    </Card>
  );
}
