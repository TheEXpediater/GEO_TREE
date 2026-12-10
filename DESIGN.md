# Vane — Design System and UI Direction

**Product:** Vane  
**Descriptor:** Tamarind Tagging and Disease Detection Admin Portal  
**Surface:** Web admin portal only  
**Audience:** Administrators and researchers managing tamarind leaf images, disease models, training/evaluation, and Android model releases.

This document is the product-specific visual and interaction brief. Read it together with `AGENTS.md` and the `gpt-taste` skill before changing UI.

## 1. Design objective

Make Vane feel like a mature, carefully engineered agricultural-technology product: precise, calm, trustworthy, visually distinctive, and efficient during repeated administrative work.

This is a working admin portal, not a public marketing website. Favor strong hierarchy, useful information density, clear data presentation, and fast workflows over oversized hero sections, decorative bento grids, novelty scrolling, or cinematic effects.

The interface should be polished enough to feel intentionally designed, but restrained enough that an administrator can upload, review, train, inspect versions, and release an APK without fighting the UI.

## 2. Brand direction

### Name and descriptor

- Primary wordmark: **Vane**
- Supporting descriptor: **Tamarind Tagging and Disease Detection Admin Portal**
- Use the full descriptor in onboarding or a relevant page subtitle, not repeatedly in every panel.
- Do not use the old product name as the web portal's main brand.
- Android remains GEO Tree and is outside the scope of this brand update.

### Vane symbol / web app icon

Create a distinct vector mark rather than reusing a generic leaf, camera, brain, or stock agriculture icon.

Creative direction:

- Build a memorable **V** monogram that can subtly incorporate the shape or vein structure of a tamarind leaf.
- Keep the silhouette simple, geometric, balanced, and recognizable at 16–32px.
- It must read clearly as a standalone favicon and as the compact sidebar/app mark.
- Avoid tiny detail, text inside the icon, gradients that disappear at small sizes, and literal clip-art leaves.
- Provide a clean SVG source and the web favicon/export formats already used by the project.
- Ensure the logo works on both light and dark brand surfaces.
- Do not replace or edit Android launcher assets.

The final mark should feel like a real software product identity, not a temporary capstone logo.

## 3. Visual language

Use the GPT Taste skill to make the final art-direction and typography decisions, while respecting these product constraints:

- Botanical influence, expressed through restrained color and form rather than decorative vines, leaf patterns, or agricultural clip art.
- A confident, high-contrast neutral foundation for dense tables and technical content.
- One primary brand color family, one restrained accent, and clear semantic colors for success, warning, error, and information.
- Surfaces should be layered with subtle contrast and borders. Avoid excessive shadows, glassmorphism, neon, and gradients on every card.
- Prefer crisp edges and consistent radii over a mixture of unrelated card styles.
- Use color to communicate state, not as decoration.
- Ensure charts, badges, data tables, and form controls remain legible in both supported themes if the application currently supports light/dark mode.

Do not invent a new visual language on every page. Establish one token set and use it consistently.

## 4. Typography and spacing

- Choose a highly legible modern sans-serif appropriate for a technical admin interface. Respect an existing licensed/local font setup where possible.
- Use a deliberate type scale for page title, section heading, body, helper text, table labels, numeric values, and captions.
- Keep headings compact. Avoid very large marketing-style headings inside operational screens.
- Use tabular numerals for dates, counts, versions, metrics, and file sizes where supported.
- Use a consistent spacing scale and shared content edges across pages.
- Align table headers, field labels, cards, page titles, and action bars to a coherent grid.
- Do not solve layout issues with arbitrary one-off margins or negative offsets.

## 5. Application shell and navigation

### Desktop

- Use a stable application shell with a clear primary navigation area, compact brand mark/wordmark, and a useful page header.
- Keep the main content aligned to consistent left/right edges.
- Reserve the top bar for global context and genuinely global actions. Do not duplicate page actions in multiple locations.
- Active navigation state must be unmistakable without being visually loud.
- Keep the sidebar width and content width consistent across routes.
- Do not add a standalone **Local Model Console** destination.

### Responsive layouts

- At tablet/mobile widths, collapse the desktop navigation into a compact, predictable pattern supported by the current stack.
- The remaining **App Release** and **AI Models** settings destinations must fit without a horizontal scrolling tab strip.
- Remove the Datasets tab from the Settings/mobile-settings navigation.
- Avoid a scrollable menu containing only a few navigation items.
- The page itself may scroll naturally; avoid unnecessary nested vertical scrolling.
- Use touch targets that are comfortably tappable and keep essential actions visible without requiring awkward horizontal movement.

## 6. Information architecture

The visible navigation should represent the existing Vane workflows without duplicating the same information in multiple places.

### Image Library / Manage Images

Purpose: upload, inspect, label, filter, and manage image records.

- Keep the image-management workflow. Removing the old Local Model Console shell does not mean deleting image management.
- Make upload, batch upload, search, label filters, background metadata, preview, and record actions easy to discover.
- Clearly communicate upload validation, duplicates, unsupported formats, missing labels, and review-needed states.
- A successful upload means the image was stored and registered. It must not imply that model training has started.
- Never trigger training from upload, label change, metadata change, or delete actions.

### Models & Training

Purpose: the detailed workflow for dataset snapshots, training runs, evaluation, comparison, and approval.

- Keep detailed training progress, logs, metrics, internal validation, held-out test results, confusion matrices, and model promotion/rollback context here where these functions already exist.
- Training must be an explicit action with a clear selected snapshot/configuration and a real job state.
- Distinguish validation metrics from final test metrics.
- Preserve run history and reproducibility information.
- Avoid duplicating this information on the AI Models screen or App Release screen.

### AI Models

Purpose: a clean, read-only version history of all registered model versions.

- Show all real model versions in a compact table with exactly these columns: **Model**, **APK Size**, **Bundled Model**, **Architecture**, **Status**.
- Use a compact row identifier such as `Model v19`; the full application/build version may stay available internally for API matching but must not appear in the table.
- Default to 10 rows per page with normal pagination; never discard older records.
- Show an em dash when a value is unavailable. Never invent an APK size, architecture or status.
- The tab is read-only for both Admin and Super Admin: no retraining, approval, classifier management, model upload or file replacement controls.
- Do not show release dates, checksums, signing identity, raw technical identifiers, class labels, metrics or build progress here.
- If a bundled/current model summary is shown, limit it to APK Size, Bundled Model, Architecture and Status.
- Do not create a duplicate Datasets tab here or in Settings.

### App Release

Purpose: download the published Android APK and its ZIP package, including earlier releases kept for rollback.

The screen is read-only:

1. A clear heading such as **APK releases**.
2. The latest/baseline release with **Download APK** and, when available, **Download ZIP** as the primary actions.
3. A concise detail row for the release: bundled model version, package name, version code, app version, APK size, checksum and signing identity only when available and relevant.
4. A **Previous releases** list with APK/ZIP downloads for rollback.
5. A clear empty state when no verified release has been published.

APK preparation, build configuration, model selection for builds, build progress and build confirmation dialogs are retired and must not be reintroduced. Both Admin and Super Admin may view and download releases; creating or changing release configuration remains Super Admin only where the existing settings endpoints still support it.

### Settings

Settings is a single page at `/settings` (the old `/mobile` URL redirects here) with three tabs in this order:

1. **Backup & Restore** — Super Admin only. Overview (last successful backup, total available, safe storage label, service status), **Create Backup**, paginated **Backup History** with Download/Restore/Delete, and a restore panel with archive selection or upload, validation report, explicit destructive confirmation and safety-backup notice. Show the Android synchronization warning verbatim: unsynchronized device-only records and photos are not in a central backup.
2. **App Release** — visible to Admin and Super Admin; downloads only.
3. **AI Models** — visible to Admin and Super Admin; read-only, 10-row paginated table with the five agreed fields.

- Super Admin lands on Backup & Restore; Admin lands on App Release and must not see the backup tab even through a direct `?tab=backup` URL.
- Authorization is enforced by the API, never by hiding a tab.
- Remove the Datasets tab and do not reintroduce retired APK preparation or training controls.
- Avoid empty cards, placeholder toggles, duplicate release information, and a nested scrolling menu.

## 7. Tables and data-dense screens

Tables are core product UI and must be designed as first-class components.

- Use a clearly differentiated header row and consistent row height.
- Keep columns aligned and numeric/version/date values easy to scan.
- Use restrained row separators and hover/focus states.
- Long values should truncate intelligently with an accessible way to inspect the full value.
- On narrow screens, allow horizontal scrolling inside the table region rather than overflowing the page.
- When vertically constrained, scroll rows inside the table viewport and keep the header visible where practical.
- Place pagination directly beneath the table viewport, outside its scroll container.
- Show page size, current page, total pages/records, and the visible row range.
- Keep filters and sort controls visually connected to the table they affect.
- Provide clear empty, loading, error, and no-results states.
- Do not use pagination controls that only change the displayed page number while leaving the same records on screen.

## 8. Interaction design

Every visible control must have a real outcome.

- Use clear primary, secondary, and destructive action hierarchy.
- Provide hover, focus-visible, pressed, selected, disabled, loading, and success/error states.
- Use inline validation for forms and concise feedback for successful actions.
- Confirm irreversible actions such as image deletion or model/artifact removal.
- Use skeletons or stable placeholders during loading without shifting the whole layout unnecessarily.
- Keep dialogs focused, keyboard accessible, and dismissible using expected interactions.
- Preserve form values when validation fails.
- Do not rely on color alone to communicate status.
- Prefer subtle, short transitions for hover, focus, opening, and state changes.
- Respect `prefers-reduced-motion`; avoid unnecessary scroll-jacking, parallax, looping motion, and heavy animation in an admin workflow.
- Use motion only when it clarifies state or provides meaningful feedback.

## 9. Upload workflow UX

The upload experience must make the operation unambiguous:

- Choose or drop files, inspect the selection, and submit.
- Show upload progress and per-file success/rejection results for batch uploads.
- Preserve valid uploads even when another file in the batch fails, if the existing API supports partial success; report exactly which files were rejected and why.
- Display the image record after successful persistence.
- Make clear that upload does **not** train the model.
- The only way to start training is the explicit Train action in Models & Training.

## 10. Accessibility and quality

- Meet WCAG AA contrast for normal text and meaningful controls.
- Use semantic headings, buttons, labels, table markup, and form controls.
- Ensure keyboard navigation and visible focus on all interactive elements.
- Provide accessible names for icon-only controls.
- Use alt text for meaningful images and empty alt for purely decorative marks.
- Keep error messages programmatically associated with their inputs.
- Test 1440px, 1024px, 768px, and 390px viewport widths.
- Avoid horizontal page overflow and clipped content.
- Verify the favicon, logo, browser title, loading states, empty states, errors, and permission states in a real browser.

## 11. GPT Taste usage rule

Before every UI design or redesign task:

1. Load the installed `gpt-taste` skill by name.
2. Read the relevant `SKILL.md` instructions.
3. Use the skill for art direction, layout, hierarchy, interaction polish, and motion decisions.
4. Apply its recommendations in a way that respects this document's admin-product constraints. Do not turn Vane into a marketing landing page or add cinematic effects that make operational tasks slower.
5. Verify the result in a real browser and compare screenshots at the required viewport sizes.

If GPT Taste is unavailable, install it using the command specified in `AGENTS.md` before editing the UI.

## 12. Definition of done

The design is complete when:

- Vane has a distinct, legible web icon and consistent brand treatment.
- All admin pages share one coherent visual system.
- The Local Model Console is absent from user-facing navigation and routes, without breaking required image/training/model/release services.
- Image upload and metadata changes do not launch training.
- Tables scroll correctly and pagination stays below the scroll viewport.
- App Release downloads the published APK/ZIP and lists previous releases, with no build or model-selection controls.
- AI Models shows a read-only, paginated compact table with exactly Model, APK Size, Bundled Model, Architecture and Status.
- Settings has the three tabs in order and enforces Admin/Super Admin access in both navigation and API.
- AI Models shows version history only, without duplicated training/validation content.
- The Datasets settings tab is gone and no dataset records were deleted.
- Settings/navigation work at narrow widths without unnecessary menu scrolling.
- Every control works, all important states are designed, and keyboard/reduced-motion behavior is correct.
- Android and production tagging behavior remain untouched.
