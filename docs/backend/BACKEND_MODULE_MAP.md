# Vane backend module map

This document maps the client's capstone paper requirements (sections 3.4.1 – 3.4.12) to the actual
backend source code in `backend/app/`. It describes the implementation as it exists after the
backend reorganization; nothing here is planned or aspirational.

The backend is a FastAPI application (`backend/app/main.py`) backed by MongoDB. The entry point
`backend/app/main.py` only builds the app, runs startup (database indexes, class/condition seeds,
optional AI service and local model console) and registers routers.

## 1. Module table

| Paper Section | Module Name | Backend Folder | Main Responsibilities | Important Files |
|---|---|---|---|---|
| 3.4.1 | User Access | `backend/app/modules/user_access/` | Sign-in and credential verification, JWT issuance, current-user lookup, role checks (Admin, Super Admin, Field Tester), account creation/suspension/password reset | `routes.py` (login, me), `users.py` (admin account management), `app/core/auth/dependencies.py`, `app/core/auth/security.py`, `app/core/auth/roles.py`, `app/core/auth/rate_limit.py`, `app/repositories/user_repository.py`, `app/schemas/auth.py` |
| 3.4.2 | Tamarind Tree Registration and Geotagging | `backend/app/modules/tree_registration/` | Creating/updating tree records from the field app, Tree Codes, UUID identity, latitude/longitude/accuracy capture fields, server-versioned sync, web tree editing/archiving, general tree tags | `routes.py` (device sync and change feed), `admin_routes.py` (web records, registration photo, tags), `tree_sync.py` (sync/conflict rules), `app/repositories/tree_repository.py`, `app/repositories/tag_repository.py`, `app/schemas/tree.py`, `app/schemas/admin.py` |
| 3.4.3 | Interactive Tamarind Map | `backend/app/modules/interactive_map/` | Marker data for registered trees (coordinates, accuracy, tags, latest assessment summary), evidence markers placed at their tree's position, authenticated offline MBTiles tiles | `routes.py`, `app/services/field_quality.py`, `app/database/mongo.py` (collection names) |
| 3.4.4 | Image-Based Tamarind Leaf Assessment | `backend/app/modules/leaf_assessment/` | Receiving a submitted leaf photo, image validation and preprocessing, DINOv2 inference, three-class classification, confidence score, on-device classifier head export | `routes.py` (`POST /api/v1/ai/leaf-assessment`), `app/ai/service.py`, `app/ai/features.py`, `app/ai/images.py`, `app/ai/head.py`, `app/ai/mobile.py`, `app/ai/config.py`, `app/core/auth/dependencies.py` (`get_ai_service`) |
| 3.4.5 | Assessment Result and Record | `backend/app/modules/assessment_results/` | Storing device assessment records, returning stored results (Tree ID, leaf image reference, predicted condition, confidence, assessment date, model version), idempotent evidence-photo upload, admin read-only review | `routes.py` (sync, detail, evidence photo), `admin_routes.py` (list/facets/detail), `app/services/leaf_assessment_sync.py`, `app/repositories/leaf_assessment_repository.py`, `app/schemas/leaf_assessment.py` |
| 3.4.6 | System Activity Log | `backend/app/modules/activity_logs/` | Recording login/logout-related auth events, tree registration/updates, leaf assessments, tag/condition/user/model changes; read-only activity feed with actor, action, description, timestamp, target and details | `audit.py` (shared `record`/`page`/`view` used by every module), `routes.py` (`GET /api/v1/admin/activity`) |
| 3.4.7 | Tamarind Tree Photo Documentation | `backend/app/modules/tree_photo_documentation/` | Authenticated delivery of stored tree registration photos and leaf-assessment evidence photos, safe filename resolution under the upload directory | `routes.py` (`/uploads/tree_images/*`, `/uploads/leaf_assessments/*`), `app/services/image_storage.py` |
| 3.4.8 | Assessment History and Progress Tracking | `backend/app/modules/assessment_history/` | Incremental change feed of assessment records, one tree's chronological assessment history with conditions, confidence scores, dates and image references | `routes.py`, `app/repositories/leaf_assessment_repository.py` |
| 3.4.9 | Map Filtering and Layer Controls | `backend/app/modules/map_filtering/` | Read/update of the three fixed leaf-condition map colours (Healthy, Spotting, Powdery Mildew); palette source of truth shared by web and Android | `routes.py` (`GET /api/v1/condition-styles`, `PATCH /api/v1/admin/condition-styles/{class_key}`), `condition_style_repository.py` |
| 3.4.10 | Tree Record Validation and Duplicate Detection | `backend/app/modules/tree_record_validation/` | Record completeness, coordinate validation, Tree ID uniqueness, exact duplicate detection and save prevention | `service.py` (called by `modules/tree_registration/tree_sync.py` and `admin_routes.py`), `app/repositories/tree_repository.py` (`find_by_code_excluding`) |
| 3.4.12 | Backup and Restore | `backend/app/modules/backup_restore/` | Complete VANE backup archives (MongoDB + tree/assessment photos + AI runtime assets), history and download, archive validation, safety-backed restore, archive deletion, Super Admin authorization and activity logging | `routes.py`, `service.py`, `schemas.py`, `app/database/mongo.py` (`backups`, `backup_locks`), `backend/Dockerfile` (MongoDB Database Tools) |

### Backend directory structure

```text
backend/app/
├── main.py                     app factory, startup, router registration
├── core/                       config, errors, auth (dependencies, security, roles, rate_limit)
├── database/mongo.py           client, collection names, indexes
├── shared/                     media.py (image_url), pagination.py
├── repositories/               cross-module data access (trees, tags, assessments, users, AI)
├── schemas/                    request/response models
├── services/                   image storage, field quality, assessment sync, mobile/dataset helpers
├── ai/                         DINOv2 inference and training/evaluation helpers
├── routes/                     Vane platform routes (health, dashboard, classifiers, downloads)
└── modules/
    ├── user_access/                       3.4.1
    ├── tree_registration/                 3.4.2
    ├── interactive_map/                   3.4.3
    ├── leaf_assessment/                   3.4.4
    ├── assessment_results/                3.4.5
    ├── activity_logs/                     3.4.6  (audit.py is shared by every module)
    ├── tree_photo_documentation/          3.4.7
    ├── assessment_history/                3.4.8
        ├── map_filtering/                      3.4.9
    ├── tree_record_validation/             3.4.10 (__init__.py, service.py; no routes)
    └── backup_restore/                     3.4.12 (__init__.py, routes.py, service.py, schemas.py)
```

## 2. Purpose of each module

- **User Access (3.4.1)** — One identity source for the web portal and the Android field app. The
  role and account status are read from MongoDB on every request, so a suspension or role change
  takes effect immediately. Admin APIs additionally require Admin/Super Admin.
- **Tree Registration and Geotagging (3.4.2)** — The field app owns the capture (GPS fix, accuracy,
  Tree Code); the backend validates coordinates, stores the record with a server version for
  incremental sync, and detects Tree Code conflicts. The web administration edits descriptive
  metadata, archives (soft delete) and manages general tags.
- **Interactive Map (3.4.3)** — Serves a lightweight marker projection of registered trees, their
  latest assessment summary and field-evidence markers at their tree's recorded position, plus the
  offline map tiles the web map displays. It never serves raw image bytes on these routes.
- **Leaf Assessment (3.4.4)** — Runs the existing DINOv2 ViT-S/14 pipeline unchanged: validate the
  image, preprocess, extract features, score the linear head, return class, confidence and model
  version. Inference is read-only and never touches the training dataset.
- **Assessment Result and Record (3.4.5)** — The device records each scan locally and syncs it; the
  backend stores the immutable record and returns it. A later model version never changes a recorded
  prediction. Photos are stored once per assessment (idempotent) when durable storage is enabled.
- **Activity Log (3.4.6)** — Every module writes a structured entry through `audit.record`; the
  admin UI reads the feed. Auditing failures are swallowed so they cannot break the audited action.
- **Tree Photo Documentation (3.4.7)** — Upload/replace/delete endpoints live with their owners
  (tree registration photo in 3.4.2, assessment evidence photo in 3.4.5); this module serves the
  stored files through authenticated routes. Tree photos are still captured and kept locally on the
  device; the backend only stores a copy when `IMAGE_STORAGE=local`.
- **Assessment History (3.4.8)** — Progress tracking per tree and across devices, built directly on
  the assessment records; no second database and no duplicated business logic.
- **Map Filtering and Layer Controls (3.4.9)** — Condition categories come from each tree's latest
  assessment (3.4.5); this module stores only the colour each category is drawn in and exposes the
  palette. Class keys and names are fixed; a colour is the only editable value.
- **Tree Record Validation and Duplicate Detection (3.4.10)** — The rules that run before a tree
  record is written: required identity and coordinates, latitude in −90…90, longitude in −180…180,
  Tree ID uniqueness, and exact duplicate detection on the (Tree ID + latitude + longitude) pair.
  A duplicate is rejected; nothing is overwritten and there is no force-save.
- **Backup and Restore (3.4.12)** — A Super Admin can create one ZIP archive containing a complete
  `mongodump` of `geo_tree`, the tree and assessment photo folders, and the runtime model assets
  (active classifier head plus the DINOv2 weight cache). Creation writes `manifest.json` and a
  SHA-256 list for every file, verifies the finished archive, and records metadata in `backups`.
  Restore validates the ZIP, manifest, checksums and components, creates a full safety backup, then
  replaces the database and photos while holding an exclusive operation lock. A failed restore
  attempts recovery from the safety backup and reports the outcome. The module is Super Admin only
  at the API level; Admins never receive backup data even by calling the endpoints directly.

## 3. How the modules relate

```
User Access (3.4.1)  --authenticates-->  every other route (shared auth dependencies)
      |
      v
Tree Record Validation (3.4.10) --checks before every tree write--> Tree Registration (3.4.2)
      |
      v
Tree Registration (3.4.2) --tree records--> Interactive Map (3.4.3) --markers--> Map Filtering (3.4.9)
      |                                            ^
      | tree_id                                    | latest assessment + condition colours
      v                                            |
Leaf Assessment (3.4.4) --prediction--> Assessment Result (3.4.5)
      |                                  |
      | evidence photo                    | stored records
      v                                  v
Tree Photo Documentation (3.4.7)     Assessment History (3.4.8)

All modules --audit.record--> System Activity Log (3.4.6)
```

- Every request first passes through the shared authentication dependencies (3.4.1).
- A tree must be registered (3.4.2) before assessments or map markers exist for it; assessment
  photos and history always reference a Tree ID.
- The interactive map and its filters read the latest assessment (3.4.5) to choose a marker
  category, and the condition colours (3.4.9) to draw it.
- Every write path records an activity entry (3.4.6).

### Module 3.4.10 and Module 3.4.2

- **Module 3.4.2** handles tree registration and geotagging: it receives the device record, assigns
  the server version, appends it to the change feed, and serves the web edit/archive/tag tools.
- **Module 3.4.10** validates the information before it is accepted: required fields, coordinate
  ranges, and the duplicate rules on the stored `tree_code` (`tree_code_normalized`) and
  `(latitude, longitude)` pair.
- **Module 3.4.10** prevents duplicate records from being inserted. `tree_sync.sync_tree()` and the
  web `PATCH /api/v1/admin/trees/{tree_id}` call `tree_record_validation.service.ensure_savable()`
  before any database write, so a rejected record is never inserted and an existing record is never
  overwritten.
- **Module 3.4.2** continues handling the actual registration and synchronization workflow: the
  same endpoint, payload, UUID identity, `server_version` cursor, conflict policy, offline queue and
  retry behavior. The validation module has no routes of its own.

| Situation | Response | Result |
|---|---|---|
| New Tree ID, new coordinates | `200 created/updated` | saved |
| Same Tree ID **and** same latitude/longitude as another record | `409 DUPLICATE_TREE_RECORD` | blocked, nothing written |
| Same Tree ID, different coordinates | `409 DUPLICATE_TREE_ID` | blocked, existing record untouched |
| Same record re-sent (same UUID) or edited in place | `200 updated/unchanged` | saved once; the record's own `id` is excluded from the check |
| Missing/non-numeric/out-of-range coordinates | `422 VALIDATION_ERROR` | blocked, field-specific errors |

Duplicate comparison is exact on the stored values: the coordinate pair is compared as floats, with
no proximity radius, no tolerance and no rounding. Coordinates alone never make a duplicate, so two
different trees may stand at the same point.

On the Android side the same rules give immediate offline feedback from Room
(`TreeRepository.findLocalDuplicate`) before the record is stored locally; when the record later
synchronizes, the backend answer is authoritative. A rejected sync leaves the local record and its
photo intact, marks it `FAILED` (not synchronized) with the server message, and the field user can
correct the Tree ID and sync again.

## 4. Shared (`core`, `database`, `shared`, repositories, services) and why

These files are genuinely cross-module and stay outside the module folders:

| Shared file | Why it is shared |
|---|---|
| `backend/app/core/config.py` | `Settings` is read by every router, service and startup step. |
| `backend/app/core/errors.py` | `ApiError` and the JSON error handlers are used by all modules. |
| `backend/app/core/auth/dependencies.py` | `get_db`, `get_settings`, `get_current_user`, `require_admin`, `require_super_admin`, `get_ai_service` are the permission layer for every route. |
| `backend/app/core/auth/security.py`, `roles.py`, `rate_limit.py` | Password hashing, JWT encode/decode, role rules and sign-in throttling are used by authentication and authorization checks across modules. |
| `backend/app/database/mongo.py` | MongoDB client, collection name constants, index definitions and health ping. |
| `backend/app/repositories/user_repository.py` | Used by user access, the dashboard summary and the admin seeding script. |
| `backend/app/repositories/tree_repository.py` | Used by tree registration routes, by the assessment history router to validate Tree IDs, and by the 3.4.10 duplicate check (`find_by_code_excluding`). |
| `backend/app/repositories/tag_repository.py` | Used by tree registration and the interactive map (tag projection and filtering). |
| `backend/app/repositories/leaf_assessment_repository.py` | Used by assessment results, assessment history and the assessment sync service. |
| `backend/app/repositories/ai_repository.py`, `classifier_repository.py` | Training/model registry used by the AI service, platform routes and scripts. |
| `backend/app/schemas/*` | Request/response contracts used by routes and services; `schemas/admin.py` mixes account and tree/tag models, so splitting it would be a functional change. |
| `backend/app/services/leaf_assessment_sync.py` | The assessment record workflow shared by results and history. |
| `backend/app/services/image_storage.py` | Validated image storage and safe file resolution used by tree photos, assessment photos and `/uploads`. |
| `backend/app/services/field_quality.py` | GPS accuracy/completeness rules used by tree registration, map, dashboard and assessments. |
| `backend/app/ai/*` | The DINOv2 inference pipeline (`features`, `images`, `head`, `service`) plus training/evaluation helpers used by both leaf assessment and the model-training console. |
| `backend/app/shared/media.py` | `image_url` builds the authenticated `/uploads` reference for tree, assessment and map responses. |
| `backend/app/shared/pagination.py` | The `page`/`pageSize` dependency used by the admin lists. |

The **activity logger** (`backend/app/modules/activity_logs/audit.py`) lives inside module 3.4.6 and
is imported by the other modules, so there is exactly one logging implementation.

## 5. API routes per module

Paths and HTTP methods are unchanged by the reorganization.

**3.4.1 User Access**

| Method | Path |
|---|---|
| POST | `/api/v1/auth/login` |
| GET | `/api/v1/auth/me` |
| GET, POST | `/api/v1/admin/users` |
| PATCH | `/api/v1/admin/users/{user_id}` |
| POST | `/api/v1/admin/users/{user_id}/password` |

**3.4.2 Tree Registration and Geotagging**

| Method | Path |
|---|---|
| POST | `/api/v1/trees/sync` |
| GET | `/api/v1/trees/changes` |
| GET | `/api/v1/trees/{tree_id}` |
| POST | `/api/v1/trees/{tree_id}/image` |
| GET | `/api/v1/admin/trees` |
| GET, PATCH | `/api/v1/admin/trees/{tree_id}` |
| POST | `/api/v1/admin/trees/{tree_id}/archive` |
| POST | `/api/v1/admin/trees/{tree_id}/restore` |
| POST, DELETE | `/api/v1/admin/trees/{tree_id}/image` |
| GET, POST | `/api/v1/admin/tags` |
| PATCH, DELETE | `/api/v1/admin/tags/{tag_id}` |

**3.4.3 Interactive Tamarind Map**

| Method | Path |
|---|---|
| GET | `/api/v1/admin/map/trees` |
| GET | `/api/v1/admin/map/evidence` |
| GET | `/api/v1/admin/map/offline` |
| GET | `/api/v1/admin/map/offline/{z}/{x}/{y}` |

**3.4.4 Image-Based Leaf Assessment**

| Method | Path |
|---|---|
| POST | `/api/v1/ai/leaf-assessment` |
| GET | `/api/v1/ai/status` |
| GET | `/api/v1/ai/model/head` |
| GET | `/api/v1/ai/jobs/{job_id}` (admin training-job lookup) |

**3.4.5 Assessment Result and Record**

| Method | Path |
|---|---|
| POST | `/api/v1/leaf-assessments/sync` |
| GET | `/api/v1/leaf-assessments/{assessment_id}` |
| POST | `/api/v1/leaf-assessments/{assessment_id}/image` |
| GET | `/api/v1/admin/assessments` |
| GET | `/api/v1/admin/assessments/facets` |
| GET | `/api/v1/admin/assessments/{assessment_id}` |

**3.4.6 System Activity Log**

| Method | Path |
|---|---|
| GET | `/api/v1/admin/activity` |

All other modules write entries through `app.modules.activity_logs.audit.record`; there is no
public write endpoint.

**3.4.7 Tamarind Tree Photo Documentation**

| Method | Path |
|---|---|
| GET | `/uploads/tree_images/{filename}` |
| GET | `/uploads/leaf_assessments/{filename}` |

The upload/replace/delete endpoints for those photos belong to the module that owns the record:
tree registration photo in 3.4.2, assessment evidence photo in 3.4.5.

**3.4.8 Assessment History and Progress Tracking**

| Method | Path |
|---|---|
| GET | `/api/v1/leaf-assessments/changes` |
| GET | `/api/v1/trees/{tree_id}/leaf-assessments` |

**3.4.9 Map Filtering and Layer Controls**

| Method | Path |
|---|---|
| GET | `/api/v1/condition-styles` |
| PATCH | `/api/v1/admin/condition-styles/{class_key}` |

**3.4.10 Tree Record Validation and Duplicate Detection**

No routes of its own. The module is a service called by `POST /api/v1/trees/sync` and
`PATCH /api/v1/admin/trees/{tree_id}` (both owned by 3.4.2); it answers with the standard error body
using `DUPLICATE_TREE_RECORD`, `DUPLICATE_TREE_ID` or `VALIDATION_ERROR`.

**3.4.12 Backup and Restore**

| Method | Path |
|---|---|
| GET | `/api/v1/admin/backups` (paginated history) |
| GET | `/api/v1/admin/backups/overview` |
| POST | `/api/v1/admin/backups` (create) |
| GET | `/api/v1/admin/backups/{backup_id}/download` |
| POST | `/api/v1/admin/backups/{backup_id}/validate` |
| POST | `/api/v1/admin/backups/{backup_id}/restore` |
| DELETE | `/api/v1/admin/backups/{backup_id}` |
| POST | `/api/v1/admin/backups/validate-upload` |
| POST | `/api/v1/admin/backups/restore-upload` |

Every route is guarded by `require_super_admin` at the router level.

The backend supplies the marker category (latest assessment), the condition colours and the tree
filter fields (`status`, `tagId`, `q` on `/api/v1/admin/map/trees`). The remaining filter controls
(Tree Code text, age, latest condition, assessment date) are evaluated on the map client against
that same marker payload, so no extra backend endpoint exists.

## 6. Functionality that belongs to the clients, not the backend

- Map rendering, zooming, panning, tile drawing and marker interaction — web (`web/src/features/map/`,
  `web/src/components/map/LeafletMap.tsx`) and Android (`feature/locator/map/TreeMap.kt`).
- Applying condition colours to markers and the map legend — web `web/src/lib/conditions.ts` and
  Android `ConditionStyleStore.kt` / `ConditionColors.kt`.
- The filter panel state and the client-side evaluation of age/condition/date filters.
- Tree photo capture and local storage on the device, including the offline-first Room database,
  queued sync, QR scanning, GPS capture and registration forms (Android app).
- The web portal screens, navigation and dashboard presentation.

## 7. Backend files outside the module folders

These are Vane platform and model-training features that the capstone paper does not enumerate;
they are not part of the Android feature set and are intentionally left in place:

| File | Purpose |
|---|---|
| `backend/app/routes/health.py` | `GET /api/v1/health` service/database/AI readiness. |
| `backend/app/routes/download.py` | Stable APK download page and APK file. |
| `backend/app/routes/admin_overview.py` | `GET /api/v1/admin/dashboard` aggregate figures. |
| `backend/app/routes/admin_classifiers.py` | Classifier dataset and model-registry administration. |
| `backend/app/routes/admin_mobile.py` | Mobile release, dataset archive and served-model settings. |
| `backend/app/routes/local_model_console.py` | Local-only model training/APK console (mounted only when enabled and pointed at a loopback MongoDB). |
| `backend/app/local_model_console.py` | The console's training/APK orchestration. |
| `backend/app/web.py` | Serves the built web administration and its SPA fallback. |
| `backend/app/ai/*` | DINOv2 training/evaluation tools in addition to the inference used by 3.4.4. |
| `backend/app/services/dataset_archive.py`, `mobile_profile.py`, `mobile_release.py`, `apk_inspect.py`, `seed.py` | Dataset archive validation, mobile settings, release publishing and startup seeding. |
