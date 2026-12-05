# VANE — In-App Tutorial Design and Implementation

## 1. Purpose

Build a real, native, interactive tutorial that teaches a user how to monitor and geo-tag tamarind trees with VANE. This is part of the mobile application, not an external PDF-only guide. It must match the controls and workflows that exist in the shipped app.

The tutorial should feel like a guided walk through the product: short explanations, an uncluttered visual, a clear progress indicator, and simple navigation. It should be useful to a first-time user and easy to replay later.

## 2. Entry points and persistence

### Settings entry

Add a clear Settings item named `How to use VANE` or `App tutorial`, grouped under Help/Support or the most relevant existing section. It must open the tutorial from any authenticated session.

### Optional first-run invitation

After the user's first successful sign-in and after the normal post-login initialization transition, show a small, dismissible invitation. Suggested text:

- Title: `New to VANE?`
- Body: `Take a quick tour of tree tagging, the map, and leaf monitoring.`
- Primary: `Take the tour`
- Secondary: `Not now`

Do not automatically force the five-step tutorial to open. `Not now` goes to the normal dashboard. Do not show the invitation on every sign-in. Save `tutorial_prompt_seen` and/or `tutorial_completed` using the existing Preferences DataStore pattern. Store only a simple boolean/version marker; no PII, no tree data. Do not change Room entities, schema versions, migrations, auth APIs, or sync payloads for tutorial progress.

The Settings entry must always allow replay, even after the first-run prompt is dismissed or the tutorial completed.

## 3. Tutorial format and interaction

Use a five-step, full-screen Compose pager or equivalent guided sequence. Keep the layout scrollable on short screens. Each step should have:

- Step number and total count (for example `2 of 5`).
- A compact progress indicator.
- One clear heading.
- One short explanatory paragraph.
- A relevant illustration or real app element preview.
- `Back` and `Next` actions; final page uses `Finish`.
- A top-right `Skip` action on every step. Never put Skip underneath the main CTA.
- A consistent close/back behavior that returns to the prior app screen safely.

Use a 48dp minimum touch target, meaningful accessibility semantics, readable contrast, and restrained animations. Announce step changes appropriately to accessibility services. Preserve system status/navigation insets. Handle process recreation with a saved current step if the existing navigation/state approach supports it simply; tutorial progress is not required to survive as a database record.

### Optional `Try it` action

A step may have a secondary `Try it` action only when Codex verifies an existing route that implements the feature. It must navigate to the real app screen and leave the tutorial state/back stack recoverable on return. Omit the action if the route is unclear. Do not create a fake screen or fabricate sample data to make the tutorial look interactive.

## 4. The five tutorial steps

The copy below is a starting point. Codex must inspect the actual current screen and adapt any detail that does not precisely match the code.

### Step 1 — Your Trees

**Heading:** `Start with your trees`

**Suggested copy:** `Your dashboard brings together your saved tamarind trees and the quickest ways to tag a new tree or open the map.`

**Visual:** `tamarind_tree_hero.png` with a clean VANE wordmark/mark from the real app assets. A small native illustration of a tree card or dashboard action can be built with Compose, but it must reflect the real current UI.

**Action:** `Try the dashboard` only if it meaningfully navigates; normally Next is sufficient.

### Step 2 — Geo-tag a Tree

**Heading:** `Add a tree location`

**Suggested copy:** `Choose Geo-tag a Tree and follow the on-screen steps to save a tree and its location.`

**Visual:** Use the tree hero or a simple native map-pin/tree motif. Do not create a fake map screenshot.

**Implementation check:** Inspect the actual TagTree screen and view model. Document only verified fields, GPS permission flow, accuracy validation, capture options, validation messages, and save behavior. Do not claim photos are required or that a location is saved if the current flow does not do so.

**Action:** A `Try it` button may route to the existing tree registration screen after checking that back returns to the same tutorial page.

### Step 3 — Tree Map

**Heading:** `Find trees on your map`

**Suggested copy:** `Open Map to view the locations of trees saved on this device. Select a marker to open a tree when that action is available.`

**Visual:** Use a native icon/illustration with a pin and tree, or a real screenshot captured from the running app. Never substitute a generated fake map or fake location pins.

**Implementation check:** Verify marker behavior, offline map state, map permissions, and any route/navigation workflow. Include only behavior actually supported.

**Action:** A `Try the map` button may open the existing map route if verified.

### Step 4 — Leaf and Assessments

**Heading:** `Learn about leaf conditions`

**Suggested copy:** `The Leaf tab is a quick reference for Healthy, Spotting, and Powdery Mildew. To record an assessment, open a tree and use the existing leaf-assessment feature.`

**Visual:** The three transparent cutouts `leaf_healthy.png`, `leaf_spotting.png`, and `leaf_powdery_mildew.png` displayed as small previews, or one large card showing the current step's relevant asset.

**Important distinction:** Leaf is a static, curated knowledge guide containing exactly three entries. It is not classifier administration and does not control the assessment pipeline. The assessment workflow remains the existing feature reachable through its current verified route. Do not expose model/classifier IDs.

**Scientific caution:** Generated artwork is illustrative and not diagnostic photographic evidence. If no validated symptom descriptions exist in project documentation, use only neutral placeholder copy and report that agricultural-specialist review is required.

### Step 5 — Assessment History and Settings

**Heading:** `Review and manage`

**Suggested copy:** `Open a tree to review its saved details and assessment history. Visit Settings for your account, help, and the app's available sync options.`

**Visual:** Native history/list/settings icon composition, or an actual running-app screenshot. Do not invent history entries or sync states.

**Implementation check:** Verify exactly where per-tree history is shown and which settings/account/sync actions are available. Explain only current features and avoid promising background sync unless the status/workflow confirms it.

**Final action:** `Finish` returns to the dashboard (or the launching route if replayed from another screen, if that is the established navigation convention).

## 5. Navigation and architecture guidance

- Inspect the existing `GeoTreeNavHost` and `SettingsScreen` before adding routes/callbacks.
- Use the existing navigation and ViewModel/state conventions. Keep tutorial composables in a feature package such as `feature/tutorial/` if this follows current project structure.
- Do not create a second navigation framework or duplicate feature routes.
- If tutorial is a standalone destination, hide or show bottom navigation consistently with other full-screen flows and preserve the main shell/back stack.
- Add a Settings callback such as `onOpenTutorial` and wire it to the tutorial route.
- When returning from a `Try it` route, return to the current tutorial step, not the beginning, and do not reset the user's map/assessment state.
- Store only tutorial flags/current simple preferences in Preferences DataStore using the app's existing storage pattern.
- Keep the static guide and tutorial content independent of backend/classifier responses.

## 6. Suggested VANE visual treatment

Use the shared `MOBILE_VISUAL_DESIGN_SYSTEM.md`:

- Warm cream page background, evergreen headings, soft leaf-green illustration surfaces.
- Large but restrained artwork area occupying about one-third of the screen, not an oversized full-screen collage.
- Compact step count and progress dots/bar near the top.
- One headline and a short paragraph with generous line spacing.
- Clear primary Next/Finish action at the bottom; Back is secondary.
- Skip is a light secondary action at the upper-right.
- Avoid fake screenshots, heavy gradients, decorative badges on every line, and long blocks of text.

The tutorial can use an editorial botanical layout, but it must remain usable on a 320dp-wide device and with large font settings.

## 7. Acceptance tests

Add appropriate unit/Compose UI tests or update existing tests to verify:

1. Settings displays the tutorial entry and opens the tutorial.
2. The tutorial has exactly five steps and correct progress labels.
3. Next and Back move correctly and do not skip/reorder content.
4. Skip/close exits safely; Skip is in the top-right on every step.
5. Finish returns to the expected app destination.
6. The first-run invitation is shown only when the prompt flag says it should be shown.
7. `Not now` dismisses the first-run invitation and does not show it again on every login.
8. `Take the tour` opens step one.
9. Settings replay works after completion or first-run dismissal.
10. Tutorial can be used offline and does not create/modify tree or assessment records.
11. The Leaf tab remains exactly Healthy, Spotting, Powdery Mildew, while assessment routes and results remain the existing implementation.
12. On a small screen, title/body/controls do not overlap or clip; controls remain accessible.

## 8. Report requirements

In the mobile implementation report, record the actual step copy and verified destinations, when the first-run prompt appears, the stored preference keys, the Settings replay path, all tutorial tests, and any features whose descriptions were omitted because the current app does not support them. Capture screenshots from the real running app, not mockups. Mark unavailable device checks as not run.
