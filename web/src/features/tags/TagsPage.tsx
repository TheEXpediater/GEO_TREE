import { Check, Info, Tags as TagsIcon } from "lucide-react";
import { useEffect, useState } from "react";

import { ApiError } from "@/api/client";
import { useConditionStyles, useSaveConditionStyle } from "@/api/hooks";
import type { ConditionPaletteEntry, ConditionStyle } from "@/api/types";
import { Button } from "@/components/ui/Button";
import { Card, ErrorState, PageHeader, Skeleton, errorMessage } from "@/components/ui/Display";
import { useToast } from "@/components/ui/Toast";
import { CONDITION_KEYS } from "@/lib/conditions";
import { cn } from "@/lib/cn";
import { formatDateTime } from "@/lib/format";

/**
 * Tags — the marker colours of the three fixed leaf-assessment conditions.
 *
 * A tree's condition is derived from its latest assessment, so users only choose how that
 * category is drawn. Names and class keys are fixed, and this page never creates, renames,
 * deletes or assigns anything: general tree tags stay on the tree records themselves.
 */

export function ConditionMarker({ hex, outline, size = 20 }: { hex: string; outline: string; size?: number }) {
  return (
    <span
      aria-hidden
      className="inline-block shrink-0 rounded-full"
      style={{ width: size, height: size, background: hex, border: `3px solid ${outline}`, boxShadow: "0 1px 3px rgb(20 41 29 / 0.4)" }}
    />
  );
}

function ConditionRow({ item, palette }: { item: ConditionStyle; palette: ConditionPaletteEntry[] }) {
  const toast = useToast();
  const save = useSaveConditionStyle();
  const [colorKey, setColorKey] = useState(item.colorKey);
  const [error, setError] = useState<string | null>(null);

  // A saved response (or another tab) replaces the local draft.
  useEffect(() => setColorKey(item.colorKey), [item.colorKey]);

  const selected = palette.find((entry) => entry.key === colorKey) ?? palette[0];
  const dirty = colorKey !== item.colorKey;

  async function submit() {
    setError(null);
    try {
      await save.mutateAsync({ classKey: item.classKey, colorKey });
      toast.success(`${item.name} marker colour saved`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : errorMessage(err));
    }
  }

  return (
    <li className="px-4 py-4 sm:px-5" data-testid={`condition-${item.classKey}`}>
      <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex min-w-0 items-center gap-3">
          <ConditionMarker hex={selected?.hex ?? item.hexColor} outline={selected?.outlineHex ?? item.outlineHex} size={26} />
          <div className="min-w-0">
            <p className="text-[15px] font-semibold text-ink">{item.name}</p>
            <p className="text-[13px] text-ink-muted">
              <span className="font-mono text-xs text-ink-faint">{item.classKey}</span> · latest assessment only
            </p>
          </div>
        </div>

        <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <div role="radiogroup" aria-label={`Marker colour for ${item.name}`} className="flex flex-wrap gap-1.5">
            {palette.map((entry) => {
              const active = entry.key === colorKey;
              return (
                <button
                  key={entry.key}
                  type="button"
                  role="radio"
                  aria-checked={active}
                  aria-label={`${entry.label} for ${item.name}`}
                  title={entry.label}
                  onClick={() => setColorKey(entry.key)}
                  className={cn(
                    "flex h-9 w-9 items-center justify-center rounded-full border-2 transition-colors",
                    active ? "border-forest" : "border-transparent hover:border-line-strong",
                  )}
                >
                  <span
                    className="flex h-6 w-6 items-center justify-center rounded-full"
                    style={{ background: entry.hex, border: `2px solid ${entry.outlineHex}` }}
                  >
                    {active ? <Check className="h-3.5 w-3.5" style={{ color: entry.outlineHex }} aria-hidden /> : null}
                  </span>
                </button>
              );
            })}
          </div>
          <Button
            variant="primary"
            size="sm"
            onClick={submit}
            disabled={!dirty}
            loading={save.isPending}
            data-testid={`save-${item.classKey}`}
          >
            {dirty ? "Save colour" : "Saved"}
          </Button>
        </div>
      </div>
      {error ? <p className="mt-2 text-[13px] text-danger" role="alert">{error}</p> : null}
      <p className="mt-1 text-xs text-ink-faint">
        {selected?.label ?? item.colorKey} · {selected?.hex ?? item.hexColor}
        {item.updatedAt ? ` · updated ${formatDateTime(item.updatedAt)}` : ""}
      </p>
    </li>
  );
}

export function TagsPage() {
  const conditions = useConditionStyles();
  const items = conditions.data?.items ?? [];
  const palette = conditions.data?.palette ?? [];
  const ordered = CONDITION_KEYS.map((key) => items.find((item) => item.classKey === key)).filter(Boolean) as ConditionStyle[];

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Field data"
        title="Tags"
        description="Manage the colors used to identify the latest tamarind leaf assessment on the field map."
      />

      <div className="flex items-start gap-2 rounded-xl border border-line bg-sand/60 px-4 py-3 text-[13px] text-ink-muted">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-moss" aria-hidden />
        <p>
          Each tree takes its marker colour from its newest completed leaf assessment. These three conditions are
          fixed by the classifier: names and class keys cannot be changed, and only the colour is editable. A colour
          change never alters a prediction, a past assessment or model training.
        </p>
      </div>

      <Card data-tour="tags">
        {conditions.isLoading ? (
          <div className="space-y-3 p-4">{Array.from({ length: 3 }, (_, i) => <Skeleton key={i} className="h-16" />)}</div>
        ) : conditions.error ? (
          <ErrorState className="m-4" error={conditions.error} onRetry={() => conditions.refetch()} />
        ) : ordered.length === 0 ? (
          <div className="p-6 text-sm text-ink-muted">
            <TagsIcon className="mb-2 h-5 w-5 text-ink-faint" aria-hidden />
            No leaf conditions are configured on this server.
          </div>
        ) : (
          <>
            <div className="border-b border-line px-4 py-3 sm:px-5">
              <h2 className="text-[15px] font-semibold">Latest-assessment markers</h2>
              <div className="mt-3 flex flex-wrap items-center gap-4 rounded-lg bg-sand/70 px-3 py-2.5">
                {ordered.map((item) => (
                  <span key={item.classKey} className="flex items-center gap-1.5 text-[13px] text-ink">
                    <ConditionMarker hex={item.hexColor} outline={item.outlineHex} size={18} />
                    {item.name}
                  </span>
                ))}
              </div>
              <p className="mt-2 text-xs text-ink-muted">
                Trees without a valid assessment are drawn in neutral grey — never as Healthy. The white Powdery
                Mildew marker keeps a dark outline so it stays visible on light map tiles.
              </p>
            </div>
            <ul className="divide-y divide-line">
              {ordered.map((item) => <ConditionRow key={item.classKey} item={item} palette={palette} />)}
            </ul>
          </>
        )}
      </Card>

      <p className="text-[13px] text-ink-muted">
        Looking for tree labels such as plot names or survey rounds? Those are general tags, assigned on each tree
        record — they are separate from these assessment markers.
      </p>
    </div>
  );
}
