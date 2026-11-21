# Vane v17 Render Connectivity Diagnosis

Date: 2026-11-09 (Asia/Shanghai)

## Result

No Android client defect was demonstrated in the available evidence, so I did not change networking code or create a `vane_v17_renderfix.apk/.zip`. The production hostname resolves and completes TLS from Windows, but Render returned no HTTP response bytes on the tested routes. This is an upstream availability/response blocker that requires Render service logs or dashboard access to isolate; changing the APK endpoint or increasing client timeouts would not address the observed 120-second no-response condition.

The existing signed v17 review candidate remains unchanged: `vane_v17.apk` and `vane_v17.zip`. Model v17 remains an unapproved candidate as recorded in `vane-v17-release.md`.

## Android runtime path inspected

- Release `BuildConfig.DEFAULT_BASE_URL` defaults to exactly `https://geo-tree.onrender.com` in `android/app/build.gradle.kts`. A Gradle property can override it at build time; `verifyReleaseBaseUrl` validates HTTPS/non-local/non-retired hosts but does not pin the exact hostname.
- At runtime, `BackendConfig` reads the persisted `backend_base_url` preference, falling back to that BuildConfig default. Startup removes saved local/private and retired-server overrides; a saved, non-retired hosted URL is intentionally preserved. No device was connected, so the installed app's DataStore value could not be inspected.
- `ApiProvider` constructs Retrofit from that configured URL. The standard OkHttp client uses a 5-second connect timeout and a 20-second read timeout. The bearer interceptor only attaches a stored token to the currently configured host. Release HTTP logging is disabled.
- `GeoTreeApi` routes include `GET /api/v1/health`, `POST /api/v1/auth/login`, and `GET /api/v1/auth/me`. The host probes below used actual read-only GET routes and submitted no credentials.
- `AndroidManifest.xml` includes `INTERNET`; release network security disallows cleartext. API serialization remains Kotlin serialization with the existing Retrofit converter. No API, auth, Room, offline inference, or sync source was changed.

## Host connectivity checks

DNS resolved `geo-tree.onrender.com` through Render's origin alias to Cloudflare address `216.24.57.16`. Curl completed TLS certificate validation/handshake (about 0.06–0.09 seconds), so the observed failure was after TLS, before the first HTTP response byte.

| Read-only request | Result |
| --- | --- |
| `GET /api/v1/health` | Timed out at 120.013 seconds in the previous continuation; a repeat timed out at 45.005 seconds. HTTP status `000`, first response byte absent. |
| `GET /api/v1/auth/me` without credentials | Timed out at 45.004 seconds. HTTP status `000`, first response byte absent. No credentials were sent. |
| `HEAD /` | Timed out at 20.014 seconds. HTTP status `000`, first response byte absent. |

These observations do not establish whether the Render process is asleep/stuck, its ingress/origin is unavailable, or its runtime is blocked. The health handler pings MongoDB and the local Mongo client uses a 3-second server-selection timeout, but `/auth/me` also produced no response; therefore the available client-side evidence does not isolate Atlas as the cause. No live response established Atlas availability or cluster identity.

## Android device/emulator verification

- ADB is installed at the discovered Android SDK path. `adb devices -l` found no attached physical device or running emulator.
- `Medium_Phone` is configured, but its existing virtual device data image is about 14 GB sparse and the C: drive had about 1.16 GB free. I did not start or wipe that AVD because doing so could mutate its existing state and the host lacked safe free-space margin.
- As a result, Android-device DNS/TLS behavior, the installed app's actual saved backend preference, and an API request through Android's networking stack could not be verified. The Windows curl probes are not represented as Android-app tests.

## Backend and production architecture evidence

- `render.yaml` describes the existing `geo-tree` FastAPI service and `/api/v1/health` check. It sets database name `geo_tree`; `MONGO_URI` and `JWT_SECRET` are Render-dashboard secrets (`sync: false`). This is consistent with Android → Render FastAPI → MongoDB Atlas and no Android-to-Atlas connection.
- `backend/app/routes/health.py` returns `database=ok` only after the FastAPI process responds and its Mongo ping succeeds. No response was received, so neither this health result nor live Atlas connectivity can be verified.
- The actual Render dashboard environment and service logs are unavailable in this workspace. No credentials were read, no production data was queried or changed, and no Render/Atlas service was deployed, restarted, migrated, or modified.

## Changes and release status

- Android, backend, and production configuration: no changes made during this diagnosis.
- Existing signed v17 candidate: preserved; no re-signing or overwrite performed.
- New `vane_v17_renderfix.apk/.zip`: not produced because the client-side root cause was not demonstrated and the production host failed before returning HTTP. Building another APK with the same endpoint would not verify or repair that condition.
- Existing prior verification remains documented in `reports/vane-v17-release.md`: signed v17 APK package/model/checksum/signature verification and ZIP integrity passed. It does not constitute live Render or Android-device connectivity verification.

## Exact remaining blocker

An operator with access to the Render dashboard must inspect the `geo-tree` service's events/logs and configured runtime health around a request, and verify its dashboard-only `MONGO_URI` points to the intended Atlas cluster. Once the service returns HTTP, repeat the read-only health request and confirm its JSON reports `database: ok`; this proves database reachability, while Atlas cluster identity still requires checking the protected Render configuration. Then install/launch the release on a physical device or safely provisioned emulator and test the actual app request and saved endpoint preference. No APK-level fix or new signed artifact can be claimed before those checks identify an actionable client cause.
