# VANE Mobile Visual Design System

## Product character

VANE should feel like a thoughtful, modern botanical monitoring tool: practical, calm, trustworthy, and polished. It is a product for monitoring and geo-tagging tamarind trees—not a generic field-research template and not a classifier dashboard.

Use the supplied VANE logo/mark from the real repository. Keep the two-leaf V and red location pin as the primary identity. Use the full wordmark and `Smart Tamarind Care` tagline on larger surfaces; use the compact mark at small sizes. Do not recreate the logo with generated text or substitute a tree illustration for the brand mark.

## Color tokens

Use these as target design tokens, adjusting only when the existing theme/system already has accessible equivalents:

| Token | Target | Use |
|---|---|---|
| Forest 900 | `#173D2B` | Primary dark brand, important headings, strong buttons |
| Forest 700 | `#24563A` | Primary actions and selected navigation |
| Leaf 500 | `#79A947` | Positive/secondary brand accent, illustration panels |
| Leaf 100 | `#EAF2E2` | Soft green card/section surfaces |
| Cream 50 | `#FAF8F0` | Warm page background |
| Surface | `#FFFDF8` | Elevated cards and form surfaces |
| Ink | `#1D2B22` | Main text |
| Muted | `#68766C` | Secondary text and metadata |
| Location red | `#D84A43` | Small pin/location accents only |
| Warning amber | `#B97B22` | Caution/attention states |
| Error red | `#B83E3A` | Actual error states, not decoration |

Keep contrast appropriate for text and icons. Do not use leaf green or location red for small text on pale surfaces unless contrast is verified. Status colors must not rely on hue alone; pair with text/icon semantics.

## Type and hierarchy

Use the existing Material 3 typography and font setup where possible. Establish a clear order:

- Screen headline: around 24–28sp, semibold/bold.
- Section title: around 18–20sp, semibold.
- Card title: around 16–18sp, semibold.
- Body: 14–16sp with comfortable line height.
- Supporting labels: 12–13sp; use uppercase sparingly.

Avoid long letter-spaced all-caps headers such as `FIELD SURVEY DASHBOARD`. Use sentence case and human language. Avoid reducing body text below 14sp for core actions or tutorial content.

## Spacing and surfaces

Use a consistent 4dp-based spacing scale (4, 8, 12, 16, 20, 24, 32). Prefer 16–20dp screen gutters and 16–24dp card padding. Use consistent 16–22dp card corner radii and 12–16dp input/button radii. Use subtle outlines and restrained elevation; avoid stacks of heavy shadows, glassmorphism, and excessive gradients.

Card hierarchy:

- Page background: warm cream/off-white.
- Main card: warm white surface, subtle outline, soft elevation only where needed.
- Botanical image well: pale green/cream tinted panel.
- Text area: clear title, concise description, one primary action where needed.
- Chips: small, high-contrast and consistent; do not turn every metadata field into a badge.

## Layout and responsive behavior

Use adaptive Compose layouts rather than fixed screen-sized compositions. Test narrow 320–360dp devices, standard phones, landscape where supported, large font scale, keyboard visible, and system insets. Avoid hard-coded heights that clip cards/tutorial steps. Use scroll containers for long login/tutorial/settings content. Keep primary actions visible or naturally reachable above IME/navigation bars.

## Icons and navigation

Use a consistent Material/Lucide-like line icon family already present in the project. The four bottom tabs are exactly `Dashboard`, `Map`, `Leaf`, `Settings`. Keep labels visible and selected states clear. Account/profile must be a clear row inside Settings. Use the tree/pin logo only for branded placements, not as the icon for every feature.

## Transparent illustration placement

Use `assets/ready_to_use/`:

- `tamarind_tree_hero.png`: welcome/login, branded loading, tutorial welcome/dashboard step, and selected empty states.
- `leaf_healthy.png`: Healthy card/detail.
- `leaf_spotting.png`: Spotting card/detail.
- `leaf_powdery_mildew.png`: Powdery Mildew card/detail.

Put each illustration in a dedicated image region on a cream/leaf-tinted card. Prefer `ContentScale.Fit` (or equivalent) and leave comfortable clear space around its silhouette. Do not stretch, cover important leaflets, add generated card copy over the art, or use a collage sheet as a runtime image. Preserve alpha. Do not show condition artwork as verified diagnostic photographs.

Use descriptive accessibility text such as `Illustrative tamarind tree` or `Illustrative leaf appearance for Spotting`; do not imply the art validates a diagnosis. For purely decorative placement, use a null/empty content description according to the Compose accessibility pattern.

## Interaction and motion

Every control must have a visible pressed, focused, disabled, and loading state where relevant. Keep touch targets at least 48dp. Provide a show/hide password affordance and clear field labels. Prefer short, restrained transitions that reinforce state; do not animate every card or add delay to ordinary navigation. Respect system motion preferences and lifecycle cancellation. Never block the UI thread.

## Quality bar

The final experience should look coherent across login, splash/loading, dashboard, map, Leaf, tree registration/detail, assessment/result/history, Settings, onboarding, and tutorial. A screen is not finished merely because its colors changed: spacing, typography, navigation, content density, accessibility, feedback, and real workflow behavior must all be checked.
