# Mobile implementation status

Updated: 2026-11-23 (help confirmation, build 43)
Repository: `C:\CAPSTONE.2`
Branch: `feature/local-model-console`
HEAD: `fa272e0` (no commits made; pre-existing user changes untouched)

## Delivered APK

- Path: `C:\CAPSTONE.2\VANE.apk`
- Size: 226,498,797 bytes
- SHA-256: `8edcdb5cfa99422da2d5ce410a531ba5925bf731c646877054c1f440645f8c41` (identical to the Gradle release output)
- Package `com.geotree.app`, versionCode **43**, versionName **0.8.5**, release variant, signed with the established distribution certificate `071b9904d58bd907b6bfb5520555d55f31f29b2b7436b3218067d827efe43321`
- Build: `./gradlew.bat :android:app:assembleRelease -Pgeotree.signingProperties=C:/Users/Admin/GeoTreeSigning/geotree-distribution-signing.properties -Pgeotree.versionCode=43` → BUILD SUCCESSFUL (includes `verifyReleaseBaseUrl` and `verifyLeafModel`)
- Bundled model unchanged: `dinov2_vits14` v15, backbone `58f899dc…`, head `58958009…`, class order Healthy / Spotting / Powdery Mildew.
- The previous v41 APK is preserved at `artifacts/archive/previous-mobile-builds/VANE-v41.apk` (SHA-256 `144f798b…`), and the previous v42 UI-revision APK at `…/VANE-v42.apk` (SHA-256 `df8d9003…`).

## Screens and files changed

| Area | Change |
|---|---|
| `GeoTreeNavHost.kt` | Home label, tab stack resolution, Leaf condition route, auth-gated startup routing |
| `feature/navigation/TopLevelTab.kt` (new) | Tab ownership and the pure `tabActionFor` decision |
| `feature/help/ContextualHelp.kt` (new) | One header help icon and contextual modal for every screen |
| `LeafConditionGuideScreen.kt` | Compact three-row list with thumbnails and chevrons |
| `LeafConditionContent.kt`, `LeafConditionDetailScreen.kt` (new) | Educational copy and dedicated detail pages |
| `SettingsScreen.kt`, `SyncRowState.kt` (new) | Compact row layout and truthful sync states |
| `DashboardScreen.kt` | Compact header, two primary actions, shortcut rows, low-emphasis metrics |
| `LocatorScreen.kt` | Help icon in the Map header |
| `SplashScreen.kt`, `SessionStore.kt`, `AuthRepository.kt` | Login-required gate, stored display name, FIELD_TESTER shown as “User” |

## Navigation behavior

- Bottom tabs are exactly **Home / Map / Leaf / Settings**; Home keeps the Dashboard screen.
- Selecting the active tab clears that tab's nested pages. Re-entering Leaf always shows the conditions list, never a saved detail page; Map and Settings keep their own state.
- Home from the Leaf list or a condition page resolves to Home; Back on a condition page returns to the Leaf list; condition pages keep the bottom bar.
- Covered by JVM decision tests in `UiRefinementTest` (no Compose UI test dependency is present, so the real back stack was not exercised instrumentally).

## Help interaction

- The `?` in the Home, Map, Leaf list, Leaf condition and Settings headers now opens only a short confirmation dialog: **Open VANE Help Guide?** / “Would you like to view the step-by-step guide on how to use VANE?” with **Cancel** and **Open Guide**.
- **Open Guide** closes the dialog and pushes the one existing `TutorialScreen` route on top of the current screen, so Back returns to that screen. Repeat taps and the drawer guard (`isTutorialRoute`) prevent a second tutorial entry in the stack. The tutorial content was not duplicated or rewritten.
- **Cancel** closes the dialog and does nothing else. The old per-screen informational help modal is no longer shown from the `?`; only the Settings **Geo-tagging help** row still uses that copy.
- The Settings **How to use VANE** row and the Account **Replay Tutorial** action open the tutorial directly, with no extra confirmation.
- Opening Help does not touch the session, Room records, sync or the model. The tutorial's existing completion flag is untouched apart from the tutorial's own close/finish behavior.

## Settings behavior

- Account header (display name from `/auth/me` when stored, otherwise the email) with role; `FIELD_TESTER` renders as **User** while the stored role/API claims are unchanged.
- One sync row: Synced / Needs sync / Offline / Sign-in required / No trees yet. Sync now appears only for queued work while authenticated; Sign in replaces it when the session needs renewal.
- Map source row: offline PSAU by default (unset preference parses to offline). A three-dot menu offers **Use online map**, which requires the confirmation dialog and changes nothing when cancelled; switching back to offline is immediate.
- Help rows open the existing tutorial, the geo-tagging help modal (with Open Map), and the Leaf guide. Sign out sits at the bottom, asks for confirmation, and clears only the saved session.

## Authentication gate

- No session → Login (Welcome first on a fresh install); valid session → app; expired session → Login with the “Sign in to resume synchronization” notice. Tokens are never bypassed and local records are not deleted.
- Observed on the emulator after installing build 42: application launch resumed `com.geotree.app/.MainActivity` and the UI hierarchy showed the expired-session notice, email/password fields and no bottom navigation.

## Leaf educational content

- Three compact rows plus detail pages with: What it looks like, What it may mean, What to observe, What to record in VANE, When to seek local agricultural advice.
- One shared bottom note; the repeated per-card “Illustration only…” warning is gone.
- Sources recorded in `docs/mobile/LEAF_CONDITION_CONTENT_SOURCES.md` (DOST-PCAARRD tamarind article; Recoletos Multidisciplinary Research Journal 2023 tamarind pathogen study). No treatments, severity thresholds or single-pathogen claims.

## Verification actually run

- `:android:app:testDebugUnitTest` → **272 tests, 0 failures, 0 errors, 0 skipped** (6 new `HelpConfirmationTest` cases: tap opens confirmation only, cancel does not navigate, Open Guide opens the tutorial once, repeated taps/confirms stay single, confirm without a dialog is inert, tutorial-route detection).
- Release build and APK identity/signature/in-APK model checksums verified.
- `adb install -r VANE.apk` on `emulator-5554` → Success; package reports versionCode 42 / versionName 0.8.5; no fatal exceptions in logcat.
- Docker status and login/sync/registration: see the run log below.

## Not verified / limitations

- Home, Map, Leaf list/detail and Settings were not visually exercised with an authenticated account, because no authorized account credentials were available; the auth gate was verified on-device, the post-login screens by code and unit tests.
- Tab/back-stack behavior is covered by pure decision tests, not instrumented navigation tests.
- Docker-backed backend health, login, sync and registration were not run without credentials and a running local backend.

## Home botanical redesign (2026-11-23)

- Scope: Home only. Before editing, inspected the current branch/status and Home diffs, repository/mobile instructions and status, Android route graph, Home state/ViewModel, shared theme/components, tree photo component, help confirmation/tutorial flow, screen source inventory, tests, Gradle build setup, and the supplied illustration pack. Existing staged, unstaged and untracked changes were preserved.
- Home data and routes: registered-tree count and recent trees come from the existing Room-backed `TreeRepository` flow; unsynced assessment counts come from `LeafAssessmentRepository.observeUnsyncedCount()`; sync presentation combines both queues with worker activity and session state; GPS reflects device permission/location state. Home does not claim a synced state while either queue has work. Geo-tag, global Assessment History, Map, Leaf, Tree Details, re-auth and the existing help confirmation → tutorial callbacks remain wired to their current routes.
- Changed files: `DashboardScreen.kt` (Home layout and existing assessment queue flow), `DashboardUiState.kt` (pending-aware Home sync presentation), `DashboardViewModel.kt` (combine the existing assessment queue into Home state), `DashboardViewModelTest.kt` (assessment-waiting coverage), `android/app/src/main/res/drawable-nodpi/vane_home_tamarind_tree.webp` (single supplied transparent illustration), and this report.
- Home now has the VANE header and help affordance, a live tree-count overview with a decorative fitted illustration and zero-tree invitation, concise GPS/sync indicators, two clear workflow buttons, compact Map/Leaf shortcuts, and up to three real recent-tree rows. No shared theme, other screen, backend, model, session or navigation behavior was changed.
- Asset: chose the supplied lossless WebP, 1200 × 820 RGBA with alpha range 0–255; packaged at `res/drawable-nodpi-v4/vane_home_tamarind_tree.webp`. The debug APK includes it (1,282,812 bytes).
- Build/tests: `./gradlew.bat :android:app:testDebugUnitTest :android:app:assembleDebug` → **BUILD SUCCESSFUL**; **273 tests, 0 failures, 0 errors, 0 skipped**. Dashboard ViewModel tests cover Room count/recent-record binding, GPS state, pending trees, pending assessments, sync-running and sign-in-required state. Compose callback taps were not instrumented (no Compose UI test dependency is configured).
- APK: `C:\CAPSTONE.2\android\app\build\outputs\apk\debug\app-debug.apk`, debug variant, 233,016,967 bytes, SHA-256 `755d417c11457be23d4dbc85b6c91fe158701a5b1cea2f6f4cc7a5de54ffbacc`; package `com.geotree.app`, versionCode 16, versionName 0.8.5. It was not copied to or used to replace the root APK.
- Emulator: `emulator-5554` was connected but showing the launcher, not Home. No app launch, install, sign-in, data change or reset was performed. Updated Home screenshot/actual-device visual verification: **NOT RUN**.
- Remaining limitation: visual spacing and tap behavior have source/build coverage only until an already authenticated Home session is available on-device.

## Home orchard hero emulator verification (2026-11-23)

- Resumed the existing Home edits and added the supplied orchard image as the Home hero artwork; no other screen or shared navigation code was changed.
- `:android:app:compileDebugKotlin --console=plain --stacktrace` → exit 0. One initial compile identified a missing `background` import; added it and the subsequent compile succeeded.
- `:android:app:testDebugUnitTest --console=plain --stacktrace` → exit 0; XML reports: 273 total, 273 passed, 0 failed, 0 errors, 0 skipped.
- `:android:app:assembleDebug --console=plain --stacktrace -Pgeotree.versionCode=45` → exit 0.
- Installed base APK was pulled from the exact `pm path` location (232,812,926 bytes). Its signing SHA-256 and the new APK signing SHA-256 both equal `071b9904d58bd907b6bfb5520555d55f31f29b2b7436b3218067d827efe43321`.
- `adb install -r` → **Success** on `emulator-5554`. Installed package remains `com.geotree.app`, versionCode 45, versionName 0.8.5. No uninstall or data clear was used; in-place update preserved application data.
- Launched `com.geotree.app/.MainActivity`; Home was reached. Screenshot: `docs/mobile/screenshots/home-redesign-installed.png` (1,156,219 bytes). The actual screen showed the orchard hero, real local tree count (13), GPS available, current sync state (Syncing…), action buttons, recent Room records and bottom tabs. Scrolled the screen and returned to the top; bottom navigation remained visible and the list is scrollable.
- Assessment History, Map and Leaf callbacks remain connected to existing routes in `GeoTreeNavHost.kt`; those destinations were not opened during this visual check.
- Final APK SHA-256: `F1352EB29271F631B226EFFC087B2725C5CC1E002D83C33677EC680A1CFA247C`.

## Home lower-section illustration redesign (2026-11-24)

- Preserved the existing orchard hero and Home data/navigation flows. Replaced the two separate GPS/Sync lines with one truthful status strip; placed Geo-tag and Assessment History side by side; added individual full-width illustrated Map and Leaf shortcuts; kept recent Room-backed tree rows and the existing bottom navigation.
- Data: Room tree counts/recent rows via `TreeRepository`; GPS from the existing permission/location state; sync from tree status counts, `LeafAssessmentRepository.observeUnsyncedCount()`, tracker and session state. No sample data added. Existing routes remain in `GeoTreeNavHost.kt`.
- Runtime art: `vane_home_hero_orchard.webp`, `vane_home_open_map_banner.webp`, and `vane_home_leaf_conditions.webp` in `android/app/src/main/res/drawable-nodpi/`. The latter two are decorative shortcuts only; clicks call the existing Map/Leaf destinations.
- Changed this iteration: `DashboardScreen.kt`, the two new drawable resources `vane_home_open_map_banner.webp` and `vane_home_leaf_conditions.webp`, `docs/mobile/screenshots/home-redesign-installed.png`, and this status report. Existing orchard asset and pending-assessment ViewModel/state changes were retained.
- Compile: `:android:app:compileDebugKotlin --console=plain --stacktrace` → exit 0 (after adding the missing Compose background import).
- Tests: `:android:app:testDebugUnitTest --console=plain --stacktrace` → exit 0; XML report count 273 passed, 0 failed, 0 errors, 0 skipped.
- Build: `:android:app:assembleDebug --console=plain --stacktrace -Pgeotree.versionCode=46` → exit 0. APK `android/app/build/outputs/apk/debug/app-debug.apk`, package `com.geotree.app`, versionCode 46, versionName 0.8.5, SHA-256 `2be506841e17f9525c2704afeef88dc509482e4b809637b90a727fddaca7e009`.
- Emulator: installed version 45 was updated in place to version 46 on `emulator-5554`; `adb install -r` returned Success. No uninstall or data clear. The installed activity launched to Home. Screenshot captured from the running emulator at `docs/mobile/screenshots/home-redesign-installed.png` (1,258,275 bytes). Visual review confirmed the orchard hero, real count 13, GPS Available, current Synced state, side-by-side actions, two illustrated rows and bottom tabs. Recent rows continue below the fold and the Home list scrolls.
- Existing routes for Geo-tag, Assessment History, Open Map, Leaf Conditions, Help and tree details were retained. Destination tap-through was verified from source wiring, not by opening each destination in the emulator.

## Home visual polish (2026-11-24)

- Refined only `DashboardScreen.kt`: sage status strip now has circular GPS/sync icon wells, a divider, labels and state-dependent check/error/progress marks; Open Map now blends its landscape artwork across the banner's right side with a left fade; Leaf Conditions keeps a matching botanical row. Existing hero, action pair, routes, recent records and navigation remain.
- Added no dependencies and changed no data/business logic. Runtime art remains the provided WebP files in `drawable-nodpi`.
- Build: `:android:app:assembleDebug --console=plain --stacktrace -Pgeotree.versionCode=47` → exit 0. APK package `com.geotree.app`, versionCode 47, versionName 0.8.5, SHA-256 `ce3f542fad1dde2cb4a0c72a809c29b3c8ad61b6bad89e6a2d1255ea7fbd9eb1`.
- Installed in place on `emulator-5554` after verifying version 46 and the existing debug signing identity; ADB returned Success. Launched to Home and inspected the captured screen. GPS Available and Synced were displayed from current state. Banner art and status row fit without horizontal clipping; Home scroll was exercised and bottom navigation stayed fixed. Screenshot: `docs/mobile/screenshots/home-redesign-installed.png`.
- Tests: **NOT RUN** for this visual-only polish pass.

## Home botanical background (2026-11-24)

- Added `android/app/src/main/res/drawable/home_botanical_background.xml`, a Home-only scalable vector overlay with faint corner/edge leaves and layered sage curves. Placed it behind the existing Home `LazyColumn`; existing cream theme remains the base and bottom navigation is outside the layer.
- No Home components, data, routes, or non-Home screens were rearranged or changed.
- Build: `:android:app:assembleDebug --console=plain --stacktrace -Pgeotree.versionCode=48` → exit 0.
- Installed version 48 in place on `emulator-5554`; screenshot reviewed at `docs/mobile/screenshots/home-botanical-background.png`. The hero and cards remain clear, background stays at edges and lower landscape, and bottom navigation retains its solid surface.
- Debug APK SHA-256: `b1992f70088fc27ea22c11eecade3c32217749425eba30d3d6046baaa0a50aa5b`.
- Tests: **NOT RUN** for this background-only change.

## Leaf Conditions visual guide redesign (2026-11-24)

- Scope: the Leaf Conditions list and its three existing detail routes only. Read the complete `VANE_LEAF_CONDITIONS_IMPLEMENTATION.md`, `.agents/skills/mobile-android-design/SKILL.md` and its Compose guidance, repository `AGENTS.md`/`CLAUDE.md`, README sections relevant to mobile/Leaf, current source and source notes, routes, tests, Gradle configuration, supplied asset README/art, and reference screenshots. Existing Git changes were preserved.
- Source scan: `LeafConditionGuideScreen` is the Leaf tab root; `LeafConditionDetailScreen` is shared by the existing `leaf_condition/{condition}` routes. `LeafGuide` is the shared in-app content source for Healthy, Spotting and Powdery Mildew. `GeoTreeNavHost` continues to resolve the same stable keys and callbacks. Help still uses the existing Leaf Help topic and tutorial callback; bottom navigation remains hosted outside the Leaf pages.
- Updated the already-present, untracked Leaf guide/content/detail source files in place. List now has an educational introduction, compact fitted tamarind-leaf hero, three illustrated tappable condition cards and a short interpretation note. Detail pages share the condition illustration hero and the same five structured sections: Visible characteristics, Distinguishing signs, What to examine, What to document, and Interpretation. Palette and surfaces are local to Leaf; no shared theme or non-Leaf screen was changed.
- Removed the previous local-agricultural-advice copy and treatment-related wording, which the brief excludes. Copy remains descriptive and explicitly says image/model appearance is not a confirmed diagnosis. Cause wording stays qualified in line with `docs/mobile/LEAF_CONDITION_CONTENT_SOURCES.md`; the guide does not add treatment claims, severity, or new capture fields.
- Supplied transparent PNGs were verified at 1500�759 (hero) and 512�512 (condition artwork), then added without overwriting existing same-named user artwork: `android/app/src/main/res/drawable-nodpi/leaf_guide_hero.png`, `leaf_condition_healthy.png`, `leaf_condition_spotting.png`, and `leaf_condition_powdery_mildew.png`. Images retain alpha and use `ContentScale.Fit`.
- Changed files for this milestone: `LeafConditionContent.kt`, `LeafConditionGuideScreen.kt`, `LeafConditionDetailScreen.kt` (all existed as untracked files before this work and were edited in place); `android/app/src/test/java/com/geotree/app/feature/ui/UiRefinementTest.kt` (section/canonical-route coverage); the four Leaf PNG resources above; and this report. Emulator captures: `docs/mobile/screenshots/leaf-conditions-redesign.png`, `leaf-condition-healthy.png`, `leaf-condition-spotting.png`, and `leaf-condition-powdery-mildew.png`.
- Tests: `./gradlew.bat :android:app:testDebugUnitTest --console=plain --stacktrace` -> exit 0. Existing XML reports: 274 tests, 274 passed, 0 failed, 0 errors, 0 skipped. Coverage includes canonical condition ordering, shared content lookup, route keys, and the structured copy constraints.
- Build: `./gradlew.bat :android:app:assembleDebug --console=plain --stacktrace '-Pgeotree.versionCode=49'` -> exit 0. APK: `android/app/build/outputs/apk/debug/app-debug.apk`, package `com.geotree.app`, versionCode 49, versionName 0.8.5, size 234,734,314 bytes, SHA-256 `4301b1aecc195f07bbc970628018eb6ffff47af060394564e775b43f6a7ba4a4`.
- Signing and install: installed version 48 was verified from its pulled base APK. Installed and new APK certificate SHA-256 fingerprints both equal `071b9904d58bd907b6bfb5520555d55f31f29b2b7436b3218067d827efe43321`. New version 49 is greater; `adb install -r` returned `Success` on `emulator-5554`. The existing app was updated in place; it was not uninstalled or cleared. Launch resumed the signed-in session and the Home screen still showed the existing 13 locally saved trees.
- Emulator visual verification: opened the Leaf list and each of the three details, confirmed correct headings/art/copy, returned with the existing Back control, and verified Help opens its confirmation dialog (then cancelled). At 360 dp width, cards and detail text wrap without horizontal clipping; tested the list at 1.3� font scale and restored the emulator to 1.0�. Scrolled a detail to the end; the interpretation note remained above the fixed bottom navigation. Screenshots above are captures from the actual running emulator, not mockups.
- Content limitation: the local source note supports the stated caution around multiple possible leaf-spot causes and reported powdery mildew, but does not substantiate a pathogen diagnosis from appearance. The screen intentionally keeps scientific distinctions at the visible-symptom level; further condition-specific claims would need approved references.

## Leaf Conditions premium field-guide redesign (2026-11-25)

- **Scope and design guide:** Read `VANE_LEAF_CONDITIONS_PREMIUM_KIT/VANE_LEAF_CONDITIONS_PREMIUM.md` completely and read `.agents/skills/mobile-android-design/SKILL.md` plus its Compose, theming, navigation and detailed guidance before editing. Applied its Compose/Material 3, accessible touch-target, semantic description and state-hoisting guidance with the brief's Leaf-local botanical palette. Home, Map, Settings, shared theme and navigation host were not edited.
- **Source and navigation:** Inspected the Leaf overview/detail screens, `LeafGuide` condition copy, shared `HelpIcon`, app theme/components, route graph, Leaf content tests, supplied asset pack and mobile build configuration. `GeoTreeNavHost` still uses the same `leaf_guide` and `leaf_condition/{condition}` routes, same `LeafCondition` keys, callbacks, help-to-tutorial flow and shell-owned Leaf bottom tab. The detail screen remains data-driven and shared across the three conditions. Existing sourced observation copy and interpretation caveats remain in `LeafGuide`; the requested Healthy wording and all three brief-provided concise card descriptions are present. No new diagnosis, cause, treatment, severity or agricultural advice was added.
- **Design implementation:** Replaced the illustration-only Leaf overview hero with the supplied hand-held tamarind leaf/orchard image, photo thumbnails on the three stacked condition cards, restrained forest overlay, shared ivory/sage surfaces, icon-led sections, consistent rounded crops and the field-observation disclaimer. Reworked the one shared detail layout to show the matching field image, an `Illustrative field image` caption, condition summary and existing structured source text. Added photo descriptions and retained the existing 48dp-or-larger interactive card/header targets. Optional full-page background was not used, keeping long text on an even, high-contrast ivory surface.
- **Changed files:** `LeafConditionContent.kt`, `LeafConditionGuideScreen.kt`, `LeafConditionDetailScreen.kt`, `android/app/src/test/java/com/geotree/app/feature/ui/UiRefinementTest.kt`, this status file, and five new resources under `android/app/src/main/res/drawable-nodpi/`.
- **Supplied assets integrated:** `leaf_field_hero.jpg` (from `tamarind_orchard_handheld_leaf_hero.jpg`), `leaf_field_healthy_thumbnail.jpg` (from `condition_healthy_leaf_field_thumbnail.jpg`), `leaf_field_healthy.jpg` (from `condition_healthy_handheld_leaf.jpg`), `leaf_field_spotting.jpg` (from `condition_spotting_handheld_leaf.jpg`), and `leaf_field_powdery_mildew.jpg` (from `condition_powdery_mildew_handheld_leaf.jpg`). Original JPGs in the kit were preserved. The optional background, extra tree reference, icon SVGs and reference screenshots were not copied to runtime resources. The field images are presented as illustrations and are not treated as scientific evidence.
- **Tests/build:** `./gradlew.bat :android:app:testDebugUnitTest :android:app:assembleDebug --console=plain` -> **BUILD SUCCESSFUL**; **274 tests passed, 0 failed, 0 errors, 0 skipped**. Focused assertions cover canonical condition order, three exact card descriptions, route lookup and both condition photo resources. The installable emulator build `./gradlew.bat :android:app:assembleDebug --console=plain '-Pgeotree.versionCode=50'` -> **BUILD SUCCESSFUL**.
- **Emulator:** On `emulator-5554`, installed versionCode 50 in place over versionCode 49; ADB returned `Success`, package `com.geotree.app`, versionName `0.8.5`. No uninstall, data clear, sign-in or account change was performed. Temporarily set display to 945x2100 at 420 dpi (360dp wide) and font scale 1.3; verified all three condition cards and each detail route, help confirmation, back navigation, Leaf tab selection, scrolling and that the last disclaimer remains above the fixed bottom bar. Restored the emulator to physical 1080x2400 and font scale 1.0 afterward. No fatal app exception was found in the inspected logcat tail.
- **Captured emulator screenshots:** `docs/mobile/screenshots/leaf-premium-overview.png`, `leaf-premium-overview-bottom-large-text.png`, `leaf-premium-healthy.png`, `leaf-premium-healthy-large-text.png`, `leaf-premium-spotting.png`, `leaf-premium-powdery.png`, and `leaf-premium-detail-bottom-large-text.png`.
- **Visual limitation:** The supplied field imagery is used as illustrative prototype art as directed by the brief, not as verified disease examples. Keep the caption and replace these assets with reviewed orchard photography before presenting them as documentary field evidence. Home, Map, Settings, authentication, APIs, data and model behavior remain outside this change.

### Final condition-marker build (2026-11-25)

- Final code also adapts the kit's `icon_leaf.svg`, `icon_spotting.svg`, and `icon_powdery_mildew.svg` motifs into `android/app/src/main/res/drawable/leaf_marker_healthy.xml`, `leaf_marker_spotting.xml`, and `leaf_marker_powdery_mildew.xml`. All three are small neutral condition identifiers on the overview cards.
- Superseding the interim versionCode 50 build above, final command `./gradlew.bat :android:app:testDebugUnitTest :android:app:assembleDebug --console=plain '-Pgeotree.versionCode=51'` completed successfully. Test reports: 274 passed, 0 failed, 0 errors, 0 skipped. APK size 236,411,849 bytes; SHA-256 `76BDA9F78F2842D90F315F606E08D5C14C2BEAFA54A3BC6750AC7EB9D9DF90AE`.
- Installed versionCode 51 over versionCode 50 on `emulator-5554` with ADB `Success`; existing session and data were retained. Final 360dp screenshot `docs/mobile/screenshots/leaf-premium-overview.png` confirms the three photo cards and distinct leaf, spotting, and powder markers. Emulator display and font scale were restored to 1080x2400 and 1.0.

## Settings, tutorial and Leaf visual redesign (2026-11-25)

- Read .agents/skills/mobile-android-design/SKILL.md and the complete implementation guide, README and implementation prompt in VANE_SETTINGS_TUTORIAL_REDESIGN_KIT. Inspected the supplied reference screens and asset previews, including all 18 supplied icon designs, five tutorial illustrations/photos, three botanical backgrounds and four field photos.
- Settings now uses the supplied botanical background, a single expandable account panel and inline email/created fields. Email and role come from the stored session; account creation time is not exposed by the current session/profile contract, so the UI truthfully says Not available. Sync still comes from the local tree and assessment queues, worker and session state. GPS status uses the existing location permission and device-location service state. Map source selection and confirmation behavior are retained. Help has one How to use VANE row; Sign out remains a separate confirmed action.
- Reworked the existing five-step tutorial into: Enable GPS; Reach and tag your tree; Find your tree on the map; Assess a leaf; Sync when online. Copy separates GPS fixes from map tile coverage, explains local-first tree saving, names the three existing classifier labels and keeps the AI-indicator/not-diagnosis caveat. The kit illustrations are marked as illustrative. No new route, backend, persistence or dependency was added.
- Leaf overview keeps its existing hero and all three existing condition destinations, removes the repeated disclaimer strip, applies the supplied botanical background and uses the supplied Healthy, Spotting and Powdery Mildew field photographs. The three detail pages use the same photo set/background and equal horizontal gutters; all existing educational content and the not-a-diagnosis note remain.
- Supplied PNG resources were added under android/app/src/main/res/drawable-nodpi/; condition labels, data sources, routes, authentication, Room/offline data, GPS capture, sync, Map and Home behavior were not changed.
- Focused verification: ./gradlew.bat :android:app:testDebugUnitTest :android:app:assembleDebug --console=plain -Pgeotree.versionCode=52 -> BUILD SUCCESSFUL; JUnit XML aggregation: 274 tests, 0 failures, 0 errors, 0 skipped. This is the JVM unit suite; no instrumentation test task was run.
- APK: android/app/build/outputs/apk/debug/app-debug.apk, debug variant, 239,126,677 bytes, SHA-256 BAAC274EDC96567B16932FF4A101CB9774415EA9A958159A06DB2913B2493664. Installed in place on emulator-5554 with adb install -r -> Success. Installed package com.geotree.app, versionCode 52, versionName 0.8.5. The versionCode override was build-only; checked-in app version defaults were not changed.
- Emulator screens were opened and inspected for collapsed/expanded Settings, each tutorial step, the Leaf overview and all three condition details. Captures are in docs/mobile/screenshots/: settings-redesign-installed.png, settings-account-expanded.png, tutorial-step-1-gps.png, tutorial-step-2-tree.png, tutorial-step-3-map.png, tutorial-step-4-assess.png, tutorial-step-5-sync.png, leaf-overview-redesign-installed.png, leaf-detail-healthy-redesign-installed.png, leaf-detail-spotting-redesign-installed.png and leaf-detail-powdery_mildew-redesign-installed.png. At capture time Settings displayed Synced and GPS location access available; account email was read from the existing session.
- Final emulator observation after the visual run: the app displayed its Sign in screen. No credentials were entered and no app data was cleared. This run did not establish why that route appeared; the session/auth flow source was not changed.
- Repository remained at C:\CAPSTONE.2, branch feature/local-model-console, HEAD fa272e0f5d0833aa9157e9bc35c7d494211d4345. The initial worktree already contained extensive staged, unstaged and untracked work outside this task; it was preserved. No commits were made.


## Guided tutorial navigation refinement (2026-11-26)

- Follow-up request changed the tutorial from a five-card list back to five separate guided screens. `TutorialScreen.kt` keeps the shared `tutorial?firstRun={firstRun}` route and existing `onExit` / `onComplete` callbacks used by first-run onboarding and Settings Help. `rememberSaveable` preserves the current step across recreation.
- The sequence is Enable GPS, Go to the Tree, Find on Map, Capture a Leaf, and Sync Your Data. Each screen shows `N of 5`, five updating segments, Skip, one large step illustration, heading and description. Next advances one step, the Back button is shown on steps 2-5, and step 5 uses Finish. Android Back returns one step and exits from step 1. Navigation is bounded at steps 1 and 5.
- Offline and sync copy was checked against the existing implementation: `TreeRepository.createTree` validates and inserts the tree into Room as PENDING without a network call; `LeafAssessmentRepository.start` inserts its record in Room and runs the bundled on-device classifier. `TreeSyncWorker` requires a connected network, while `SyncEngine` requires a valid signed-in session and healthy backend, pushes trees before assessments, and keeps local records when a sync attempt fails. The step 2 description says a tree record saves locally without internet; the Offline Ready note explains local-first records, on-device leaf checks, and the network/sign-in sync requirements. Step 5 directs users to Sync Status for the actual result.
- Added the five supplied step JPEGs to `android/app/src/main/res/drawable-nodpi/` as `vane_tutorial_step_01_enable_gps.jpg` through `vane_tutorial_step_05_sync_data.jpg`, plus `vane_tutorial_botanical_background_reference.jpg`. Step 5 uses the supplied simple sync/server/check illustration. No GPS, storage, synchronization, authentication, route, or unrelated screen logic was changed.
- Focused verification: `./gradlew.bat :android:app:testDebugUnitTest --tests com.geotree.app.feature.tutorial.TutorialContentTest :android:app:assembleDebug '-Pgeotree.versionCode=53'` -> **BUILD SUCCESSFUL**; tutorial test report: 5 tests, 0 failures, 0 errors, 0 skipped. Tests cover exact step order and copy, route variants, offline wording, and next/back bounds.
- APK: `android/app/build/outputs/apk/debug/app-debug.apk`, debug build, 240,254,333 bytes, SHA-256 `024C4D4A3EDDFC8402C9A680DF2376DE4E5994C5F5F28DBA4EE118BA1C665748`. Installed in place on `emulator-5554` with `adb install -r` -> **Success**; installed package `com.geotree.app`, versionCode 53 (build-only override), versionName 0.8.5. No app data was cleared.
- Emulator: captured and visually inspected all five separate portrait screens at 1080x2400: `docs/mobile/screenshots/tutorial-step-1-gps.png`, `tutorial-step-2-tree.png`, `tutorial-step-3-map.png`, `tutorial-step-4-leaf.png`, and `tutorial-step-5-sync.png`. Next and progress updates, the step 2 Back button, Android Back from step 2, Skip, and Finish returning from step 5 were exercised. A 1.3 font-scale step 2 preview was scrolled; the fixed Back/Next controls stayed visible and the remaining Offline Ready copy could be reached. A smaller portrait viewport was also previewed. Emulator size, font scale, and rotation settings were restored to 1080x2400, 1.0, and their original values afterward.
- No Compose instrumentation test task was run; interaction checks above were performed manually on the emulator. Existing tutorial route callers in Settings and first-run onboarding remain shared.

## Leaf condition detail spacing polish (2026-11-26)

- Read `.agents/skills/mobile-android-design/SKILL.md` and inspected the shared Compose detail screen and all three condition routes before editing. Updated only `LeafConditionDetailScreen.kt`: the condition title remains in the app bar and was removed below the hero; the `TAMARIND LEAF GUIDE` eyebrow and existing summaries remain. Added consistent 20dp outer content spacing, 18dp card insets, 18dp section padding, clearer icon/heading and heading/body gaps, 24sp body line height, and paragraph spacing. Sections remain content-height and scroll naturally. Photos, copy, icons, botanical surfaces, Help/Back, and shell bottom navigation were preserved.
- Build: `./gradlew.bat :android:app:assembleDebug '-Pgeotree.versionCode=54'` -> **BUILD SUCCESSFUL**. Debug APK at `android/app/build/outputs/apk/debug/app-debug.apk` (240,254,333 bytes; SHA-256 `B2D1771A1D48A8A69EC46E5FB9F6EF562755D05C3D8F7BBDDEAA9557594E789A`). Installed in place on `emulator-5554`; package `com.geotree.app`, installed versionCode 54, versionName 0.8.5. Existing app data was retained.
- Emulator visual inspection: Healthy, Spotting, and Powdery Mildew were opened at portrait 1080x2400. Confirmed no duplicate title under the hero; section padding/dividers and paragraphs are readable, cards expand to content, and scrolling keeps the content above the fixed bottom navigation. Captures: `docs/mobile/screenshots/leaf-detail-healthy-spacing.png`, `leaf-detail-healthy-spacing-bottom.png`, `leaf-detail-spotting-spacing.png`, `leaf-detail-powdery-spacing.png`, and `leaf-detail-powdery-spacing-bottom.png`.
- Tests: **NOT RUN**; this focused visual polish request required a build and emulator inspection, and no tests were requested. No Home, Map, Settings, authentication, or backend source was changed.

## Tutorial illustration and responsive layout refinement (2026-11-26)

- Read `.agents/skills/mobile-android-design/SKILL.md` and its referenced detailed Compose guidance. Updated only `TutorialScreen.kt` for this layout refinement. The shared image card now uses 35% of the available tutorial viewport height, bounded to 240-286dp, with `ContentScale.Fit` so all five supplied illustrations preserve their aspect ratio. Added more spacing around the image and description. The header, Skip control, step count and five progress segments remain pinned; step content scrolls independently and returns to the top when Next/Back changes steps. Back/Next/Finish remain fixed above system navigation insets.
- Build and focused tests: `./gradlew.bat :android:app:testDebugUnitTest --tests com.geotree.app.feature.tutorial.TutorialContentTest :android:app:assembleDebug --console=plain '-Pgeotree.versionCode=55'` -> **BUILD SUCCESSFUL**. Tutorial content tests: 5 passed, 0 failed, 0 errors, 0 skipped. Debug APK: `android/app/build/outputs/apk/debug/app-debug.apk`, 240,293,552 bytes, SHA-256 `CA70F20FE1B81C17FCBB153F09CA770D73177A217BD3D61C80932FB881CD4A7E`. Installed in place on `emulator-5554`; package `com.geotree.app`, versionCode 55 (build-only override), versionName 0.8.5.
- Emulator visual checks: captured all five steps at 1080 x 2400 and 1080 x 1920; screenshots are in `docs/mobile/screenshots/` with `tutorial-step-{1..5}-*-illustration-refined.png` and `tutorial-step-{1..5}-*-short-height.png` names. On Steps 4 and 5, the full leaf, phone frame, shutter control, cloud/server, sync icon and checkmark remain visible at both heights. Scrolled long content on compact height and confirmed the pinned Skip/progress header and fixed Back/Next/Finish remain accessible. Skip was exercised and returned to Home. Emulator resolution was restored to 1080 x 2400 at density 420.
- Existing step content, images, tutorial routes, and completion behavior were preserved. No unrelated screens or GPS, offline-storage, synchronization, authentication, or backend code changed.

## Login branding and authenticated tutorial flow (2026-11-26)

- Read `.agents/skills/mobile-android-design/SKILL.md` and inspected startup/session restoration, the Login route, onboarding completion storage, `TutorialScreen`, the post-login transition, and Settings → How to use VANE before editing.
- `LoginScreen.kt` now uses the existing official VANE leaf-and-pin mark and wordmark, removes the orchard photo banner, and keeps the botanical cream background, welcome copy, ivory form card, email/password icons, visibility toggle, loading/error states, and scroll/IME behavior. Added `ic_email.xml` and `ic_lock.xml`. The final portrait capture is `docs/mobile/screenshots/login-premium-refinement.png` at 1080x2400. Keyboard visibility/scrolling and compact-height layout were also inspected on the emulator; its display size was restored to 1080x2400.
- Removed the pre-authentication three-card Welcome route and its separate `OnboardingScreen.kt`; signed-out startup now routes directly from Splash to Login. After successful authentication, the existing post-login transition checks completion for the signed-in email and opens the same `TutorialScreen` directly when needed. Skip and Finish both persist completion and route first-run users to Home. Later sign-ins continue to Home; startup restoration of a valid session still enters Home directly.
- Tutorial completion now uses a normalized account-email key in the existing DataStore. The old device-wide completion key is migrated to the first authenticated account that reads it, then removed; new account completions remain independent. No database/schema, auth API, credential, session, GPS, offline storage, sync, or Settings behavior was changed. Settings continues to open `TutorialScreen` through the existing tutorial route. The five-step component and content were not duplicated or visually changed. Existing emulator captures for the same shared screen remain `tutorial-step-{1..5}-*.png` in this directory; these tutorial images predate this flow wiring.
- Focused flow tests cover LoginViewModel success/failure, signed-out and restored-session routing, per-account completion and legacy migration, and the shared five-step tutorial content/navigation. Full JVM unit suite and build: `./gradlew.bat :android:app:testDebugUnitTest :android:app:assembleDebug --console=plain '-Pgeotree.versionCode=59'` -> **BUILD SUCCESSFUL**; **276 tests passed, 0 failed, 0 errors, 0 skipped**.
- Debug APK: `android/app/build/outputs/apk/debug/app-debug.apk`, 240,239,242 bytes, SHA-256 `E232E3733166AE5B4580C887E3D562040BFD1B85DA6BE5A140CC685A648A2089`. Installed in place on `emulator-5554` with versionCode 59 (build-only override), versionName 0.8.5; no app data was cleared. The checked-in version defaults remain unchanged.
- The restored-session route was observed on the emulator and returned to Home without a login interruption. No live account credentials were entered and no real account was signed out to force the first-login flow. The successful/unsuccessful credential handling is covered by the existing fake-backed ViewModel tests; the five-step screenshots are from the unchanged shared tutorial component. A live first-login -> tutorial -> Home and Settings replay was not exercised in this pass.
- Source files changed: `LoginScreen.kt`, `GeoTreeNavHost.kt`, `SplashScreen.kt`, `MobileOnboardingStore.kt`, and `PostLoginTransitionScreen.kt`; added `ic_email.xml` and `ic_lock.xml`; removed `feature/onboarding/OnboardingScreen.kt`; updated `MobileOnboardingStoreTest.kt`, `SessionRoutingTest.kt`, and `UiRefinementTest.kt`; added the login emulator screenshot above. No production service or endpoint was contacted for verification.
## Production connection, VANEv21 APK and web RBAC (2026-11-26)

- Repository `C:\CAPSTONE.2`, branch `feature/local-model-console`, HEAD `fa272e0`. Pre-existing staged, unstaged and untracked work was preserved; nothing was reset, stashed or cleaned.
- Android release configuration already resolved to the hosted Render API. `android/app/build.gradle.kts` sets `releaseBaseUrl = https://geo-tree.onrender.com`, `verifyReleaseBaseUrl` rejects non-HTTPS/local/retired hosts, and debug builds keep `http://10.0.2.2:8000` for local Docker only. No Android source, manifest, asset or Gradle production endpoint was changed in this pass.

### Delivered APK

- Path: `C:\CAPSTONE.2\VANEv21.apk` (copied from the verified Gradle release output; no earlier `VANEv21.apk` existed)
- Size: 235,085,954 bytes
- SHA-256: `8662fd357327fa52ee4b0b2268a933b47d25586f2a562eff2a2b404890082de0`
- Package `com.geotree.app`, versionCode **60**, versionName **0.8.5**, release variant (`isDebuggable=false`)
- Signed with the established distribution certificate `071b9904d58bd907b6bfb5520555d55f31f29b2b7436b3218067d827efe43321` (`apksigner verify --print-certs`)
- Bundled model unchanged: `dinov2_vits14` v15, class order Healthy / Spotting / Powdery Mildew, embedding 384; backbone SHA-256 `58f899dc…`, head SHA-256 `58958009…`; packaged `assets/leaf_model/manifest.json` matches the source manifest and the Gradle `verifyLeafModel` task passed.
- APK scan: `https://geo-tree.onrender.com` is present in the compiled DEX; no `mongodb://`, `mongodb+srv://`, `10.0.2.2:8000` or `localhost:8000` strings were found. No server secrets are bundled.
- Build: `./gradlew.bat :android:app:assembleRelease -Pgeotree.signingProperties=C:/Users/Admin/GeoTreeSigning/geotree-distribution-signing.properties -Pgeotree.versionCode=60` -> **BUILD SUCCESSFUL**.

### On-device verification

- `ProductionBackendSmokeTest` passed on `emulator-5554` (Medium_Phone AVD) against `https://geo-tree.onrender.com`: compiled base URL assertion, Render health `status=ok`, `service=geo-tree-api`, `database=ok`, and an unauthenticated protected read returned HTTP 401. The test report is written to the app's `files/parity/backend_smoke.json`.
- The smoke test needed a missing `parity` directory created; the test now creates its parent directory before writing the report. This is test-only code, not app behavior.
- Because the installed emulator build used the debug signature, the release APK cannot be installed over it without uninstalling (which would erase app data). The on-device connectivity test therefore used a debug-signed build with versionCode 60 and `-Pgeotree.baseUrl=https://geo-tree.onrender.com`; the release APK was verified statically for identity, signature, bundled model, endpoint and absence of secrets.
- The debug-signed build was installed in place (`adb install -r` -> Success), launched to `com.geotree.app/.MainActivity` (top resumed activity), versionCode 60 / versionName 0.8.5, with no fatal exceptions in logcat.

### Web RBAC

- Backend, enforced server-side on every request (role read from MongoDB, not the client):
  - `/api/v1/admin/users` (list/create/edit/suspend/reset) -> Super Admin only; normal Admin gets HTTP 403 `SUPER_ADMIN_REQUIRED`.
  - `/api/v1/admin/mobile/*` (APK overview, releases, model/dataset profiles, archives) -> Super Admin only.
  - `POST /api/v1/admin/ai/retrain` -> Super Admin only.
  - Local model console training runs, model approval, APK builds/downloads and release downloads -> Super Admin only; dataset curation stays with Admins.
  - Unauthenticated requests still get HTTP 401. Client-supplied role fields are not trusted.
- Frontend: added `RequireSuperAdmin` route guards for `/users` and `/mobile`, an **Access Restricted** panel with shield icon and **Return to Dashboard**, hidden privileged sidebar entries for Admins, and a guarded **Models & Training** tab that hides retraining controls. The normal dashboard and classifier management remain available to Admins.
- The public `/download` page and stable APK link remain public by design so a new phone can install GEO Tree before signing in; they expose only published release files. Admin-facing APK management and release downloads require a Super Admin.

### Verification run

- Backend: `python -m pytest -q` -> **201 passed, 1 skipped** (the skipped test needs the gitignored real 0.8.1 APK).
- Web: `npm run typecheck` -> pass; `npm run build` -> pass; `npm test` -> **53 passed across 13 files**, including 4 new RBAC tests.
- Android: release build pass, instrumented production smoke test pass, debug install/launch pass. JVM unit tests were not rerun in this pass (Android product code was not changed).

### Account verification blocker (not claimed as passing)

- Render is reachable and its `/api/v1/health` returns `database:"ok"`, which confirms the deployed service can query its MongoDB.
- Direct read-only Atlas enumeration from this workstation failed on all three shard hosts with TLS alert 80 (`TLSV1_ALERT_INTERNAL_ERROR`) via both PyMongo and the container's Python. The production account list in Atlas could therefore **not be independently confirmed**, and no migration was attempted.
- The local Docker `geo_tree.users` collection was inspected read-only: 3 active accounts, one each of `SUPER_ADMIN`, `ADMIN` and `FIELD_TESTER`, all with password hashes and the expected emails.
- Production login for Super Admin / Admin / User was **not run**: credentials are not present in the repository or the authorized local test environment, and no accounts or passwords were created, reset or guessed.
- Required manual action: supply the existing production account credentials, or allowlist this workstation's IP for the Atlas cluster, then rerun the login tests and account-presence check. The APK is delivered but the account-login acceptance gate remains **blocked**, not passed.

## Test accounts, platform login restriction and VANEv21 APK verification (2026-11-26, follow-up)

This section supersedes the account-verification status in the preceding section.

### Production database identity

- The deployed Render service is configured by `render.yaml` with `MONGO_DATABASE=geo_tree` and a dashboard-only `MONGO_URI` secret. The stored hosts resolve to **MongoDB Atlas** (`*.mongodb.net`); the API is not using the local Docker database. Live `/api/v1/health` returns `database:"ok"`, confirming Render can query the production store.
- Direct Atlas access from this workstation is **BLOCKED** by the cluster's Network Access List: `mongosh` fails with `TLSV1_ALERT_INTERNAL_ERROR` / SSL alert 80 and explicitly reports that the IP must be allowed. No account records were changed, and no duplicate accounts or database migration were attempted.

### Account reconciliation tool

- Added `backend/scripts/ensure_test_accounts.py`. It is idempotent, targets only `superadmin@gmail.com` (SUPER_ADMIN), `admin@gmail.com` (ADMIN) and `user@gmail.com` (FIELD_TESTER), preserves each existing `_id`/email, never deletes unrelated records, and uses the application's existing bcrypt helper. The password is read from `VANE_TEST_ACCOUNT_PASSWORD` or a hidden prompt and is never stored or printed.
- `--dry-run` against the local `geo_tree` database reported three existing records that would be updated; no write was performed. Production execution requires Atlas Network Access for the workstation, or running the same command from the Render shell with the service's `MONGO_URI`/`MONGO_DATABASE`.
- Required manual correction: allowlist the authorized workstation's IP in MongoDB Atlas (or run the reconciliation command from Render), then run `--dry-run`, `--confirm`, and re-test all three production logins. The production Super Admin and Admin passwords still do not match the owner-supplied test password.

### Platform login restriction (implemented, locally verified)

- `LoginRequest` now carries `platform: "android" | "web"` (default `android` for backward compatibility). `POST /api/v1/auth/login` returns HTTP 403 `WEB_ADMIN_ONLY` with no token when a non-admin account requests a web session. The web portal sends `platform:"web"`; the Android app sends nothing and remains allowed. One user record serves both platforms.
- Existing server-side role checks remain authoritative for all `/admin/*` routes.

Local end-to-end matrix against the updated backend and local `geo_tree` accounts:

| Case | Result |
|---|---|
| Super Admin Android login | PASS, HTTP 200, `SUPER_ADMIN` |
| Admin Android login | PASS, HTTP 200, `ADMIN` |
| User Android login | PASS, HTTP 200, `FIELD_TESTER` |
| Super Admin web login | PASS, HTTP 200 |
| Admin web login | PASS, HTTP 200 |
| User web login | PASS (blocked as required), HTTP 403 `WEB_ADMIN_ONLY`, no token |
| User direct `/admin/dashboard` | PASS, HTTP 403 |
| Admin → `/admin/users`, `/admin/mobile/overview`, `/admin/ai/retrain` | PASS, HTTP 403 `SUPER_ADMIN_REQUIRED` |
| Super Admin → same privileged routes | PASS; `/admin/users` and `/admin/mobile/overview` HTTP 200, retrain reached the service (HTTP 503 `AI_DISABLED`) |

Focused checks after the change: `backend/tests/test_admin_roles.py` **22 passed**; web `login.test.tsx` + `rbac.test.tsx` **7 passed**; web typecheck passed. The full repository suite was not rerun in this follow-up.

### Production login status (Render)

| Account | Android API | Web login | Status |
|---|---|---|---|
| `superadmin@gmail.com` | HTTP 401 `INVALID_CREDENTIALS` | HTTP 401 | **BLOCKED** — Atlas password differs from the supplied test password |
| `admin@gmail.com` | HTTP 401 `INVALID_CREDENTIALS` | HTTP 401 | **BLOCKED** — Atlas password differs from the supplied test password |
| `user@gmail.com` | HTTP 200, `FIELD_TESTER` | Current Render still returns 200 (old backend); updated backend returns 403 locally | **Android PASS; web enforcement BLOCKED pending Render deployment** |

The live `user@gmail.com` token is correctly denied by `/api/v1/admin/dashboard` (HTTP 403). The new backend web restriction is **not active on Render** until the service is deployed; no deployment was performed.

### VANEv21 APK (preserved, re-verified)

- Path `C:\CAPSTONE.2\VANEv21.apk`; size **235,085,954 bytes**; SHA-256 `8662fd357327fa52ee4b0b2268a933b47d25586f2a562eff2a2b404890082de0`.
- `com.geotree.app`, versionCode **60**, versionName **0.8.5**; no `application-debuggable` flag (release variant). Signed with the established distribution certificate SHA-256 `071b9904d58bd907b6bfb5520555d55f31f29b2b7436b3218067d827efe43321` (the keystore's legacy subject is `CN=Android Debug`; the certificate hash matches the prior verified release).
- `https://geo-tree.onrender.com` is present once in `classes2.dex`; no `10.0.2.2`, `localhost:8000`, `mongodb://` or `mongodb+srv://` strings exist anywhere in the APK.
- Bundled `assets/leaf_model/manifest.json` is present with `dinov2_vits14` and the established preprocessing. No Android production code changed in this follow-up, so the verified APK was preserved rather than rebuilt.

### Remaining production actions

1. Allowlist the authorized workstation in MongoDB Atlas (or run the reconciliation script from Render) and correct the Super Admin/Admin passwords.
2. Deploy the backend change to Render with explicit authorization, then verify the live user web login returns 403 `WEB_ADMIN_ONLY`.
3. Re-run live Android/web login checks for all three accounts after steps 1–2.

## Final production reconciliation attempt (2026-11-26)

- Checked for an authorized server-side execution path without exposing secrets: no `RENDER_API_KEY` or Render CLI is available, `render.yaml` defines no deploy hook or one-off job, and no Atlas Admin API keys are configured. The installed MongoDB Atlas CLI is present but reports **not logged in**.
- Therefore the reconciliation script could not be run against production from this environment. Render Shell requires an authenticated dashboard session that is not available here. Production account records were not read, changed, duplicated or migrated.
- The local updated backend still passes the six-case RBAC matrix; no source changed in this final attempt, so those results stand. `VANEv21.apk` remains the verified artifact recorded above.
- Exact owner action: in MongoDB Atlas, temporarily add the authorized workstation's public IP under **Network Access**, then run `backend/scripts/ensure_test_accounts.py --dry-run` and `--confirm` with the production `MONGO_URI`/`MONGO_DATABASE`; remove the temporary IP afterward. Alternatively, run the same commands from an authenticated Render Shell using the service's existing environment variables.
- Deployment remains blocked: there is no authenticated Render deployment path in this environment, and deployment was not requested as an authorized action. After the owner deploys the backend, the live web login must return HTTP 403 `WEB_ADMIN_ONLY` for `user@gmail.com`; only then can production web RBAC be marked active.

## Healthy hero image replacement — VANEv21.1 (2026-11-27)

### Asset change (only change in this pass)

- Source inspected: `VANE_LEAF_CONDITIONS_PREMIUM_KIT/VANE_LEAF_ASSET_PACK/assets/photography/condition_healthy_handheld_leaf.jpg` (1236×905 RGB JPEG, 303,646 bytes). It was caption-free but carried cream rounded corners baked into the pixels (cream `#FAF4E4` fill, ~92px radius on the left corners, plus a thin light line on the right/bottom edges).
- Replacement built by cropping just past those artifacts: `(97, 97, 1228, 808)` → 1131×711 (1.5907:1), JPEG quality 92, optimized, 254,782 bytes. No rescale and no aspect distortion; the hand and every leaflet remain in frame. Verified no cream pixels remain on the image border.
- Replaced resource: `android/app/src/main/res/drawable-nodpi/vane_leaf_field_healthy.jpg`. Filename preserved, so `LeafConditionContent` (thumbnail + `fieldImage`, both `R.drawable.vane_leaf_field_healthy`) needed no change. Previous file backed up to `artifacts/validation/vane_leaf_field_healthy.v20-baked-caption.jpg` (SHA-256 `b4b79d1404d2e82952b6e7f4b93640a9ebb5f8db90d569cafd19011ff3c8d668`).
- New resource SHA-256: `c0e476ba59885b96664c7e0822dfb109753917be103c471267e50d91c855647a`. Packaged into the release APK as `res/SP.jpg`, byte-identical (254,782 bytes) — the replacement is confirmed bundled, not just present in the source tree.
- No other asset, screen, string, endpoint, permission, navigation or Gradle setting was touched. Spotting (`5d68bbe7…`) and Powdery Mildew (`b5542837…`) images are unchanged; both still package byte-identically.

### Emulator verification (`emulator-5554`, Medium_Phone, 1080×2400)

- `adb install -r` over the existing debug-signed build: **Success**; `firstInstallTime` stayed `2026-11-26 21:24:00`, so app data and the restored session were preserved (no uninstall).
- Launched `com.geotree.app/.MainActivity`; the restored session went straight to Home without a new login. No `FATAL EXCEPTION` in the crash buffer or main logcat.
- Leaf → Healthy: the embedded caption is gone; exactly one `Illustrative field image` overlay is drawn by Compose (`LeafConditionDetailScreen.kt` line 206). The healthy thumbnail on the Leaf overview also shows the clean crop.
- Checked at full resolution: no cream/white corner arcs, only the intended 20dp Compose rounded clip; proportions undistorted; hero crop still frames the leaf and hand; page scrolls through all sections.
- Screenshot: `artifacts/validation/healthy-detail-v21.1.png` (1080×2400).
- Because a distribution-signed APK cannot install over the debug-signed emulator build without erasing data, on-device testing used `assembleDebug -Pgeotree.baseUrl=https://geo-tree.onrender.com -Pgeotree.versionCode=60` (same 60 / 0.8.5 identity, production URL, new image verified in that APK). The delivered APK is the distribution-signed release.

### Delivered APK

- Path: `C:\CAPSTONE.2\VANEv21.1.apk` (copied from the Gradle release output; no earlier file existed, so no backup was needed)
- Size: 235,226,790 bytes
- SHA-256: `229f2cabcab6a346f72158068fd24bc58d6f9dea92cab7da8ff2d115f43d9ee6`
- Package `com.geotree.app`, versionCode **60**, versionName **0.8.5**, release variant, non-debuggable (`debuggable` absent from the binary manifest). versionCode/versionName deliberately unchanged.
- Signed with the established distribution certificate `071b9904d58bd907b6bfb5520555d55f31f29b2b7436b3218067d827efe43321` (`apksigner verify --print-certs`).
- Active endpoint `https://geo-tree.onrender.com` present in `classes2.dex`. No `mongodb://`, `mongodb+srv://`, `localhost:8000` or `10.0.2.2` strings. The only retired-host occurrence is `BackendConfig.RETIRED_HOSTS` (the rejection list), not an active base URL.
- Bundled leaf model unchanged (`assets/leaf_model/manifest.json` present; `verifyLeafModel` passed as part of the release build).
- Build: `./gradlew.bat :android:app:assembleRelease --console=plain -Pgeotree.signingProperties=C:/Users/Admin/GeoTreeSigning/geotree-distribution-signing.properties -Pgeotree.versionCode=60` → **BUILD SUCCESSFUL** (1m 59s).
- Rollback: `VANEv21.apk` (235,085,954 bytes, SHA-256 `8662fd357327fa52ee4b0b2268a933b47d25586f2a562eff2a2b404890082de0`) kept untouched.

## Module 3.4.9 — map filters and condition marker colors (2026-12-06)

- Continued the existing implementation on `feature/local-model-console`; no production service was contacted. Local Docker backend, web, and MongoDB were healthy at `http://localhost:8000`, `http://localhost:5173`, and `mongodb://mongodb:27017` (database `geo_tree`). Backend health returned HTTP 200.
- Fixed the Android integration point in `LocatorScreen`: `AppContainer` already created `ConditionStyleRepository`, but the `LocatorViewModel` factory did not pass its cached color flow or refresh callback. The ViewModel consequently kept default colors and used its no-op refresh. The factory now passes `c.conditionStyleRepository.colors` and `c.conditionStyleRepository::refresh`.
- Local API verification: exactly three styles were present. Admin read/update worked; FIELD_TESTER read returned 200 and update returned 403; invalid palette values and extra fields returned 422. Spotting changed from `orange` (`#E07A1F`) to `berry` (`#8A3B5C`), persisted on GET, then was restored to `orange` and confirmed by GET. Healthy stayed `leaf` (`#2E7D4F`); Powdery Mildew stayed `white` (`#FFFFFF`).
- Android was rebuilt as a debug APK, installed with `adb install -r` (no uninstall or storage clear), and retained the existing application data. With local Spotting set to Berry, the emulator made `GET /api/v1/condition-styles` and the Spotting map marker visibly turned Berry. After restoring Orange and relaunching, Android fetched again and the marker returned to Orange. The map showed 15 trees; layer counts were Healthy 2, Spotting 1, Powdery Mildew 1, Unassessed 11. All four layers started enabled.
- Manual emulator interactions: Clear showed 0 of 15; Select All restored all layer checkboxes; full `GEO-TAM-004` search matched one tree; lowercase partial `tam-00` matched seven. Minimum age reduced the results; enabling unknown ages included those records. A combined lowercase Tree Code, minimum age, unknown-age option, Spotting-only layer, and same-day assessment date range applied together and showed 0; Reset Filters restored all 15 trees and default layers. Tree details opened for `GEO-TAM-005`, and Navigate to Tree displayed direct-line guidance with the route line, GPS accuracy and distance. The offline PSAU MapLibre basemap, GPS status/accuracy, sync status, and marker rendering remained visible.
- Focused verification: `LocatorFilterTest` passed 8/8 and `MapFiltersTest` passed 19/19; this includes inclusive age/date bounds, unknown ages/dates, and invalid ranges. `:android:app:assembleDebug` also completed successfully. Full Android and Web suites were not repeated; previous reported results remain historical rather than a result of this pass. Web source did not change.
- Inspected emulator captures in `artifacts/validation/module-3.4.9/`: `map-condition-markers.png`, `map-layer-controls.png`, `map-combined-filters.png`, and `android-updated-marker-color.png`. Additional captures record Clear/Reset, search, age/date controls, tree details, and guidance.
- Limitation: the Web Tags page returned HTTP 200 and the Admin API flow was verified, but a real Chrome UI login/change/save and `tags-color-configuration.png` were not completed. No browser-control tool or existing CDP endpoint was available; the shell execution policy rejected launching an isolated Chrome process. Browser screenshot review is therefore **not verified**. The local API state was restored to Orange, and no test color remains active.
