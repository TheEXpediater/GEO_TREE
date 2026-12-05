# Codex Task: Replace the Old VANE Android Logo with the New V-Mark App Icon

I placed `VANE_App_Logo_Pack.zip` in the root of the VANE repository.

The pack contains the isolated emblem extracted from the supplied official VANE logo. The emblem is the **two green leaves forming a V, with the red location pin above them**. The VANE wordmark and tagline have intentionally been removed from the icon asset so the symbol remains recognizable at launcher-icon size.

## Goal

Replace the old Android application logo/icon with the new VANE V-mark. Use this symbol consistently across Android branding surfaces while keeping the full app name readable where appropriate.

## 1. Inspect first

1. Check `git status` and preserve all existing user changes.
2. Inspect the Android project structure, app module, manifest, launcher icon declarations, adaptive icon resources, splash implementation, Compose theme, and all screens that display the old logo.
3. Extract `VANE_App_Logo_Pack.zip` into a temporary directory, inspect its contents, and read its README.
4. Identify the actual launcher resource names and all references to the old logo. Do not assume the module or resource paths.

## 2. Use the supplied V-mark assets

Use these assets from the ZIP:

- `../branding/source/VANE_App_Mark_Transparent.png` — primary transparent emblem. This is the preferred foreground for the Android adaptive launcher icon and for in-app logo placements.
- `../branding/source/VANE_App_Icon_Preview.png` — visual reference on the warm off-white background `#F7F8ED`; use this to check the intended icon appearance.
- 512px copies are provided for previews or smaller usage.

The mark must remain the original emblem: green paired leaves forming a V and a red location pin. Do not redraw it, add text inside it, crop the pin, crop either leaf, or stretch it.

## 3. Replace the Android launcher icon

1. Replace all old launcher icon resources used by the actual Android app.
2. Generate the required Android density variants from the transparent mark at appropriate high quality, or use the project's existing icon generation workflow.
3. Configure the adaptive icon foreground to use the transparent V-mark.
4. Set the adaptive icon background to `#F7F8ED`.
5. Let Android apply its launcher mask. Do not bake rounded corners, drop shadows, a phone mockup, or a second border into the foreground image.
6. Check legacy launcher icon resources as well as adaptive icon resources so older Android versions do not keep displaying the old logo.
7. If the project supports a monochrome themed icon, create a clean single-color version only if it can be produced faithfully. Do not use a multicolor logo as a pretend monochrome asset.

## 4. Replace old logo placements inside the Android app

Find and update every relevant Android branding placement, including where applicable:

- Splash/loading screen.
- First-launch welcome/onboarding screens.
- Login screen.
- Post-login tutorial header or introduction.
- App-level header or navigation branding.
- Any About or app identity section.

Use the isolated V-mark for compact placements. On larger branded screens, pair it with editable UI text such as `VANE` and `Smart Tamarind Care` instead of trying to fit the full wordmark inside the icon.

Keep the brand treatment clean and consistent. The mark should have adequate clear space, preserve its aspect ratio, and remain legible on both light and dark surfaces. Use a suitable surface behind it when needed; do not recolor the supplied mark arbitrarily.

Do not replace leaf-condition illustrations, map markers, GPS indicators, or other functional icons merely because they are icons. Only replace actual old VANE branding/logo assets.

## 5. Preserve existing app behavior and identity

- Do not change the application ID/package name.
- Do not change authentication, user roles, API endpoints, Docker configuration, Room database, database migrations, sync, GPS, camera, map, or AI inference.
- Do not delete existing data or uninstall the application.
- Do not change the release signing configuration.
- Avoid unrelated UI redesigns or dependency additions.
- Keep web branding unchanged unless the Android project explicitly shares the same asset and changing it is necessary for consistency; report any shared asset impact before changing it.

## 6. Verify the replacement

1. Search the Android source/resources for old logo references and confirm no stale launcher or in-app VANE logo remains.
2. Build the debug APK using the actual Gradle module and wrapper configuration.
3. Run relevant Android unit tests or resource checks.
4. If an emulator is connected, install with `adb install -r` only when package identity and signing compatibility are verified. Do not uninstall or clear app data.
5. Capture screenshots of the launcher icon, splash, welcome/onboarding, and login screen.
6. Inspect the final screenshots at actual phone size to ensure the mark is not clipped, blurry, or too small.

## 7. Report

Update the mobile redesign report or create a short logo replacement report that includes:

- All old logo resources/references found.
- Files/resources replaced.
- Adaptive icon foreground and background configuration.
- Screens updated.
- Build and test results.
- Emulator installation result, if attempted.
- Screenshot paths.
- Any remaining old logo references and why they remain.

Do not claim the icon has been replaced or installed unless the build and verification steps actually succeeded.

**Expected result:** The Android app uses the VANE V-mark—the green leaf-shaped V with the red location pin—as its recognizable launcher/application icon instead of the old logo. The full `VANE` name remains visible as text on screens where users need the application identity.
