/**
 * Leaf-assessment conditions on the web (Module 3.4.9).
 *
 * A tree's marker category is always derived from its latest leaf assessment — nobody assigns a
 * condition to a tree. This module only maps the classifier's class name to one of the three fixed
 * keys and resolves which colour that key is drawn in. The colours themselves come from the
 * backend (`/api/v1/condition-styles`), so web, Android and the API agree.
 */
import type { ConditionKey, ConditionStyle } from "@/api/types";

export const CONDITION_KEYS: ConditionKey[] = ["healthy", "spotting", "powdery_mildew"];

/** Used only when no saved configuration could be loaded; identical to the backend defaults. */
export const DEFAULT_CONDITION_COLORS: Record<ConditionKey, { hex: string; outline: string }> = {
  healthy: { hex: "#2E7D4F", outline: "#FFFFFF" },
  spotting: { hex: "#E07A1F", outline: "#FFFFFF" },
  powdery_mildew: { hex: "#FFFFFF", outline: "#1F3D2B" },
};

/** Trees with no valid assessment (or an unrecognised class) are neutral, never "Healthy". */
export const UNASSESSED_COLOR = { hex: "#8A8D86", outline: "#FFFFFF" };

/**
 * Canonical key for a classifier class name. Normalises case, spaces, hyphens and underscores, so
 * "Powdery Mildew", "powdery_mildew" and "POWDERY-MILDEW" all resolve; anything else is null.
 */
export function conditionKeyOf(className: string | null | undefined): ConditionKey | null {
  if (!className) return null;
  const key = className.trim().toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "");
  if (key === "healthy") return "healthy";
  if (key === "spotting") return "spotting";
  if (key === "powdery_mildew" || key === "powderymildew") return "powdery_mildew";
  return null;
}

export type ConditionColors = Record<ConditionKey, { hex: string; outline: string }>;

/** Saved colours by key, falling back to the defaults for anything the server did not return. */
export function conditionColors(items: ConditionStyle[] | undefined): ConditionColors {
  const colors: ConditionColors = { ...DEFAULT_CONDITION_COLORS };
  for (const item of items ?? []) {
    if (CONDITION_KEYS.includes(item.classKey) && item.hexColor) {
      colors[item.classKey] = { hex: item.hexColor, outline: item.outlineHex || "#FFFFFF" };
    }
  }
  return colors;
}

/** The label shown for a tree with no valid assessment. */
export const UNASSESSED_LABEL = "Unassessed";
