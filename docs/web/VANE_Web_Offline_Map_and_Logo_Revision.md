# VANE Web Admin Revision — Render Android Offline Map + Replace Logo

**Branch:** `feature/local-model-console`

## Objective

Fix only the VANE **web admin** Field Map → **Mobile Offline Map** preview and improve the VANE logo placement using the supplied transparent PNG.

The Android offline map already works correctly. **Do not fix, rebuild, regenerate, or otherwise change the Android map or Android app.** The web admin must display the same existing offline map package that Android already uses.

## Inputs

Place this supplied transparent image in the repository root as:

`../branding/source/VANE_Transparent_Logo.png`

The existing Android offline map source is the already-working package under:

`android/app/src/main/assets/offline_map/`

Read the actual `metadata.json` and use its `file` value to locate the matching MBTiles file. Do not invent map metadata or hardcode values that already exist in the JSON.

## 1. Diagnose the web-only map preview

Inspect the current implementation before editing:

- `backend/app/modules/interactive_map/routes.py`
- `backend/app/main.py` and route registration
- `web/src/features/map/TreeMapPage.tsx`
- `web/src/features/map/MapParts.tsx`
- `web/src/components/map/LeafletMap.tsx`
- `web/src/api/client.ts` and `web/src/api/hooks.ts`
- `compose.yaml`
- `web/vite.config.ts`
- `backend/Dockerfile`

The current web page successfully displays MBTiles metadata, but the map preview says it is unavailable. This means the web UI can read metadata but does not have a working route/source for tile pixels. Solve that data path; do not merely remove the unavailable message or replace it with a screenshot.

Locate and verify the exact MBTiles package that is already used by Android. Treat the Android asset as the canonical source. Do not copy a newly generated or different map over it.

## 2. Make the same MBTiles readable by the web backend

The browser cannot directly read an Android APK asset. Make the existing canonical MBTiles file available to the FastAPI backend without changing Android:

- For local Docker development, mount the existing `android/app/src/main/assets/offline_map` directory into the backend container read-only, for example at `/app/offline_map:ro`.
- Configure the backend with an environment variable such as `OFFLINE_MAP_DIR=/app/offline_map`.
- Keep `metadata.json` and its matching `.mbtiles` file together.
- Do not create a second manually maintained copy of the map.
- Do not expose the `.mbtiles` file through a public static URL or generic file-serving route.
- Keep the backend route configurable so deployment can mount/package this exact same canonical folder using the existing deployment workflow. Do not make an unverified production deployment change as part of this task.

The Docker bind mount must not be writable from the container. Preserve all existing named volumes and data.

## 3. Add secure MBTiles tile serving to FastAPI

Extend the existing admin map route where practical; do not create a duplicate admin route family.

Implement an authenticated, admin-authorized endpoint that returns a single tile from the canonical MBTiles database.

Requirements:

- Read SQLite in read-only mode.
- Validate `z`, `x`, and `y` as integers and reject invalid/out-of-range tile coordinates.
- Convert browser XYZ y-coordinates to MBTiles TMS rows correctly:
  `tms_y = (2 ** z) - 1 - y`
- Query by `zoom_level`, `tile_column`, and `tile_row`.
- Return the tile bytes with the correct MIME type based on the package metadata / MBTiles `format` metadata. The current package uses WebP, so return `image/webp` for WebP tiles.
- Handle missing tile rows, missing package, invalid/corrupt database, and unsupported tile format with clear non-sensitive responses.
- Keep DB connections short-lived or safely managed; do not share one SQLite connection unsafely across concurrent requests.
- Preserve admin authentication and backend authorization. Do not rely on hiding the tab in React.
- Never expose absolute filesystem paths, raw SQL errors, or the MBTiles binary to clients.

Important authentication detail: inspect the existing web auth transport. If browser tile image requests cannot attach the app's Bearer token, implement a Leaflet tile layer that fetches each tile using the existing authenticated API client and converts the response to an object URL, revoking URLs when tiles unload. Do not weaken the tile endpoint to public access just to make Leaflet work.

## 4. Render real offline tiles in the existing Leaflet preview

Use the current Leaflet dependency and existing map component patterns.

- Add a configurable tile URL / tile-layer path to the map component, or use a small dedicated offline-map preview component.
- Point the preview at the new authenticated FastAPI tile endpoint.
- Use `metadata.json` for map center, bounds, min/max zoom, attribution, package name, version, tile count, size, and checksum.
- Fit the initial view to the package bounds or metadata center.
- Clamp zoom to the package's actual supported zoom range.
- Display OpenStreetMap attribution.
- Support pan and zoom.
- Keep the offline map preview independent of live tree markers; do not fabricate marker records.
- Show loading, package-missing, tile-missing, and invalid-package states accurately.
- Never use `tile.openstreetmap.org`, any other online basemap, cached online tiles, or an online fallback in this tab. This tab must demonstrate the actual local offline package.

Do not change the existing Tree Map's normal data or behavior except where shared Leaflet component changes require a backwards-compatible optional prop.

## 5. Improve the Mobile Offline Map tab layout

Make the actual map the main content rather than a small empty placeholder beside metadata.

- Large responsive interactive map preview at the top / main column.
- Compact package details below or beside it: name, version, format, tile encoding, size, tile count, zoom range, coverage, checksum, attribution.
- Clear status: Ready / Missing / Invalid.
- Retain the VANE cream background, forest-green accents, existing typography, and restrained card styling.
- Avoid unnecessary blank space and excessive nested cards.
- Never display Ready unless the backend confirms the MBTiles file exists and can be opened.

## 6. Replace and improve the VANE logo in the web UI

The supplied file is a transparent wide-format VANE logo. Use:

`../branding/source/VANE_Transparent_Logo.png`

First inspect its transparency and dimensions. Then:

- Copy it into the existing web public/assets convention (or current logo asset location) using a clear filename such as `/assets/vane-logo-transparent.png`.
- Update the shared Logo component so login, sidebar, and loading/splash branding use this same asset consistently.
- Remove the old cream/white image wrapper, background panel, or padding that makes the logo look like a rectangular sticker on the cream page.
- Preserve the PNG's alpha channel; do not flatten it onto white or cream.
- Use `object-fit: contain`, sensible max-width/max-height, and responsive sizing. Do not crop the wordmark or tagline.
- Keep adequate clear space around the mark without oversized empty containers.
- In the sidebar, size the full logo to fit the available width without touching edges. On login/loading screens, use a larger but restrained version.
- Update the favicon only if a suitable square icon can be derived cleanly from the leaf/pin mark; do not use the very wide full wordmark as a tiny favicon. A separate icon crop is acceptable only if it preserves the original artwork and transparency.
- Remove obsolete logo references only after all uses are migrated.

Do not redesign the VANE brand, rewrite the wordmark, or use a generated replacement. Use the supplied transparent logo asset.

## 7. Focused verification only

Web/backend:

1. Confirm the backend container can read the same `.mbtiles` file via the read-only mount.
2. Confirm metadata and file checksum agree.
3. Query at least one real tile at a valid zoom/coordinate and verify non-empty image bytes and correct MIME type.
4. Verify a missing tile is handled cleanly.
5. Verify unauthenticated/non-admin requests are rejected.
6. Open the VANE Mobile Offline Map tab through both the Dockerized Vite URL and the backend-served frontend, as applicable.
7. Confirm visible map tiles are served from the local MBTiles endpoint, not the internet.
8. Confirm existing Tree Map still works.
9. Run the web build and only the focused tests affected by the implementation.

Logo:

1. Confirm the asset remains RGBA with transparent pixels.
2. Confirm login, sidebar, and loading screen show it without an opaque rectangular background.
3. Confirm wordmark and tagline are not cropped at desktop and mobile widths.

## 8. Strict scope / protection rules

- Android is already working: **do not modify Android Kotlin, Android assets, APK configuration, or offline-map installer/renderer.** Read Android metadata/package only as the canonical source.
- Do not regenerate, replace, or alter the MBTiles package.
- Do not retrain/rebuild/modify the AI model.
- Do not modify MongoDB records, tree records, users, assessment data, or uploaded photos.
- Do not remove or recreate Docker volumes. Never run `docker compose down -v` or global Docker cleanup.
- Do not change unrelated admin pages or refactor unrelated components.
- Keep authorization intact.
- No fake tiles, screenshots, sample data, or online map fallback.

## 9. Final report

Report:

- The web-only root cause.
- The exact canonical MBTiles path used by Android and mounted for the web backend.
- Verified package filename, size, format, and checksum (read from the actual files).
- Endpoint added/updated and auth behavior.
- Confirmation that the VANE browser preview renders real MBTiles tiles.
- Logo asset path and UI locations updated.
- Files changed and focused verification results.
- Exact Docker restart/rebuild command needed, if any.

Implement the fix directly. Keep the patch minimal. Do not spend tokens on broad test suites or unrelated cleanup.
