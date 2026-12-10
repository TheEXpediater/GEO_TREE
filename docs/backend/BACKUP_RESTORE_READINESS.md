# Vane Backup and Restore (Section 3.4.12)

**Status:** Implemented and verified in the local Docker development environment.
**Date:** 2026-12-09
**Repository:** `C:\CAPSTONE.2` (branch `feature/local-model-console`)
**Scope:** Local Docker services only. No Render, MongoDB Atlas or production endpoint was used, and no
restore was executed against the live `geo_tree` database.

---

## 1. What exists now

| Concern | Implementation |
|---|---|
| Settings navigation | Sidebar entry **Settings** (`/settings`), directly below **Activity Log**, visible to ADMIN and SUPER_ADMIN |
| Settings tabs | 1. **Backup & Restore** (Super Admin only), 2. **App Release**, 3. **AI Models** |
| Default tab | Super Admin → Backup & Restore; Admin → App Release |
| Backup backend | `backend/app/modules/backup_restore/` (`routes.py`, `service.py`, `schemas.py`) |
| Backup storage | Host bind mount `./.vane_backups` → `/app/backups` (`BACKUP_DIR=/app/backups`) |
| Database export | `mongodump --gzip --archive` with MongoDB Database Tools 100.18.0 installed in the backend image |
| Restore | `mongorestore --gzip --archive --drop`, only after validation and an automatic safety backup |
| Metadata | MongoDB collection `backups`; the exclusive lock uses `backup_locks` |
| Old URL | `/mobile` redirects to `/settings` (preserving `?tab=model` / `?tab=release`) |

There is no separate APK Settings page anymore: the previous `/mobile` content is the **App Release**
tab of `/settings`. No duplicate settings page exists.

## 2. Roles and protection

Backend router: `/api/v1/admin/backups` with `dependencies=[Depends(require_super_admin)]`, so every
read, write, download, validation and restore returns HTTP 403 for a normal Admin. The frontend guard
is only a usability layer; it also refuses to render the Backup tab for Admin and normalizes
`/settings?tab=backup` to App Release.

| Operation | SUPER_ADMIN | ADMIN | FIELD_TESTER |
|---|---|---|---|
| Open `/settings` | Yes | Yes | No (web login denied) |
| See Backup & Restore tab | Yes | No | No |
| List/create/download/validate/restore/delete backups | Yes | No (403) | No (403) |
| App Release tab + APK/ZIP downloads | Yes | Yes | No |
| AI Models tab (read, paginate) | Yes | Yes | No |
| Retrain / replace model / create APK build | No UI; no operation introduced | No | No |
| Modify APK release settings | Existing Super Admin endpoints only | No | No |

Narrow authorization change: `GET /api/v1/local-model-console/models`, `GET .../releases`,
`GET .../releases/{id}/download` and `.../download-zip` now use `require_admin` (the router default);
all build, training and approval routes remain `require_super_admin`.

## 3. Backup contents

One ZIP per backup:

```text
VANE_Backup_YYYY-MM-DD_HH-mm-ss.zip
├── manifest.json
├── checksums.sha256
├── database/
│   └── geo_tree.archive.gz        # mongodump --gzip --archive of the whole geo_tree database
├── media/
│   ├── tree_images/               # /app/uploads/tree_images (flat files, original names)
│   └── leaf_assessments/          # /app/uploads/leaf_assessments
└── ai_runtime/
    ├── models/                    # the active model artifact (model_v<N>.npz + .json)
    └── model_cache/               # cached DINOv2 ViT-S/14 weights used by inference
```

- **Database:** all 14 application collections (`users`, `trees`, `counters`, `leaf_assessments`,
  `tags`, `condition_styles`, `audit_log`, `classifier_classes`, `classifier_images`, `ai_models`,
  `ai_jobs`, `model_evaluations`, `app_releases`, `dataset_archives`) plus the `backups` history.
  Indexes are included by `mongodump` and recreated by `mongorestore`.
- **Media:** only the two photo folders. Their relative names are preserved so restored
  `image_path` values still resolve. Existing `local-user-backups/` account documents (which contain
  password hashes) are deliberately excluded, as are hidden OS files.
- **AI runtime:** the active model artifact (currently model v20: `model_v20.npz` / `.json`) and the
  DINOv2 weight cache required to run inference offline after a restore. Training images
  (`classifier_images`), embeddings and thumbnails are excluded: they are reusable training
  intermediates, not runtime inference assets.
- **Excluded:** the backup being written, temporary staging folders, dataset archives, the model
  console database, `.env`/secrets, APK artifacts and Android/Gradle caches.

`manifest.json` records: format version, backup ID and file name, UTC creation time, application
version and code revision, MongoDB version, database name, consistency note, collection list with
document counts, media file counts/bytes, runtime asset counts and active model version, component
list and total document count.

`checksums.sha256` lists the SHA-256 of every archived file except itself (249 entries in the
verified sample). Creation re-opens and validates the finished ZIP before it is published.

## 4. Creation workflow

1. `POST /api/v1/admin/backups` checks Super Admin authorization, that `BACKUP_DIR` is configured and
   writable, and that `mongodump`/`mongorestore` exist.
2. Acquire the exclusive lock: an in-process mutex plus a MongoDB `backup_locks` document with a
   one-hour expiry (a crashed holder cannot block the feature forever).
3. Dump `geo_tree` with `mongodump --gzip --archive`, excluding the transient `backup_locks`
   namespace.
4. Copy tree photos, assessment photos and runtime model assets.
5. Capture collection counts, write `manifest.json`, write `checksums.sha256`.
6. Zip everything, compute the ZIP SHA-256, run `validate_archive()` on it, then move it atomically
   into `/app/backups` with the required `VANE_Backup_<UTC timestamp>.zip` name.
7. Insert the history record (`SUCCESS`) and audit `backup.create`; release the lock.
8. On any failure: remove the partial ZIP/work directory, record a `FAILED` history entry with a
   safe message, audit `backup.create.failed`, and return an error. No success is reported.

**Consistency:** local MongoDB runs as a single node. `mongodump` captures collections sequentially,
so the archive is crash-consistent per collection but is not a point-in-time snapshot across
collections. This is recorded in the manifest (`mongodb.consistency`) and in the UI copy; the
implementation does not claim snapshot isolation the deployment cannot provide.

## 5. Validation and restore safeguards

Validation (`validate_archive`, used for stored and uploaded archives) checks:

- readable ZIP, member count ≤ 20,000, uncompressed total ≤ 8 GB, per-file ≤ 4 GB;
- no absolute/backslash/`..` names, no symlinks, no encrypted members, bounded compression ratio;
- required `manifest.json`, `database/geo_tree.archive.gz`, `checksums.sha256`;
- manifest schema and `formatVersion == 1`;
- all required components declared (`database`, `tree_images`, `leaf_assessments`, `ai_runtime`);
- every archive file is listed once in `checksums.sha256`, every hash matches, and the archive CRC
  (`testzip`) passes;
- manifest file counts match the actual media/runtime files.

Restore (`POST .../{id}/restore` or `.../restore-upload`) additionally requires explicit
`confirm: true`. It then:

1. validates the archive;
2. acquires the exclusive lock;
3. creates a complete **safety backup** of the current environment (`VANE_SafetyBackup_*.zip`);
4. extracts to `<UPLOAD_DIR>/.restore-work` (same filesystem as the media) with per-entry size limits;
5. `mongorestore --drop` the database;
6. swaps both media directories (old contents moved aside, archive contents moved in);
7. copies runtime model assets into `AI_DATA_DIR`;
8. verifies MongoDB responds, required collections exist, and sample image paths resolve;
9. records `backup.restore` and keeps both the safety backup and the restored archive visible;
10. on failure, restores from the safety backup, records `backup.restore.failed`, and returns whether
   recovery succeeded. Scratch directories are removed; the safety ZIP is never deleted.

Deletion removes the ZIP and marks the history row `DELETED`, but refuses to remove the last
remaining backup (`409 LAST_BACKUP`).

## 6. API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/admin/backups` | Paginated history (`page`, `pageSize`) |
| GET | `/api/v1/admin/backups/overview` | Service status, storage label, total, last success |
| POST | `/api/v1/admin/backups` | Create a backup |
| GET | `/api/v1/admin/backups/{id}/download` | Download the ZIP (audited) |
| POST | `/api/v1/admin/backups/{id}/validate` | Validate a stored archive |
| POST | `/api/v1/admin/backups/{id}/restore` | Restore a stored archive (`{"confirm": true}`) |
| DELETE | `/api/v1/admin/backups/{id}` | Delete an archive |
| POST | `/api/v1/admin/backups/validate-upload` | Validate an uploaded ZIP |
| POST | `/api/v1/admin/backups/restore-upload` | Restore an uploaded ZIP (`confirm=true` form field) |

All are `require_super_admin`. Responses never include filesystem paths, credentials or password
hashes. Activity actions: `backup.create`, `backup.create.failed`, `backup.download`,
`backup.validate`, `backup.restore`, `backup.restore.failed`, `backup.delete`.

Activity logging uses the shared `audit.record` helper, whose failures are logged but do not break
the action. A completed backup is therefore not rolled back if the audit insert fails; the server
log records that failure.

## 7. Docker and storage

- `backend/Dockerfile`: a `mongo:7.0` stage supplies `mongodump`/`mongorestore` (100.18.0, matching
  the MongoDB 7.0 server) and their Kerberos libraries; wrappers set a scoped `LD_LIBRARY_PATH`. No
  Docker socket access is used.
- `compose.yaml`: `BACKUP_DIR: /app/backups` and bind mount `./.vane_backups:/app/backups`.
- `.gitignore`: `.vane_backups/`.
- The host folder is created at the repository root and survives `docker compose up --force-recreate`;
  copy its ZIPs to external storage for an off-machine copy. The app enforces no retention policy.
- Mode `0700` is attempted on the folder; on Windows bind mounts where POSIX modes are not supported
  the failed `chmod` is non-fatal while an unwritable folder still returns HTTP 503.

## 8. Settings UI

- `web/src/features/settings/SettingsPage.tsx` — role-aware tabs, guard/normalization.
- `web/src/features/settings/BackupRestoreTab.tsx` — Android synchronization warning (exact wording),
  overview, create dialog/action, paginated history with Download/Restore/Delete, and a restore panel
  with existing-archive selection, upload, validation report, details, explicit confirmation and
  safety-backup notice.
- `web/src/features/mobile/ReleaseTab.tsx` — unchanged APK/ZIP download behavior, read-only.
- `web/src/features/mobile/ModelTab.tsx` — compact read-only table: Model (`Model v19`), APK Size,
  Bundled Model, Architecture, Status; 10 rows by default with pagination; no dates, checksums,
  signing identity, class labels, retraining or approval controls.
- `web/src/layouts/AppShell.tsx` — **Settings** below **Activity Log**, available to both admin roles.

## 9. Verification performed

- Backend: `python -m pytest` → **261 passed, 1 skipped** (existing real-APK test skipped because the
  gitignored APK is absent). New `tests/test_backup_restore.py`: 21 tests covering admin 403 on every
  endpoint, create, manifest/checksums, media/AI inclusion, invalid/corrupt/traversal/version
  rejection, isolated restore, failed-restore recovery, locking, download, deletion and audit.
- Frontend: `npx tsc -b` clean; `npx vitest run` → **63 passed** (14 files), including the new
  `settings.test.tsx` for tab order, role defaults, direct-URL redirect, nav position, 10-row model
  table and backup creation.
- Live local API (Super Admin, real `mongodump`):
  - created `VANE_Backup_2026-12-08_20-13-18.zip`, 109,783,440 bytes,
    SHA-256 `6b5a78764f0e409b1027572024d52f5cc54e14ac1a30322470fe90abef2e4831`;
  - 15 collections / 841 documents, 13 tree photos, 26 assessment photos, 207 runtime files
    (model v20 artifact + DINOv2 cache), no `local-user-backups`;
  - stored validation, download (byte-identical checksum) and upload validation all returned 200;
  - `POST .../restore` with `confirm:false` returned 422 `RESTORE_NOT_CONFIRMED`; **no restore was run**.
- Live authorization: Admin received 403 on all backup endpoints and 200 for release/model reads;
  APK download returned 200 (`application/vnd.android.package-archive`, 215,261,227 bytes) and ZIP
  download returned 200 (`application/zip`, 139,218,527 bytes).

## 10. Limitations and operator notes

1. A central backup cannot contain unsynchronized Android Room records or device-only photos. The UI
   states this explicitly.
2. Standalone-MongoDB dumps are sequential, not point-in-time. For strict point-in-time backups the
   deployment would need a replica set and `--oplog`.
3. Restore is synchronous: the request stays open while `mongorestore` and the safety backup run.
   A reverse proxy with a short timeout must allow enough time for large archives.
4. Restoring `users` can change who can sign in; the UI warns that a new sign-in may be required.
5. There is no automatic retention/scheduling or off-site replication. Backups persist in
   `.vane_backups` until deleted by a Super Admin (the last archive is protected).
6. Uploaded archives are validated from a temporary file and removed afterward; they are not added to
   history unless restored from the stored history list.
7. The lock is process + MongoDB based. Multi-worker deployments share the MongoDB document; a small
   window exists between database replacement and lock re-creation, so run restores during a quiet
   period.
8. The DINOv2 cache makes each archive ~110 MB in this environment. Excluding it would reduce size but
   break offline inference after restore.
9. The first verification backup created before the lock-exclusion fix is retained in
   `.vane_backups`; its dump contains the then-active lock document. The stale lock expires on its
   own, but the newer archive is the preferred recovery point.
