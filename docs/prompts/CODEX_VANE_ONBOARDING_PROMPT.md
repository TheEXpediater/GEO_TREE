# Codex Task: Implement VANE First-Login Onboarding + Page Help Center

You are working in the existing VANE administration web application. Implement the complete first-login onboarding, contextual `?` help on every page, and a centralized Help Center using the supplied illustrations. This is a focused client-education feature, not a redesign or a backend/AI migration.

## Files and context

1. Read the active root project instructions (`CLAUDE.md`, `AGENTS.md`, README, and any currently used project prompt files) before editing. **Merge the requirements from `CLAUDE_MD_ADDENDUM.md` into the active `CLAUDE.md`; do not replace or delete the current engineering charter.** If there is no `CLAUDE.md` in the active checkout, create one only after checking which project instruction file is currently authoritative, and preserve/include the existing instructions rather than overwriting them.
2. Inspect the actual current source before making changes. The attached repository snapshot showed a React 18 + TypeScript + Vite + Tailwind web application under `web/src`, with these existing routes: `/`, `/trees`, `/trees/map`, `/trees/:treeId`, `/field-evidence/map`, `/assessments`, `/images`, `/tags`, `/classifiers`, `/classifiers/:classId`, `/models`, `/mobile`, `/users`, and `/activity`. The active checkout may have changed; verify it.
3. The uploaded snapshot is branded `GEO Tree` in some source files, while the current user-facing brief calls the admin product `VANE`. Use **VANE** in the new client-facing onboarding/help copy and follow the active visible brand assets in the current checkout. Do not do a broad global rename and do not rename internal API routes, package identifiers, MongoDB collections, Python services, Android application IDs, deployment resources, Docker volumes, or secrets.
4. The snapshot's web stack had no dedicated tour library. Prefer current project dependencies and components; avoid adding packages unless clearly necessary and justified.
5. The illustrations are in the supplied `illustrations/` directory. Copy them into `web/public/help/illustrations/` (or the established equivalent) and preserve their filenames. Use `illustrations/manifest.json` to map page artwork. The PNG/SVG files are decorative illustrations, **not authentic screenshots**; do not present mock data or fake interface labels as live application data.

## Desired result

Build all four connected parts:

- First-login welcome modal after a successful administrator sign-in.
- A short route-aware guided tour using real live interface targets.
- A small question-mark contextual help entry on every authenticated admin page.
- A Help Center page accessible persistently from the sidebar, with page guides and a replay-tour action.

Keep help copy and route metadata in a centralized module separate from page business logic. Use ordinary client-facing language. Tell users what a page does, what they can do there, how to use the important controls, and what to remember. Do not expose API, database, backend, AI architecture, model-training implementation, or developer terminology.

## A. Welcome modal and persistence rules

Show the modal only after the auth context has finished loading and a permitted admin has entered the protected application. Never show it on `/login`, before login, to a Field Tester, or during an auth/loading state.

Suggested content:

**Welcome to VANE Admin!**

Your central workspace for managing tamarind tree records, field information, leaf assessments, and application users.

Actions:
- **Start Guided Tour** — starts the tour.
- **Explore on My Own** — dismisses and remembers that the user chose to explore independently.
- **Skip for Now** — dismisses for this browser session only, without recording completion.
- Checkbox: **Don't show this again** — persists a per-user opt-out.

Behavior:
- Mark onboarding `completed` only after the user finishes the guided tour.
- `Explore on My Own` records `explored` so the modal does not repeat every login.
- `Skip for Now`, Escape, and close-button dismissal suppress the modal only for the current session; they must not falsely mark the tour complete.
- Checking `Don't show this again` stores a persistent suppression preference.
- The Help Center must always let the user manually replay the introduction.
- Namespace versioned preference keys by a stable authenticated user ID, never by display name. Handle account switching on the same browser correctly.
- Prefer existing preference APIs if they already exist. Otherwise use scoped browser storage and document that this preference is browser/device-local; do not add a backend schema just for this feature.

## B. Contextual `?` button on every page

Add a small, clearly labelled question-mark button near the page heading, ideally on the upper-right side of the page header. It must be present exactly once on every authenticated admin route, including:

- Dashboard
- Tree Records and Tree Record detail
- Tree Map
- Field Evidence Map
- Leaf Assessments
- Images
- Tags
- Classifiers and the per-class Training Images detail
- Models & Training
- Mobile Settings and each tab
- Users
- Activity Log
- Help Center

Use the shared `PageHeader`/layout components where possible. Inspect which pages do not use the common page header and provide a fallback there. Do not rely on incidental CSS classes to identify routes. Ensure the `?` button has a meaningful accessible label and opens the guide for the current page, not a generic help page.

When clicked, open a responsive side panel/drawer/popover that contains:

1. **What is this page for?**
2. **What can you do here?**
3. **How to use the main features** — short numbered steps.
4. **Important reminders**.

Include the page illustration, an **Open Help Center** action, and a **Start/Replay Guided Tour** action. Reuse the application's existing overlay/drawer and button primitives if suitable.

## C. Help Center

Add a protected `/help` route inside the existing admin shell. Add a persistent **Help Center** sidebar item, preferably above the account footer and visually separated from the main navigation groups.

The Help Center should provide:
- A friendly Getting Started section.
- A Start Introduction / Replay Guided Tour action.
- Searchable or grouped page guides.
- A page-guide card for every route listed below.
- An easy way to open the current page's guide.

Keep this scannable. Do not force the client through one very long tutorial.

## D. Page content to implement

Use the current components as the source of truth. Confirm the active controls in each file before writing copy, and update the route map below if the live source has changed.

| Route | Page | What the guide must explain |
|---|---|---|
| `/` | Dashboard | Live summary cards, charts, recent activity, quick links, and model status. Never hardcode/example live counts. |
| `/trees` | Tree Records | Search by Tree Code; active/archived/all status; photo and tag filters; sort and pagination; opening a record. Explain that GPS coordinates are recorded field evidence and are not edited on this page. |
| `/trees/:treeId` | Tree Record detail | Registration photo; GPS position and accuracy; descriptive metadata; tags; map link; leaf-assessment history; archive/restore. Archiving hides the record from active lists/field devices after sync, but keeps photos and assessment history. |
| `/trees/map` | Tree Map | Valid-GPS tree markers; search/status/tag filters; select a marker or list item; selected-tree details; records without valid GPS are counted separately. |
| `/field-evidence/map` | Field Evidence Map | Evidence grouped by tree location; registration images and leaf-assessment evidence; choosing markers and reviewing the evidence list; opening the related tree or historical scan. |
| `/assessments` | Leaf Assessments | Search/filter by tree, status, predicted condition and date range; open a scan; use View Map. Include failed attempts. Historical records are read-only and later model versions do not rewrite old results. |
| `/images` | Images | Separate Registration, Training, and Evidence tabs/collections. Tree-registration photos belong to tree records; training examples are curated per classifier; assessment photos are read-only evidence. Scans never become training data automatically. |
| `/tags` | Tags | Create/edit web-only tags with a name, colour, optional description. Tags organize tree records and are different from classifier classes. |
| `/classifiers` | Classifiers | Manage leaf-condition classes; add/rename/delete using the existing confirmation; open Manage Images; understand image counts/readiness. Do not confuse classes with general tree tags. |
| `/classifiers/:classId` | Training Images | Upload/drag-drop supported image files; understand upload results and duplicate rejection; preview/select/delete images; successful changes queue the existing model rebuild process. Field assessment images are not copied here automatically. |
| `/models` | Models & Training | Model status, active version, dataset counts, current job, validation metrics, confusion matrix, and version history. Explain readiness checks and that a failed run leaves the previous active model in place. Metrics describe the evaluated dataset and do not guarantee field accuracy. |
| `/mobile?tab=release` | Mobile Settings — App release | Exact APK currently served, release history, checks, signing/checksum metadata, QR code and download link. Use the live statuses; never claim a release is healthy/published unless the page confirms it. |
| `/mobile?tab=model` | Mobile Settings — AI model | Mobile model profile and recorded evaluation results in plain language. Do not promise field accuracy. |
| `/mobile?tab=dataset` | Mobile Settings — Dataset | Uploading a ZIP archive; validation results; per-class counts; excluded/flagged files; manifest download. Upload validates/stages only; it does not replace active training data, start training, or update installed phones. |
| `/users` | Users | Search/list accounts, create/edit, role assignment where permitted, account status, and password actions. Explain Super Admin, Admin, and Field Tester permissions. Initial passwords are visible once and must be shared through a private channel. A user cannot change their own role. |
| `/activity` | Activity Log | Filter by area and person; review action, actor and time; pagination. Entries cover significant actions and do not contain passwords or tokens. |
| `/help` | Help Center | Find guides, open the current page's help, and replay the introduction. |

Route matching must be ordered safely: `/trees/map` before `/trees/:treeId`; `/field-evidence/map` must not be treated as a tree detail; `/classifiers/:classId` before `/classifiers`. For `/mobile`, contextual text and artwork must match the active `tab` query parameter. For the default `/mobile` tab, use App release.

## E. Guided tour: route-aware, real targets

Create a practical 1–2 minute tour of the main admin workflow. It should highlight actual live UI targets, using stable `data-tour` attributes added to the relevant sections/buttons. Suggested order:

1. Dashboard overview.
2. Tree Records search and table.
3. Tree Map marker interaction.
4. Leaf Assessments and the Images distinction.
5. Classifiers / managing training images.
6. Models & Training status.
7. Mobile Settings release and tabs.
8. Users and roles.
9. Activity Log.

The tour may navigate between routes. Persist the current step while navigating and wait for the next target to mount before measuring/positioning the callout. It must have Previous, Next/Finish, Skip Tour, close, and a progress indicator. Do not trap the user in a tour. If a route or target is unavailable, skip that step safely or show a non-blocking explanation. Test the route transitions and missing-target behavior. Respect keyboard navigation and reduced motion.

Do not use decorative artwork as a substitute for highlighting the actual interface. The artwork supports the copy; the tour itself must identify the live page elements.

## F. Artwork integration

The package includes the artwork in `illustrations/` and the exact page mapping in `illustrations/manifest.json`. Copy the assets into a public folder such as `web/public/help/illustrations/`. Prefer the descriptive PNG filenames for runtime usage; retain SVG originals in the repository if useful. Do not use the `reference-only/` concept boards as production screenshots; those boards contain illustrative mock UI and example text.

Use each illustration for its matching guide. Provide helpful alt text, set decorative images to empty alt text when the same information is already conveyed, and ensure they scale responsively without distorting.

## G. Recommended code organization

Adapt to the actual repo conventions, but keep concerns separated. A reasonable structure is:

```text
web/src/features/help/
  helpContent.ts        # route matcher + guide content + illustration path
  HelpCenterPage.tsx    # searchable page guide directory
  ContextualHelp.tsx    # question mark + responsive page-help panel
  WelcomeModal.tsx      # first-login modal
  GuidedTour.tsx        # route-aware live UI tour
  onboardingStorage.ts  # versioned per-user browser preference helpers
  HelpProvider.tsx      # shared onboarding/help/tour state
```

Do not duplicate the guide copy inside each page component. Avoid bloating `AppShell` with all help text. Keep UI pieces reusable and testable.

## H. Styling and accessibility

- Match the active VANE brand colors and existing dashboard design system. The uploaded snapshot showed a forest/moss green, cream/sand, muted clay palette; verify the live tokens before using them.
- Use small, restrained `?` controls; avoid large attention-grabbing banners.
- Use the existing modal, drawer, button, card, typography, and spacing primitives.
- Ensure responsive mobile layout and scrollable help content.
- Support focus management, visible focus rings, Escape dismissal, accessible labels/roles, and sensible focus restoration.
- Respect `prefers-reduced-motion`.
- Keep tour overlays from hiding destructive controls or critical errors.
- Do not show fake metrics, users, records, model scores, version strings, or activity data.

## I. Non-goals / safety boundaries

Do not alter:
- FastAPI routes, authentication/password hashing, JWT policy, server-side authorization, or user roles.
- MongoDB records, production data, upload files, or database schemas.
- DINOv2, classifier training, feature caches, model versions, AI inference, or Android bundled model assets.
- Android field workflows, GPS, offline map, navigation, local Room data, or sync behavior.
- APK publishing, QR destination, hosting, Render/Atlas configuration, Docker services/volumes, DNS, or production deployments.
- Any Museum App source, data, containers, volumes, or hosting resources.

This task is a web education feature only. Do not deploy to production, modify production data, or run destructive database/Docker commands.

## J. Tests and verification

Add or update focused tests for:
- Modal only appears for an authenticated admin with no prior onboarding state.
- Field Tester and logged-out users do not see it.
- `Explore on My Own`, `Skip for Now`, close/Escape, `Don't show this again`, tour completion, per-user isolation, and replay behavior.
- Every listed route maps to the correct guide; route precedence works; mobile query tabs map to correct help.
- Every admin route exposes a working contextual help button.
- Help Center guides can be searched/opened and the introduction can be replayed.
- Tour forward/back, skip/finish, cross-route navigation, missing targets, and keyboard behavior.

Run the web tests, TypeScript typecheck, and production build using the actual scripts from `web/package.json`. At minimum, try:

```bash
cd web
npm test
npm run typecheck
npm run build
```

Report exact commands/results, files changed, any dependency added and why, and anything not verified. Do not claim tests passed unless they actually passed. Preserve all existing functionality.

## Final acceptance checklist

- First-login welcome appears at the correct time and only to eligible users.
- Start tour, Explore, Skip for Now, Don't show again, and replay work as specified.
- A small `?` control is visible and functional on every admin page.
- Help content is different and accurate for every route/tab.
- Central Help Center is reachable from the sidebar.
- Guided tour highlights real controls and navigates safely between pages.
- All page illustrations are loaded from the supplied assets.
- Help copy/assets are centralized and maintainable.
- Tests, typecheck, and production build are run and reported honestly.
- No backend, data, AI, Android, deployment, or Museum resources are changed.
