# Project Instruction Addendum — VANE Admin Onboarding & Help Center

> **Merge this section into the active root `CLAUDE.md`; do not replace the existing engineering charter.** Preserve all existing architecture, deployment, security, data-protection, AI/model, Android, and Museum-isolation instructions. The repository snapshot supplied for this task contains older GEO Tree charter files and does not show a root `CLAUDE.md`, so inspect the actual checkout before editing project instructions.

## Feature Goal

Implement a client-friendly onboarding and in-app help system for the existing React + TypeScript + Vite administration website. The client-facing product is referred to as **VANE** in the current brief. Use the current application's configured brand assets and visual design; do not perform a broad repository rename merely to update tutorial copy. Never rename API routes, Python package names, MongoDB collections, Android application identifiers, Docker resources, deployment services, or other internal identifiers for this feature.

The feature consists of:

1. A welcome modal shown after an administrator's first successful sign-in.
2. A short guided tour that highlights real page elements and can be skipped or replayed.
3. A contextual question-mark help control available on every authenticated admin page.
4. A centralized Help Center with page guides and a way to replay the introduction.
5. Page-specific illustrated help content stored separately from business logic.

Keep all explanations in plain language focused on what a client sees, what they can do, and what happens after an action. Do not explain APIs, database schemas, model architecture, server internals, or developer-only implementation details in client-facing copy.

## First-Login Welcome Modal

Display the modal only after authentication has resolved and an administrator has entered the protected admin application. Do not show it on the login screen, while authentication is loading, to unauthenticated visitors, or to Field Tester accounts.

Suggested copy:

- Title: **Welcome to VANE Admin!**
- Description: **Your central workspace for managing tamarind tree records, field information, leaf assessments, and application users.**
- Primary action: **Start Guided Tour**
- Secondary action: **Explore on My Own**
- Tertiary action: **Skip for Now**
- Checkbox: **Don't show this again**

Behavior must be explicit and tested:

- `Start Guided Tour`: launch the real guided tour; mark onboarding complete only after the tour reaches its final step.
- `Explore on My Own`: close the modal and persist an `explored` state so the user is not prompted on every subsequent login.
- `Skip for Now`: close for the current browser session only; do not record completion. It may be offered again on a later session.
- `Don't show this again`: persist a user-specific suppression choice.
- Closing the modal with Escape or its close control must behave like `Skip for Now`, not silently count as completion.
- Users must always be able to reopen the introduction from the Help Center.

Prefer the existing authenticated user ID (or another stable immutable account ID) as the per-user storage key. Do not key preferences by a display name. Use versioned keys so a later major tutorial revision can be shown intentionally. Browser-local persistence is acceptable for this feature; avoid adding a backend schema or endpoint unless the active repository already has a suitable user-preferences mechanism. Document that browser-local preferences do not automatically synchronize across devices.

## Guided Tour

Build a short, skippable, route-aware tour that takes approximately 1–2 minutes. It must highlight real elements in the live UI, not just display a sequence of decorative screenshots. Add stable `data-tour` attributes to the relevant controls/sections and avoid brittle selectors based on incidental CSS class names.

The tour should introduce the major workflow:

1. Dashboard overview and recent activity.
2. Tree Records search, filters, and opening a record.
3. Tree Map markers and selecting a tree.
4. Leaf Assessments and the distinction between historical evidence and training images.
5. Classifiers and managing class images.
6. Models & Training status and validation information.
7. Mobile Settings, including App release, AI model, and Dataset tabs.
8. Users and role access.
9. Activity Log.

A tour step may navigate to another existing route. Maintain the current step across that navigation and wait until the target element is mounted before positioning the callout. Provide Previous, Next/Finish, Skip Tour, and a visible progress indicator. If a target cannot be found or a page fails to load, fail gracefully with a helpful fallback rather than leaving an invisible overlay or blocking the user. Respect reduced-motion preferences.

Do not add a new tour dependency without first checking whether the current dependencies and existing UI primitives can support an accessible implementation. The supplied snapshot's `web/package.json` does not list a product-tour package.

## Contextual Page Help

Provide a small `?` button near the page heading, preferably at the upper-right of the page header. Every authenticated admin route must have exactly one working help entry point, including detail and map routes. Use the shared page-header/layout components where possible; add a fallback for any route that does not render the shared page header.

Clicking `?` opens a responsive contextual help panel. Each guide must contain these four sections:

1. **What is this page for?**
2. **What can you do here?**
3. **How to use the main features** (short numbered instructions)
4. **Important reminders**

Include the page's own illustration, a link to the full Help Center, and a way to start/replay the guided tour. Keep the panel dismissible, keyboard accessible, and usable on small screens.

## Help Center

Add a persistent **Help Center** link near the bottom of the admin sidebar, above the signed-in account section. Add a protected `/help` route using the existing application shell and access rules.

The Help Center should include:

- A short Getting Started introduction.
- A Start Introduction / Replay Guided Tour action.
- Searchable or clearly grouped page guides.
- A quick way to open the guide for the current page.
- A concise, client-friendly FAQ/reminders area where it adds value.

Do not require the client to watch one long video or read one long manual to learn a feature. Keep help content contextual and scannable.

## Page Guide Registry

Keep guide copy and route matching in a centralized help-content module, separate from page business logic. Match the routes in a specificity-safe order, especially `/trees/map` before `/trees/:treeId`, `/field-evidence/map`, and `/classifiers/:classId` before their parent routes. Mobile Settings help must change with its active `tab` query parameter.

Use these page-specific topics, verified against the current route/component structure:

| Route | Page | Guide content |
|---|---|---|
| `/` | Dashboard | Explain live summary cards, charts, recent activity, quick links, and the model/status summary. Never invent or hardcode metrics. |
| `/trees` | Tree Records | Explain Tree Code search, active/archived/all status, photo and tag filters, sorting, pagination, and opening a row. Explain that GPS coordinates are field evidence and are not edited here. |
| `/trees/:treeId` | Tree Record detail | Explain the registration photo, GPS position/accuracy, descriptive details, tags, map link, and historical leaf assessments. Explain archive/restore accurately: archiving hides a record from active lists/field devices after sync; it does not delete its photos or assessment history. |
| `/trees/map` | Tree Map | Explain valid-GPS tree markers, search/status/tag filters, marker or list selection, selected-tree details, and the separate count of records without valid GPS. |
| `/field-evidence/map` | Field Evidence Map | Explain that evidence is grouped by tree location and can include registration photos and leaf-assessment records. Explain selecting a marker, reviewing the evidence list, and opening a tree or historical scan. |
| `/assessments` | Leaf Assessments | Explain search/filter by tree, status, predicted condition and date range; opening a scan; and viewing the evidence map. Failed attempts are also historical records. Historical scans are read-only, and later model versions do not rewrite old results. |
| `/images` | Images | Explain the separate Registration, Training, and Evidence collections. Registration images belong to tree records; training images are curated per classifier; assessment evidence is read-only. Do not imply that field scans automatically become training images. |
| `/tags` | Tags | Explain creating/editing web-only tags with a name, colour, and optional description. Tags organize tree records and are not the same as leaf-classifier labels. |
| `/classifiers` | Classifiers | Explain that these are leaf-condition classes, not general tree tags. Cover adding/renaming classes, opening Manage Images, image counts/readiness, and safe deletion confirmation. |
| `/classifiers/:classId` | Classifier training images | Explain supported image upload/drag-and-drop, reviewing upload results, selecting/deleting images, and duplicate rejection. A successful change queues the existing model rebuild workflow automatically. Field assessment photos are not added automatically. |
| `/models` | Models & Training | Explain model status, active version, training/validation counts, validation metrics, confusion matrix, jobs, and version history. A rebuild is available only when readiness checks permit it. Explain that validation metrics describe the evaluated dataset and are not a guarantee of field accuracy; a failed new run leaves the previous active model in place. |
| `/mobile?tab=release` | Mobile Settings — App release | Explain the exact APK served by the download route, release history, checks, QR code, download link, and checksum. Do not claim a release is published or healthy unless the live page says so. |
| `/mobile?tab=model` | Mobile Settings — AI model | Explain the installed mobile model profile and recorded evaluation details in plain language. Do not present web training metrics as a guarantee of on-device field performance. |
| `/mobile?tab=dataset` | Mobile Settings — Dataset | Explain ZIP archive upload, validation report, per-class counts, excluded/flagged files, manifest download, and archive status. Uploading validates/stages an archive; it does not replace the active training dataset, start training, or change installed phones. |
| `/users` | Users | Explain listing/searching accounts, creating/editing accounts, assigning roles where permitted, account status, and password management. Explain role boundaries: Super Admin has full admin control; Admin has field/data/classifier capabilities but cannot grant Super Admin unless authorized; Field Tester uses the Android field app only. Initial passwords are shown once and must be passed securely outside the app. Users cannot change their own role. |
| `/activity` | Activity Log | Explain filtering by area and person, reading the actor/action/time, and pagination. Clarify that entries record significant actions and do not contain passwords or tokens. |
| `/help` | Help Center | Explain finding guides, opening contextual help, and replaying the introduction. |

Before finalizing help text, inspect the active page source and update any wording that no longer matches the live controls. Never invent buttons, filters, permissions, status meanings, or workflow outcomes.

## Illustrations and Visual Treatment

Use the illustrations provided in the VANE onboarding kit. Copy them into a stable public asset folder such as `web/public/help/illustrations/` while preserving descriptive filenames. The manifest maps each image to a route. Keep the assets separate from API/business logic so the guide copy and artwork can be updated independently.

The illustrations are decorative learning aids, not screenshots of the live application. Do not present generated example values, mock tables, or mock labels as actual VANE records. Build the real onboarding/help UI using current components, real routes, real controls, and actual data. Keep image alt text descriptive and avoid redundant decoration for screen readers.

## UX, Accessibility, and Safety

- Match the existing website palette, typography, spacing, cards, buttons, modal and drawer patterns.
- Keep the interface restrained; a small `?` control should not dominate the page.
- Ensure responsive behavior, keyboard navigation, accessible names, focus management, Escape handling, and reduced motion.
- Do not cover destructive actions or important status messages with tour overlays.
- Do not show sample metrics as live values.
- Do not expose user email addresses or private data in illustrations or tutorial screenshots.
- Do not change backend data, model-training behavior, authentication rules, role enforcement, Android flows, deployment, hosting, or production records for this help feature.
- Keep content concise, practical, and client-facing.

## Required Tests and Completion Report

Add tests for:

- First-login modal display after authentication, and correct exclusion of logged-out/Field Tester users.
- Per-user onboarding state, `Explore on My Own`, `Skip for Now`, `Don't show this again`, tour completion, and reopening the tour.
- Contextual help route matching for all listed routes, including route specificity and Mobile Settings query tabs.
- The question-mark control being present and actionable on every admin page.
- Help Center navigation and page-guide search/open behavior.
- Tour Previous/Next/Skip/Finish, route transitions, missing targets, keyboard dismissal, and reduced-motion fallback as practical.

Run the existing web test suite, typecheck, and production build. Report exact commands and results. Do not claim completion if any of these were not run or if tests fail. Preserve all existing tests and unrelated features.
