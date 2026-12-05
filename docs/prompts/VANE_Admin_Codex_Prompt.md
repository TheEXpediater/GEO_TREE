# VANE Admin Web Refresh — Codex Task

Work in this repository. Implement the requested changes; do not return only a plan.

## Context and constraints

- Read the root `CLAUDE.md` (and the relevant project README/notes) first. Treat the current source as truth; older notes are context, not permission for unrelated work.
- The web admin is already React + TypeScript + Vite + Tailwind in `web/`. Keep the existing stack, API client, FastAPI backend, authentication, database, and component patterns. Do not add dependencies unless absolutely necessary.
- The assets `../branding/source/VANE_Logo.png` and `../branding/source/VANE_Admin_UI_Reference.png` are retained under `docs/branding/source/`. Use the logo as the actual VANE brand asset. Use the dashboard image as a visual reference only; do not display the screenshot as the UI.
- Rebrand visible web-admin labels to **VANE — Smart Tamarind Care**. This is a UI-only rename. Do not rename packages, API paths, database collections, Android identifiers, or internal GEO Tree code names.
- Do not touch the Android app, mobile field workflows, model weights, training pipeline, deployment, secrets, production data, or database contents.

## Implement

1. **Visual system and login entry**
   - Refresh the existing admin shell and pages to match `../branding/source/VANE_Admin_UI_Reference.png`: deep forest-green navigation, warm cream workspace, tamarind/moss accents, restrained red map-pin accent, clean cards, calm spacing, strong typography, subtle transitions, and responsive layouts.
   - Use `../branding/source/VANE_Logo.png` in the login experience and sidebar/header. Put a copy in the web app's public assets (for example `web/public/vane-logo.png`) and reference it through a stable local path. Do not load images, fonts, or scripts from a CDN; the admin must remain suitable for local/offline use.
   - Add a polished branded startup/loading screen before the sign-in form, showing the VANE logo and a subtle progress animation. Tie it to genuine app/session initialization; do not add an arbitrary delay or fake progress. Transition cleanly to the working sign-in form. Keep sign-in, show/hide password, validation, error, and loading states fully interactive. Respect reduced-motion preferences.
   - Keep all displayed dashboard metrics and lists bound to real API data. Never copy the sample values from the design reference into the application.

2. **Pagination**
   - Set Tree Records to **10 rows per page by default**.
   - Audit all server-paginated admin tables and use **10 rows per page by default** consistently. Update the existing query arguments/pagination UI; do not change server maximum limits or pagination contracts unnecessarily. Reset to page 1 when a filter/search changes where needed.

3. **Remove web tag UI**
   - Remove the Tags item/page from web-admin navigation and routing. Remove tag filters, chips, and tag controls from Tree Records and Field Map; all managed trees are tamarind, so this UI is not useful.
   - Keep this scoped to the web UI. Do not delete tag collections/documents, historical data, backend endpoints, or Android field-workflow code as part of this task. Preserve compatibility for any remaining references.

4. **Field Map tabs**
   - Add two clear tabs within Field Map: **Tree Map** and **Mobile Offline Map**.
   - Tree Map keeps the existing real tree markers and details, but has no tag controls/chips.
   - Mobile Offline Map must display the actual offline map package/source used by the Android app, with its real coverage/status/metadata when available. Inspect the existing Android offline-map asset, metadata, and backend routes before wiring it up. Do not label online OSM tiles as offline, do not silently fall back to online tiles, and do not invent coverage. If the package is not available to the web client, show a truthful unavailable/not-served state with useful package metadata rather than a fake map.

5. **Images page**
   - Keep only two tabs: **Tree Registration** and **Leaf Assessment History**.
   - Rename “Assessment Evidence” to “Leaf Assessment History”. Remove the Classifier Training tab and its gallery from Images; classifier training images remain managed under AI Model → Classifier.
   - Keep registration photos and assessment-history photos separate and preserve their existing read-only/permission behavior.

6. **One AI Model destination**
   - Replace separate sidebar entries for Classifiers and Models & Training with one **AI Model** destination.
   - Merge the pages into one route/view with two working tabs: **Classifier** and **Models & Training**. Keep class image management accessible from the Classifier tab. Keep model metrics, versions, jobs, and status in Models & Training.
   - Preserve existing APIs, class IDs, model versions, DINOv2 + classifier-head pipeline, model activation/rollback behavior, and Android model compatibility. Keep old `/classifiers` and `/models` URLs working by redirecting them to the matching AI Model tab.
   - Remove the separate visible “Add Classifier” and “Train / Rebuild Model” action buttons. Add one gear/settings icon with a dropdown containing exactly **Add Classifier** and **Train / Rebuild Model**.
   - Selecting either action opens a warning modal explaining that the currently approved model may be affected. Offer Cancel and an explicit override/continue path. Require the admin to type the exact word `Rebuild` before proceeding. For Add Classifier, after confirmation, open the existing classifier creation flow; explain that the active model is not updated until a rebuild succeeds. For Train / Rebuild Model, only call the existing retrain action after confirmation.
   - Show the “approved / 100% test accuracy” message only when the persisted, independent held-out test evaluation confirms it. Display its real test sample count/date/metrics when available. Do not mistake a validation score for a locked-test result, hard-code 100%, or alter the evaluation data. Keep the current active model serving until the existing safe activation flow succeeds.

7. **Users table menu bug**
   - Fix the three-dot menu on Users so it opens as a floating menu above the table instead of being clipped or causing the table/scroll container to move.
   - Prefer a portal/fixed-position menu or another robust solution that escapes scroll/overflow ancestors. Keep it anchored to its trigger, within the viewport, above other content, and dismissible by outside click and Escape. Preserve keyboard navigation and focus behavior.

## Working style

- Inspect only the files and call sites needed for these changes. Reuse existing components and helpers; avoid broad rewrites and unrelated cleanup.
- Keep the change focused on the web admin. Do not train/rebuild the model, run Docker, change data, deploy, or modify Android.
- Verify economically: run the web TypeScript/build command (`npm run build` from `web/`) and, only if useful, one or two directly relevant UI tests. Do not run the full backend or Android suites for this UI task.
- Fix any build/type errors caused by your changes. Do not claim a check passed unless it actually ran successfully.
- Finish with a terse summary of changed areas, any real limitation (especially offline-map availability), and the exact check(s) run.
