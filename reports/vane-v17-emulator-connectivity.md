# GEO Tree v17 emulator connectivity report

Date: 2026-11-09 (Asia/Shanghai)
Repository: `C:\CAPSTONE.2`

## Emulator

- AVD: `GeoTree_Test`, a separate test AVD on `E:\GeoTreeTest\avd`, cloned from the configured `Medium_Phone` hardware profile. The original AVD was left untouched. It could not start on C: because less than 1 GB was free and the emulator rejected its 10 GB data partition; E: had sufficient capacity.
- Android: 17, API 37 (`android-37.1` Google Play x86_64 image).
- ABI: `x86_64`.
- RAM: 4,008,372 kB reported by `/proc/meminfo` (about 3.8 GiB).
- `/data`: 10 GB total; 7.5 GB free after app install.
- Network: Android ConnectivityService showed a validated internet network after boot and again after restoring connectivity.
- APK installation: succeeded on `emulator-5554`; no physical device was connected or modified.
- App launch: succeeded. The login screen rendered with the configured production server. No GEO Tree crash or ANR was found in the captured Logcat checks.

## Render

Production base URL: `https://geo-tree.onrender.com`.

- DNS from Android: PASS. `ping geo-tree.onrender.com` resolved through `gcp-us-west1-1.origin.onrender.com.cdn.cloudflare.net` to `216.24.57.16`; ICMP returned successfully.
- Internet from Android: PASS. The emulator reported a validated network.
- TCP 443 from Android: PASS (`toybox nc -z` connected).
- TLS certificate validation: NOT VERIFIED. The Android app's HTTPS request did not produce a response. Release networking logs are disabled, and the app surfaces only a generic I/O failure, so a certificate handshake result cannot be claimed.
- Actual Retrofit request: the app's **Change server → Test & Save** flow called `GET /api/v1/health` through `BackendConnectionManager` → `ApiProvider` → Retrofit/OkHttp using the release base URL. Multiple requests, including retries after waits exceeding one minute, ended with “Cannot reach https://geo-tree.onrender.com. Not saved.” The app's OkHttp client has a 5-second connect timeout and 20-second read timeout.
- HTTP status / response body: none received by the app; no HTTP status or JSON was available to parse. Release logging is disabled, so the precise IOException subclass is not recorded.
- Authentication route: the sign-in flow attempted the configured `POST /api/v1/auth/login`; it also ended in the same connectivity error without an HTTP response. No session was established.
- Cold start versus persistent behavior: retrying after the initial request and after more than a minute did not recover. A Render cold-start delay cannot be ruled out absolutely, but the observed failure persisted beyond the usual initial wait and also affected login.
- Offline handling / reconnection: with Wi-Fi and mobile data disabled, the app remained on the sign-in screen and showed its generic unreachable-server error. Wi-Fi and mobile data were restored, ConnectivityService returned to validated, and a subsequent app request still timed out.

## MongoDB Atlas through Render

The backend source establishes the intended path: Android calls FastAPI; FastAPI constructs its Mongo client from `settings.mongo_uri`, selects `settings.mongo_database`, and places that database on `app.state.db`. `render.yaml` specifies database name `geo_tree` and a dashboard-only `MONGO_URI` secret. No Mongo URI or credential was inspected or exposed.

- `/api/v1/health` is a safe GET and was the only route the app could try. Its handler calls `db.client.admin.command("ping")`; this is a Mongo ping, not a read of a production collection. No health JSON response arrived, so even the ping result is unknown.
- A suitable safe data-read route is `GET /api/v1/trees/changes`. It calls `tree_repository.changes_after(...)` and requires a bearer-authenticated user. It was not called because login returned no response and no session/token was obtained. `GET /api/v1/auth/me` also requires a token and was not called.
- Backend route code is configured to use the Mongo database in `app.state.db`; there is no local or in-memory fallback in these request handlers. However, the deployed Render secret/cluster identity and live backend logs were unavailable for independent inspection.
- Atlas-backed collection read: not demonstrated. Intended Atlas cluster identity: not independently verified. No production database records or configuration were changed.

## Application behavior

- Startup: PASS.
- Production URL displayed by the app: PASS.
- Health API/Retrofit response and JSON parsing: BLOCKED by no HTTP response.
- Authentication: BLOCKED by no HTTP response; prefilled release values were used for the sign-in attempt but are deliberately omitted here.
- Authenticated read-only trees request: BLOCKED because no session was obtained.
- Offline error display: PASS at the UI level; it showed a generic unreachable-server message.
- Reconnection: emulator connectivity recovered, but the production API request still timed out.
- Offline v17 inference: NOT RUN. The login gate prevented reaching the assessment UI, so packaging the model was verifiable but a runtime image inference was not. Local assessment persistence was likewise not exercised.
- Logcat: no GEO Tree fatal exception, crash, ANR, or inference error was observed. Release networking did not log the caught IOException detail.

## APK

- Installed file: `C:\CAPSTONE.2\vane_v17.apk`.
- Package: `com.geotree.app`.
- Version: `0.8.5+local.17.model.17`; versionCode `33`.
- Embedded model: v17 (`modelVersion: 17`); ONNX backbone and classifier head are present.
- Production Render URL: shown by the app at runtime as `https://geo-tree.onrender.com`.
- Signing certificate SHA-256: `071b9904d58bd907b6bfb5520555d55f31f29b2b7436b3218067d827efe43321`, matching the existing v15 artifact. Certificate subject is `CN=Android Debug`.
- APK SHA-256: `b4c53dc447ac12bde1acb51a066736c20e73340e87937f286ecd8f6f18e9f9e5`.
- Rebuilt: no. The existing v17 APK was installed; no Android networking defect was demonstrated that a local code change could fix. The current working Gradle source has versionCode 16, whereas this already-built candidate is versionCode 33; I did not rebuild or overwrite either release artifact.
- Current source verification: `:android:app:verifyReleaseBaseUrl` PASS; `:android:app:verifyLeafModel` PASS (`BUILD SUCCESSFUL`, both tasks executed). The prior release report records signed release assembly and earlier unit-test results; those earlier results are not a new on-emulator inference test.

## Final assessment

| Check | Result | Evidence |
| --- | --- | --- |
| Android → Render | **FAIL** | DNS, validated internet, and TCP 443 pass, but repeated actual Retrofit HTTPS calls received no HTTP response. |
| Render → Atlas | **BLOCKED** | No live health JSON or authenticated Mongo collection read; deployed Atlas identity/logs unavailable. |
| End-to-end read-only application request | **BLOCKED** | No authenticated session and no successful API response; `/trees/changes` was not reached. |
| Offline v17 inference | **BLOCKED** | v17 is bundled, but the sign-in gate prevented a runtime inference on the emulator. |

No Render or Atlas deployment/configuration was changed. No production data write was performed. The emulator test copy is separate from the original AVD.
