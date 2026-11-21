# GEO Tree Render Health Monitoring Investigation

Date: 2026-11-09 (Asia/Shanghai)

## Executive findings

- The Android app does **not** run a five-second `/api/v1/health` polling loop. The only endpoint method is `GeoTreeApi.health()`, reached from the backend status checker and from the start of a sync run.
- The observed cadence (about five seconds) closely matches Render's documented health checks: Render sends checks to each running web service instance “every few seconds.” This Render service configures `healthCheckPath: /api/v1/health` in `render.yaml`. Render is therefore the leading explanation for the repeated access-log lines. The supplied `GET ... 200 OK` lines do not contain source IP, User-Agent, Host, or request ID, so they cannot prove the origin of any individual request or exclude a separate external monitor.
- Android checks are one-shot, tied to screen resume, manual server checks, or sync attempts. A signed-in app can run background sync with a 15-minute periodic interval plus bounded WorkManager retries. Sign-out cancels the unique periodic and one-time jobs. A request already in flight at sign-out can finish; that is not continuing polling.
- Render Events/Deploys around 02:24:12 were not available in the workspace, and the supplied log excerpt does not include a date/timezone or event record. A graceful Uvicorn shutdown is consistent with SIGTERM but does not identify why it was sent. The actual shutdown cause remains unverified.
- Render documents Free web services as spinning down after 15 minutes without inbound traffic. Its health-check docs describe probes of **running** instances; the docs do not explicitly state whether internal Render probes reset the Free idle timer. The 200s alone cannot confirm that they keep the instance awake. Android's own checks can count as inbound requests when they occur. Its 15-minute sync period is close to the Free idle threshold, so a request that lands before the idle timer expires could delay spin-down; WorkManager timing is inexact, so this is not a reliable keep-alive mechanism.
- The app already has a cold-start path, but a health request has only the standard 5-second connect and 20-second read timeout. A Free Render cold start may take about one minute. This request may time out before the service is ready. WorkManager retries transient sync failures with exponential backoff, capped at six total attempts for a one-time work request; periodic sync runs again on its 15-minute schedule. No code was changed.

## Android call map

| Component | Call path | Trigger / cadence |
| --- | --- | --- |
| `GeoTreeApi.health()` | `GET api/v1/health` declaration in `android/app/src/main/java/com/geotree/app/data/remote/GeoTreeApi.kt` | HTTP endpoint declaration; no scheduling itself. |
| `BackendConnectionManager.refreshStatus()` | Reads configured URL, calls `apiProvider.forBaseUrl(...).health()` | One request per invocation. Called on Dashboard and Settings screen resume; Dashboard also calls it after a sync finishes. `syncNow()` triggers one status refresh as well. No timer or repeat loop. |
| `BackendConnectionManager.verifyAndSave()` / `check()` | Calls the same `health()` method | One request when the login server settings dialog tests a candidate URL. It is user-triggered. |
| `SyncEngine.checkHealth()` | `api.health()` at the start of `runSync()` | One request per sync attempt before any sync API work. A sync request can come from app startup after a valid session, manual Sync Now, or WorkManager's periodic job. |

The exact call sites are `android/app/src/main/java/com/geotree/app/core/network/BackendConnectionManager.kt`, `android/app/src/main/java/com/geotree/app/core/sync/SyncEngine.kt`, `android/app/src/main/java/com/geotree/app/feature/dashboard/DashboardViewModel.kt`, `android/app/src/main/java/com/geotree/app/feature/settings/SettingsScreen.kt`, and `android/app/src/main/java/com/geotree/app/feature/login/ServerSettingsDialog.kt`. `rg` found no other Android `.health()` callers.

`TreeDetailScreen` does a lifecycle-resume availability refresh for the on-device AI classifier; it is not a `/api/v1/health` request.

## Sign-out, background, and unauthenticated behavior

- **Sign-out:** `SettingsViewModel.signOut()` calls `SyncScheduler.cancelAll()` before `authRepository.logout()`. This cancels unique work named `geo_tree_sync` and `geo_tree_periodic_sync`. Navigation away also disposes screen-scoped lifecycle effects. A health call already running in a coroutine or HTTP request at the instant of sign-out is not explicitly cancelled by `cancelAll()`; at most it can complete as a single in-flight request.
- **Background:** Dashboard/Settings resume checks do not repeat while the app remains backgrounded. WorkManager work is different: when a valid session has scheduled it, the periodic sync can run while the app UI is backgrounded, subject to Android scheduling and a connected-network constraint. It checks health once at the beginning of each sync attempt. A one-time retry can also run in the background.
- **No authenticated user:** Splash schedules the one-time and periodic sync only when the restored session is valid; successful login also schedules them. On sign-out both are cancelled. If a saved session expires without an explicit sign-out, a previously scheduled periodic request is not visibly cancelled by the code inspected; `runSync()` checks expiry before calling the health endpoint and returns `AuthExpired`. Thus it can remain scheduled but does not health-poll while the session is expired. Screen-resume status checks themselves do not require authentication and can make a one-off health request on the Dashboard or Settings screen.
- **Concurrent jobs:** WorkManager uses unique work names with `KEEP` for ordinary one-time and periodic requests, avoiding duplicate instances of each named job. A manual sync uses `REPLACE`. `SyncEngine` also serializes sync attempts with a mutex. There is no single-flight/debounce guard across `BackendConnectionManager.refreshStatus()` and `SyncEngine.checkHealth()`, so a foreground screen refresh could coincide with a worker's one health call. There is no evidence of multiple simultaneous periodic workers or a five-second Android job.

The periodic request interval in `TreeSyncWorker.kt` is 15 minutes and requires `NetworkType.CONNECTED`. The worker uses `ExistingPeriodicWorkPolicy.KEEP`. One-time sync uses `ExistingWorkPolicy.KEEP` except manual Sync Now, which uses `REPLACE`.

## Request origin and Render configuration

`render.yaml` defines a Free web service and sets:

```yaml
healthCheckPath: /api/v1/health
```

Render's [Health Checks documentation](https://render.com/docs/health-checks) says it sends checks to each running web service instance every few seconds, and that HTTP checks are GET requests to the configured path. This directly matches both the configured path and the approximate log cadence. The backend route in `backend/app/routes/health.py` returns 200 when the database ping succeeds and 503 when it does not.

The supplied access-log entries show only method, path, protocol and status. They are not enough to attribute a request conclusively. Render documents that the Host header for its HTTP probes is a verified custom domain or the service's `onrender.com` domain. To prove individual request origin in future logs, capture the Host, User-Agent, `CF-Ray`, and trusted source/forwarding metadata; Render recommends logging the `CF-Ray` ID for incoming requests in its [uptime best practices](https://render.com/docs/uptime-best-practices). Compare these fields with any external monitoring provider's records. Do not infer origin from the status line alone.

## Shutdown at 02:24:12

No connected Render dashboard/API session or exported Events/Deploys records were available in this workspace. The evidence provided here is only the user's log description: repeated successful health GETs followed by a graceful shutdown at 02:24:12. The date and timezone for that timestamp were not supplied. This investigation therefore could not inspect the matching Render event, deploy, restart, maintenance event, or service metrics.

Render's [deploy documentation](https://render.com/docs/deploys) explains that a deploy/restart sends SIGTERM to an old instance and that the application should shut down gracefully. Render's [troubleshooting documentation](https://render.com/docs/troubleshooting-deploys) also describes restarts following repeated failed health checks. Since the supplied health requests returned 200, those particular checks do not show a health-check failure; they also do not rule out a deploy, manual restart, platform event, process exit, resource issue, or another cause. A graceful Uvicorn shutdown message by itself is not a reason code. Check the service's Events and Deploys timeline at the same timestamp, plus preceding application and instance logs/metrics, to establish the cause.

## Free-instance wake/sleep assessment

Render's [Free instance documentation](https://render.com/docs/free) says a Free web service spins down after 15 minutes without inbound traffic and takes about one minute to spin back up when it receives a request. Render's health-check docs describe checks against running instances, but do not explicitly document whether those internal checks reset the Free service's idle timer. Thus the log cadence is not sufficient to confirm that Render's own checks keep a Free instance awake. Since Render Free services do spin down despite ongoing platform health monitoring, the probes should not be treated as an app keep-alive requirement; this last point is an inference from Render's documented behaviors, not a directly stated exclusion.

Real Android calls and external monitoring requests are HTTP traffic to the service and can delay spin-down while they continue. Here, Android does not issue a five-second loop: status calls are screen or user events, and background sync is periodic at 15 minutes (with bounded retries after failure). Because WorkManager does not promise exact wall-clock timing, the periodic sync may or may not arrive before Render's 15-minute idle threshold; it should not be treated as a means of keeping the service awake. An external uptime monitor configured to call this endpoint more often than every 15 minutes could keep a Free instance active; verify any such monitor's schedule and disable it or use an interval compatible with the desired cold-start behavior if it is intended only for uptime observation.

## Cold-start timeout and retry behavior

`ApiProvider.kt` configures the standard OkHttp client with a 5-second connect timeout, 20-second read timeout and 60-second write timeout. There is no explicit health-specific timeout or explicit retry loop in `BackendConnectionManager`; it makes one Retrofit health request and maps HTTP/network failures to an offline status. The AI client has longer read/write timeouts, but that client is for AI routes and does not change the health request timeout.

`SyncEngine.checkHealth()` catches HTTP and I/O failures and returns `BackendUnavailable`. `TreeSyncWorker` retries `BackendUnavailable` and interrupted sync outcomes with WorkManager exponential backoff starting at 15 seconds, up to six attempts on one-time work (attempts 1–5 retry; attempt 6 fails). The practical retry delay is WorkManager-scheduled and can be lengthened by OS constraints; the configured base is 15 seconds. Periodic sync remains scheduled separately at 15-minute intervals. The HTTP stack may perform its built-in connection recovery, but the app code does not implement a health-specific retry cadence.

Given Render documents an approximately one-minute Free-service spin-up, the 20-second health read timeout can expire before a cold start completes. The next WorkManager attempt may succeed once Render is ready, but the foreground status indicator can report offline after its single probe. Minimal improvement: keep user-visible sync retry/backoff bounded, and on a transient cold-start timeout allow a later user-initiated or scheduled retry with clear “server starting” feedback. If foreground sync must tolerate the full cold-start window, consider a health/sync request timeout appropriate to Render's documented startup time, or retry with bounded backoff; do not add frequent background health polling or a keep-alive. Preserve offline local work while the backend starts.

## Recommended minimal actions

1. In Render Events/Deploys, inspect the exact service and timestamp (including timezone) for the 02:24:12 shutdown and record the event reason; correlate with instance metrics and preceding logs.
2. For a future source attribution check, log request Host, User-Agent and `CF-Ray` alongside the access line. Compare the records with the Render health check and any external monitor. Avoid logging authorization headers or secrets.
3. No Android five-second polling removal is indicated by the current source. Keep the endpoint available for Render's configured health check and keep sync health checks tied to actual sync attempts.
4. Consider a narrowly scoped cold-start timeout/retry adjustment only if actual client traces show the 20-second read timeout is cutting off valid Render starts. Keep retries bounded and retain offline-first behavior.
5. Review whether any external monitor is intentionally probing this Free service. A monitor that sends public HTTP requests more frequently than the 15-minute idle window may affect spin-down; Render's internal probe treatment is not specified by the docs cited here.

## Evidence and scope limits

- Local source inspected: `render.yaml`, `backend/app/routes/health.py`, `android/app/src/main/java/com/geotree/app/data/remote/GeoTreeApi.kt`, `core/network/BackendConnectionManager.kt`, `core/network/ApiProvider.kt`, `core/sync/SyncEngine.kt`, `core/sync/TreeSyncWorker.kt`, Dashboard and Settings lifecycle/ViewModel code, Splash and Login scheduling, and login server settings dialog.
- User-provided runtime evidence: repeated `GET /api/v1/health HTTP/1.1 200 OK` at approximately five-second intervals, including after sign-out, followed by graceful shutdown at 02:24:12. Raw lines with headers/source metadata and Render event records were not provided.
- No production code, API base URL, authentication, model inference, or APK was changed or rebuilt for this investigation.
