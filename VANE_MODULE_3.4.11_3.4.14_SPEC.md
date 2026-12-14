# VANE Web Admin — Module Specifications 3.4.11 and 3.4.14

**Status:** Design specification for review; not implemented  
**Project:** VANE — Tamarind Tree Monitoring and Geotagging System  
**Scope:** Web Admin and backend only. Android behavior is referenced only where necessary to explain offline synchronization.  
**Paper sections:** 3.4.11 Offline Data Export and Import Module; 3.4.14 Assessment Report Generation Module.

> This document defines the proposed behavior, user experience, permissions, data boundaries, and folder structure for the two modules. It is not permission to change the repository until the documentation has been committed and implementation is separately authorized.

---

## 1. Paper requirements

### 1.1 3.4.11 Offline Data Export and Import Module

The system is expected to provide an offline data export and import feature that allows authorized users to export selected tamarind tree records, geographic coordinates, assessment results, and activity logs into CSV or Excel-compatible files. The system may also provide a controlled import function for restoring previously backed-up records. This feature will support data transfer, reporting, and recovery of collected information without requiring an active internet connection.

### 1.2 3.4.14 Assessment Report Generation Module

The system is expected to provide an assessment report generation feature that allows users to generate printable or shareable reports containing tamarind tree information and leaf assessment results. Reports may include the Tree ID, geographic location, submitted leaf image, predicted leaf condition, confidence score, and assessment date. The system may generate reports for individual trees, selected areas, or the entire university campus.

---

## 2. Purpose and separation of the modules

The modules are related because both use tamarind tree records, geographic coordinates, and assessment records. They must nevertheless remain separate because they produce different outputs and have different risks.

| Module | Primary purpose | Output | Import supported? |
|---|---|---|---|
| **3.4.11 Offline Data Export and Import** | Transfer structured records between VANE installations or preserve selected records in a portable data package. | Versioned ZIP package containing related CSV files that can be opened in Excel-compatible spreadsheet software. | Yes, through a controlled validation and import workflow. |
| **3.4.14 Assessment Report Generation** | Present tree and leaf-assessment information in a readable format for printing, sharing, and reporting. | Print-ready report; the user can print it or save it as PDF through the browser. | No. Reports are output documents, not data-restoration packages. |

**Do not combine the two modules into one generic Export/Report feature.** They may reuse a common tree-selection mechanism and existing repositories, but each must have its own backend module, frontend feature folder, routes, schemas, tests, and responsibilities.

### 2.1 Relationship with Backup & Restore (3.4.12)

Backup & Restore remains responsible for full-system backup and restoration, including the database archive, media directories, and AI runtime assets. Module 3.4.11 is for selected, portable field-data packages. It must not invoke full database replacement or reuse private restore internals.

| 3.4.11 Offline Data Export and Import | 3.4.12 Backup & Restore |
|---|---|
| Selected tree and related field data. | Whole-system backup components. |
| Human-readable CSV package. | System archive, including backup-specific manifest and checksums. |
| Additive, row-validated import. | Full-environment restoration and recovery. |
| No account, system-setting, or AI-runtime restoration. | May include database, media, and AI runtime according to its component selection. |
| Admin can export; only SuperAdmin can execute imports under the proposed policy. | Existing SuperAdmin-only backup and restore permissions remain unchanged. |

**Hard boundary:** 3.4.11 must never call `mongorestore --drop`, replace the full database, swap media directories, or restore AI model files. Do not modify the in-progress Backup & Restore implementation as part of these modules.

---

## 3. Evidence-based current-state findings

The following points come from the read-only DeepSeek audit supplied for this specification. They describe the repository state at the time of that audit and must be rechecked before implementation.

### 3.1 Existing backend data

- Tree records are stored in MongoDB collection `trees`.
- Tree identity is the application-level `id` (device UUID); `tree_code` / `tree_code_normalized` also has uniqueness rules. MongoDB `_id` is internal and must not be treated as a portable VANE identifier.
- Geographic coordinates are stored on the tree document (`latitude`, `longitude`, with available accuracy, altitude, and capture-time metadata). There is no separate geographic-coordinate collection in the audited structure.
- Leaf assessment records are in `leaf_assessments`, linked to trees by `tree_id`. A tree can have multiple assessment records. `assessment_id` is the assessment identity.
- Assessment history is the set of `leaf_assessments` associated with a `tree_id`; it is not a separate independent history collection.
- Tree-related audit events are in `audit_log`, with `target_type="tree"` and `target_id` equal to the tree's application ID. The audit found that leaf assessments are not themselves written as entries in `audit_log`.
- Tree and leaf images are stored as files under the configured upload directory and referenced by `image_path`. They are served through authenticated media routes. The paths alone do not transfer image bytes to another installation.
- Tree records may reference tag IDs. If tags are exported as reference data, the implementation must inspect the actual tag schema rather than assume its fields.

### 3.2 Existing reusable backend functionality

The audit identified these existing areas as candidates for reuse. Recheck the current names and signatures before coding:

- `tree_registration` admin routes and `tree_repository` for tree filtering, paging, lookup, and identity checks.
- `assessment_results` and `assessment_history` for assessment queries and per-tree history.
- `activity_logs` for reading and recording audit events.
- `interactive_map` for tree-coordinate data.
- `tree_record_validation` for duplicate and tree-record validation rules.
- `tree_photo_documentation` and existing image-storage/media services for authenticated image access.
- Existing authenticated file download helper `downloadProtectedFile` in `web/src/api/client.ts`.
- Existing `OverflowMenu` in `web/src/components/ui/Navigation.tsx`; it is already used elsewhere but was not present in the tree table at audit time.

### 3.3 Existing Web Admin UI limitations

At audit time:

- `web/src/features/trees/TreesPage.tsx` had no row checkboxes, select-all, bulk-action bar, or row three-dot menu.
- The last tree-table column navigated to the detail page; the row itself was clickable.
- The tree detail page had Archive/Restore actions, photo upload, metadata editing, and assessment history, but no export/report actions.
- Existing `OverflowMenu`, dialog, confirmation, toast, pagination, and download patterns can be reused.
- The table should not silently export every row. Selection and the number of selected trees must be visible.

### 3.4 Existing offline and file-format limitations

At audit time:

- The Web Admin was a normal Vite SPA backed by live API requests. The audit found no PWA service worker, IndexedDB data cache, or browser-side offline record store.
- Existing references to offline maps concerned map packages for the mobile workflow, not offline Web Admin data access.
- Android uses Room and a synchronization engine for offline-first field capture. This is not evidence that the Web Admin can operate offline.
- Backend CSV writing already exists in a separate service, and ZIP writing exists in Backup & Restore.
- The audit found no XLSX library in backend requirements or frontend package dependencies. Do not add a new spreadsheet dependency without checking the current branch and approving the dependency.

### 3.5 Repository state that must be protected

The supplied audit reported the repository on branch `feature/local-model-console` with 11 modified, uncommitted files, including work in `backup_restore`, auth dependencies, frontend settings/backup UI, release UI, API hooks/client, Toast, and tests. Those changes are user-owned and may have changed since the audit.

Before any repository operation, inspect `git status --short`, the current branch, and the diff. Never reset, clean, stash, discard, overwrite, or include those changes in a documentation-only commit without explicit authorization. Do not switch the existing dirty worktree to `main` just to commit these documents.

---

## 4. User experience and navigation design

### 4.1 General UI rules

- Keep the main sidebar unchanged unless a later approved design decision specifically requires a new navigation item.
- Integrate common tree-level actions into the existing Tree Records page and tree-detail page.
- Use the existing table, `OverflowMenu`, dialog, confirmation, toast, badge, pagination, loading, empty, and error-state components.
- Follow the repository's existing `DESIGN.md` and component conventions. Do not introduce a separate visual design language or unnecessary generic cards.
- Every action must state what it will export, report, or import before it runs.
- Keep export/report operations read-only. Import is the only operation in this scope that writes tree or assessment data.

### 4.2 Individual tree actions — three-dot menu

Add a row-level three-dot action menu to each Tree Records row. It must not replace the existing row navigation behavior.

Proposed menu items:

1. **Export Tree Data** — starts a Module 3.4.11 package containing the selected tree and its related data.
2. **Generate Assessment Report** — opens Module 3.4.14 with that tree preselected.

The same actions should be available from the tree detail page's header actions, using the existing action/menu pattern. Avoid implementing separate export or report logic for the table and detail page; both should call the same feature service.

### 4.3 Group of trees — checkbox selection and bulk actions

Add a leading checkbox column to the Tree Records table:

- Each visible row can be selected or deselected.
- The header checkbox selects or clears the current page only.
- Show the selected count and a contextual bulk-action bar when at least one tree is selected.
- Bulk actions: **Export Selected Data** and **Generate Assessment Report**.
- Provide a clear-selection action.
- The first version must not imply that selecting the current page selects matching records on every page. Cross-page selection requires an explicit, server-validated list or a separate “select all matching filter” operation and must not be simulated in the UI.
- On filter, search, sort, or page changes, keep selection behavior predictable. Document whether selection is cleared when the query changes; the recommended first-version behavior is to clear it when the result set changes and show a brief notice.
- Do not select archived records silently. Use the currently visible status filter and show the selected record count. Report/export APIs must revalidate each supplied ID and role.

### 4.4 Import entry point

Add **Import Data** as a page-level action in the Tree Records toolbar/header, separate from row actions. Import is a collection-level operation, so it does not belong in an individual tree's three-dot menu.

The import dialog should use these steps:

1. Choose a supported VANE data-transfer ZIP package.
2. Upload to a temporary/quarantine location.
3. Validate the package without writing to MongoDB.
4. Show a preview with create, duplicate, conflict, skipped, and invalid counts plus row-level reasons.
5. Allow only an authorized SuperAdmin to confirm/apply the import.
6. Show the final result, including partial failures. Never show full success when some rows failed.

Admin users may upload, validate, and preview under the proposed permission matrix, but cannot execute the import.

### 4.5 Assessment report entry points

Use one report-generation workflow for all scopes:

- **Individual tree:** row three-dot menu or tree detail page action.
- **Selected trees:** the Tree Records bulk-selection action.
- **Selected area:** choose a geographic area from the map using a verified map-selection mechanism. The proposed behavior is a user-drawn polygon; do not substitute a guessed rectangle or min/max coordinate box.
- **Entire campus:** use a verified university-campus boundary if the project has one. If no authoritative boundary is available, label the scope honestly as **All Registered Trees** rather than claiming it is the entire campus. Do not invent a campus boundary or infer it from current marker extents.

A page-level **Generate Assessment Report** action may open a scope dialog with Individual Tree, Selected Trees, Selected Area, and All Registered Trees/Campus options. The UI must disable options that are not yet supported by verified project data.

---

## 5. Module 3.4.11 — Offline Data Export and Import

### 5.1 Export package format

**Recommended first-version format:** one versioned ZIP containing separate UTF-8 CSV files and a `manifest.json`.

This satisfies the CSV requirement while preserving one-to-many relationships. Individual CSV files must open correctly in common spreadsheet software. Write a UTF-8 BOM where needed for practical Excel compatibility. The ZIP is the transport container; it is not a full-system backup.

Proposed package layout:

```text
VANE_Data_Export_<date>_<package-id>.zip
├── manifest.json
├── trees.csv
├── assessments.csv
├── activity_logs.csv
└── tags.csv                 # only if needed for referenced tag IDs
```

Do not create empty or unnecessary CSV files. The manifest must state which tables are present and their record counts.

### 5.2 Export content

**`trees.csv`** should contain the selected tree records and their portable application fields, including:

- `id` (the VANE tree UUID; preserve it)
- `tree_code` and normalized code if used by the current schema
- `latitude`, `longitude`, and available GPS accuracy/altitude/capture-time values
- tree metadata actually present in the current schema
- archive state and relevant created/updated timestamps and actor fields where appropriate
- referenced `tag_ids`, preserving their relationships
- image reference/metadata only, not image bytes in the first version

**`assessments.csv`** should contain all related assessment records in the export scope, including:

- `assessment_id`
- `tree_id`
- status and stored predicted class fields
- stored confidence value
- stored model name/display name/version fields when present
- image reference/metadata only in the first version
- created/completed/updated timestamps and other actual persisted fields needed to preserve the record

**`activity_logs.csv`** should contain tree-targeted audit events for exported trees, using the actual audit-log schema:

- event ID, timestamp, actor email/role, action, summary, target type/ID, and details
- filter tree-related entries using the verified target relationship (`target_type="tree"`, `target_id` in exported tree IDs)
- do not claim that assessment rows are audit-log entries; assessments are exported from their own collection

**`tags.csv`** is optional reference data. Include it only if needed to explain/preserve `tag_ids`, and inspect the real tags schema before defining columns.

Exclude MongoDB `_id`, user credentials, secrets, system settings, APKs, model weights, training data, DINOv2 cache, and unrelated collections.

### 5.3 Manifest and CSV safety

`manifest.json` should include:

- package type and schema version
- generated timestamp in an explicit timezone/ISO-8601 format
- source VANE application/build identifier if reliably available
- included table names and row counts
- tree IDs included and package-level metadata needed for validation
- checksums for package files if practical and consistent with current conventions

CSV requirements:

- stable, documented column names and schema version
- predictable date/time representation (ISO-8601 with timezone information where available)
- explicit IDs for joins (`tree_id`, `assessment_id`, event ID)
- safe handling of untrusted text to prevent spreadsheet formula injection; do not corrupt legitimate numeric values such as negative longitude
- deterministic ordering where practical
- no raw secrets or internal Mongo `_id` values

### 5.4 Export behavior

- Individual export includes one tree and all associated assessments plus relevant tree audit entries.
- Selected-tree export includes only the explicitly selected tree IDs and records linked to those IDs.
- Use existing repositories/services for reads; do not create a second copy of tree filtering or assessment query logic.
- Recheck authorization and existence of each ID server-side.
- Return a protected downloadable ZIP through the project's existing authenticated download pattern.
- Apply documented package-size and record-count limits. Return a clear error or explicit truncation warning; never silently omit related rows.
- Record a `data_transfer.export` audit event (or the project's approved equivalent), containing actor, scope/counts, and result. Do not log the actual sensitive exported contents.

### 5.5 Import validation and conflict rules

Import must be controlled and staged. It must not write to the database during upload, parsing, validation, or preview.

Validation should verify:

- ZIP member paths, file types, file counts, uncompressed size, compression ratio, and upload size limits
- no path traversal or symlink entries
- manifest/package type and supported schema version
- required files and expected headers
- row types, required values, valid latitude/longitude ranges, timestamps, and referenced IDs
- unique tree `id`, normalized `tree_code`, and assessment `assessment_id` rules
- assessment-to-tree relationships
- referenced tag IDs and any other dependencies
- duplicate/conflict outcomes using `tree_record_validation` rather than copied logic

Preview must classify each row as create, already exists/skip, conflict, or invalid, with an understandable reason.

**Recommended conservative write policy:**

- Create missing tree records only after explicit SuperAdmin confirmation.
- Preserve original tree UUIDs and assessment IDs to avoid generating new identities for the same records.
- Skip exact duplicates by default.
- Never silently overwrite existing coordinates, GPS accuracy, capture time, tree identity, or existing assessment history.
- Any update/overwrite path must be a separately confirmed per-record decision and must not be implemented implicitly.
- Imported assessments are historical records; do not run AI inference or rewrite their stored predictions.
- Do not create missing tag records automatically unless a later approved rule defines safe tag restoration.
- Add a new live `data_transfer.import` audit event describing the import operation.

**Activity-log import is deliberately unresolved:** activity logs must be included in exports, but do not blindly insert rows from an external `activity_logs.csv` into the live `audit_log`. That could make imported historical events appear to be native, verified events or spoof actor identity. For the first version, preserve the file in the package and report its presence in the preview; do not replay it into the operational audit log until a provenance-preserving import rule is approved.

### 5.6 Import permissions and confirmation

Proposed policy:

| Operation | Admin | SuperAdmin |
|---|---:|---:|
| Export one tree | Allow | Allow |
| Export selected trees | Allow | Allow |
| Export related assessment results | Allow | Allow |
| Export related tree activity logs | Allow | Allow |
| Upload import package | Allow | Allow |
| Validate and preview import | Allow | Allow |
| Confirm and execute import | Deny | Allow, with current-password confirmation |

The backend must enforce the policy with existing role dependencies. Frontend hiding is not security. Do not create a new permission system if the existing role dependencies are sufficient.

### 5.7 Import completion and auditability

- Show created, skipped, conflicting, invalid, and failed counts.
- Show row-level errors and allow a validation/result file to be downloaded if practical.
- Record the actor and result in the activity log.
- A partial import must be visibly reported as partial; no false all-success message.
- Use a module-specific staging/operation mechanism if needed. Do not borrow or modify Backup & Restore's private restore lock or replace its recovery flow.

---

## 6. Module 3.4.14 — Assessment Report Generation

### 6.1 Report output

The first version should provide a clean, print-optimized report view with **Print / Save as PDF**. Browser printing can produce a shareable PDF without adding a new server-side PDF dependency. Before choosing any PDF library, Codex must inspect existing dependencies and report whether a suitable one already exists. Do not add a new heavy dependency without approval.

The report should:

- print cleanly on A4 pages with sensible page breaks
- support a browser preview before printing
- display the report generation date/time and selected scope
- provide a clear filename when the browser supports a download/print title
- handle missing coordinates, missing images, and assessments with no confidence value without crashing
- be readable in both screen and print layouts

### 6.2 Report scope

Support these scope types, subject to verified project capabilities:

1. **Individual Tree** — one tree selected from a row action or detail page.
2. **Selected Trees** — explicit tree IDs from the shared table-selection mechanism.
3. **Selected Area** — trees whose valid coordinates fall inside a user-selected map polygon. Validate polygon coordinates on the backend. Do not infer a polygon from map bounds or record extents.
4. **Entire Campus / All Registered Trees** — use a confirmed official campus boundary if one exists. If no boundary is present, offer **All Registered Trees** and label the report honestly. Do not claim campus coverage based on unverified GPS extents.

For all scopes, state the scope definition and record counts in the report.

### 6.3 Report information

Include the information required by the paper when it exists in the source records:

- Tree ID / Tree Code
- geographic location (latitude and longitude; include accuracy/capture timestamp if available)
- submitted leaf assessment image
- stored predicted leaf condition
- stored confidence score, clearly labelled **model confidence**, not model accuracy
- assessment date/time
- assessment status and stored model version/name where available for traceability

Also include a concise tree-information section and report-level summary. Use stored source values; display “Not recorded” or “Unavailable” when a field is absent. Do not fabricate missing information.

### 6.4 Assessment history and summary rules

- Use existing persisted `leaf_assessments` records. Do not re-run the classifier, reclassify images, or substitute the currently active model.
- Preserve the `model_version`/model display information stored with each assessment. This is especially important because an assessment may have been produced by a model version different from the model currently configured on the server.
- A report must never claim that a confidence score is an accuracy percentage.
- Provide a predictable assessment-history rule. Recommended default: show the latest completed assessment per tree in the overview, with an optional detailed history section for all assessments in the requested date range. If the UI offers “all history”, show the original assessment date and stored result for every record.
- Handle `COMPLETED`, `UNCERTAIN`, and `FAILED` or any actual statuses according to the live schema. Do not present failed/uncertain assessments as completed predictions.
- Include summary counts such as trees in scope, trees with/without assessments, and counts by stored predicted condition. Do not calculate or display model accuracy from these records.

### 6.5 Submitted leaf images

- Resolve images through the existing authenticated image-storage/media service; do not construct public file paths or expose upload-directory paths.
- The report should embed or load the actual submitted leaf image so the printed/saved report remains useful. If the image is unavailable, show a readable placeholder and retain the assessment text.
- Preserve aspect ratio and constrain image dimensions for print. Do not modify or overwrite source images.
- If an image cannot be loaded before printing, show a warning so the user does not unknowingly print a report with missing images.
- The 3.4.14 report image requirement does not imply that 3.4.11 data exports must include image bytes.

### 6.6 Report permissions and audit

- Admin and SuperAdmin may generate reports for data they are already authorized to read, subject to backend `require_admin` enforcement.
- Record a `assessment_report.generate` (or consistent approved action name) audit event with actor, scope, selected count, and result. Do not log the report body or image bytes.
- Reports are generated on demand in the first version. Do not add persistent report storage or a report-history database unless there is an approved requirement.

---

## 7. Shared tree selection behavior

Both modules need the same definition of which trees are in scope. Reuse the Tree Records selection UI and server-side repository queries rather than maintaining two independent interpretations.

- Row selection supplies explicit VANE tree IDs.
- Server endpoints must re-resolve each ID and related records from the database; never trust client-supplied tree data as authoritative.
- “All Registered Trees” is a server-defined query scope, not a browser-side download of the current page.
- Selected-area scope must use validated geographic geometry, not a client-only list that can be tampered with.
- Keep the implementation focused. Extract a shared read-only scope helper only if both modules genuinely need it and doing so avoids duplicate query logic without broad refactoring.

---

## 8. Recommended folder structure

The screenshot supplied by the user shows the existing backend convention under `backend/app/modules/`, with one folder per module. Add two dedicated module folders following that convention; do not place all logic in `tree_registration` or `backup_restore`.

### 8.1 Backend

```text
backend/
└── app/
    └── modules/
        ├── activity_logs/
        ├── assessment_history/
        ├── assessment_results/
        ├── backup_restore/
        ├── interactive_map/
        ├── leaf_assessment/
        ├── map_filtering/
        ├── tree_photo_documentation/
        ├── tree_record_validation/
        ├── tree_registration/
        ├── user_access/
        │
        ├── offline_data_transfer/       # NEW — Paper 3.4.11
        │   ├── __init__.py
        │   ├── routes.py                 # route registration / router composition
        │   ├── admin_routes.py           # admin endpoints, if this matches current conventions
        │   ├── schemas.py                # request/response/preview schemas
        │   ├── service.py                # orchestration
        │   ├── export_service.py         # selected-record export
        │   ├── import_service.py         # stage, validate, preview, apply
        │   ├── csv_package.py            # versioned CSV package contract and ZIP writing/parsing
        │   └── validators.py             # package-level and row-level validation
        │
        └── assessment_reports/           # NEW — Paper 3.4.14
            ├── __init__.py
            ├── routes.py
            ├── admin_routes.py           # if needed by project conventions
            ├── schemas.py
            ├── service.py                # scope resolution and report data assembly
            ├── renderer.py               # print-ready HTML/report rendering
            └── templates/
                └── assessment_report.html
```

Codex must adapt the exact split between `routes.py` and `admin_routes.py` to the existing module convention. Do not create empty placeholder files merely to match this drawing. Every created file must have a real responsibility.

### 8.2 Frontend

```text
web/
└── src/
    └── features/
        ├── trees/                        # existing page; integrate entry points here
        │
        ├── offline_data_transfer/        # NEW — Paper 3.4.11
        │   ├── components/
        │   │   ├── ExportDialog.tsx
        │   │   ├── ImportDialog.tsx
        │   │   ├── ImportPreview.tsx
        │   │   └── ImportResult.tsx
        │   └── types.ts                  # only if this matches existing type conventions
        │
        └── assessment_reports/          # NEW — Paper 3.4.14
            ├── components/
            │   ├── ReportScopeDialog.tsx
            │   ├── ReportPreview.tsx
            │   └── PrintAssessmentReport.tsx
            └── types.ts                  # only if this matches existing type conventions
```

Follow the actual naming convention found in the current `web/src/features` tree. The project audit found shared API hooks/types in `web/src/api/hooks.ts` and `web/src/api/types.ts`; use those established locations if they remain current rather than creating parallel API clients.

### 8.3 Integration points

- `backend/app/main.py`: register the new routers using the existing pattern.
- `web/src/features/trees/TreesPage.tsx`: row menu, checkbox selection, bulk actions, Import and report entry points.
- Tree detail page: individual export/report action.
- Existing frontend API hooks/types: new request/response contracts.
- Existing `activity_logs` service: audit completed exports, imports, and report generation.
- Existing tree/assessment repositories: retrieve the authoritative data.

Do not create a new top-level navigation section unless a later design review specifically requires it.

---

## 9. API behavior (proposed contracts, subject to existing route conventions)

The following route names are examples to guide design, not a reason to ignore current API conventions.

### 9.1 Data transfer

```text
POST /api/v1/admin/data-transfer/exports/trees
POST /api/v1/admin/data-transfer/imports/validate
POST /api/v1/admin/data-transfer/imports/commit
```

- Export request: explicit `treeIds`, requested related datasets, and any approved scope/filter options.
- Export response: authenticated ZIP download.
- Validate request: multipart package upload; response contains a temporary stage token, schema version, row-level preview, and counts.
- Commit request: stage token, explicit confirmation, and SuperAdmin current-password confirmation. Revalidate staged data before writes.

### 9.2 Assessment reports

```text
POST /api/v1/admin/assessment-reports/preview
```

- Accept an explicit scope: one tree ID, selected tree IDs, validated polygon, or all registered trees/campus boundary ID.
- Return report data or a protected print-ready view according to existing architecture.
- The browser print view must use authenticated image routes and must not expose local server paths.

All endpoint names, verbs, and payload casing must match existing FastAPI and frontend conventions after inspection.

---

## 10. Security, data integrity, and operational safeguards

- Enforce permissions on the backend, not only by hiding controls.
- Apply upload-size, uncompressed-size, file-count, compression-ratio, and row-count limits.
- Reject path traversal, symlinks, unexpected archive members, unsupported schema versions, malformed CSV, and invalid IDs.
- Prevent spreadsheet formula injection for untrusted textual CSV cells without altering valid numeric fields.
- Use temporary/quarantine storage and clean it on success, failure, expiry, and cancellation.
- Do not overwrite existing tree GPS evidence or historical assessments implicitly.
- Do not import foreign actor audit events into the live audit log until the provenance design is approved.
- Do not run any AI inference, model training, model approval, APK generation, or model asset replacement from either module.
- Do not change the active AI model, bundled model, release history, or Android assets as part of this work.
- Do not touch Backup & Restore code or its uncommitted partial-component changes.
- Do not change unrelated user-access, map, classifier, APK release, or login functionality.
- Add tests for role enforcement, selected-record scoping, relationships, malformed packages, duplicates/conflicts, and report data correctness.

---

## 11. Open decisions and stop conditions

The audit could not establish the following. Codex must verify them and must not invent data or silently settle a product decision:

1. **Meaning of “offline”:** The audited Web Admin cannot access records without a live backend connection. The recommended first version makes the generated CSV package portable and usable offline; it does not make the Web Admin itself offline-capable. True disconnected export/import would require browser caching (for example IndexedDB), local staging, and later synchronization, which is a separate feature. Do not claim that the first version works while disconnected.
2. **Official campus boundary:** No verified boundary source was established in the audit. Do not label all records “Entire University Campus” unless an authoritative boundary or an explicitly approved definition exists.
3. **Selected-area map drawing:** Verify whether the current map stack already supports polygon drawing. If it does not, report the smallest safe option and dependency impact before adding a drawing library or implementing an approximation.
4. **Activity-log import:** Export tree activity logs, but do not write imported historical events into the live audit log without an approved provenance design.
5. **Tag restoration:** Verify actual tag fields and define what happens when referenced tag IDs do not exist in the target installation. Do not auto-create tags based on guessed fields.
6. **Overwrite behavior:** Default to skip/conflict handling. Any metadata overwrite must be explicit, reviewable, and must never silently replace GPS evidence or assessment history.
7. **Photo files for data transfer:** The first version exports photo references/metadata only. If actual photo bytes are required for 3.4.11, that changes package size, privacy, and restore behavior and needs separate approval.
8. **XLSX requirement:** CSV package is the first-version recommendation. If a single `.xlsx` workbook is required, inspect/approve the dependency and import/export design first.

If a stop condition blocks a truthful implementation, Codex should report the blocker and provide choices. It must not fabricate a boundary, claim offline functionality, silently add dependencies, or ship a misleading partial implementation.

---

## 12. Suggested implementation phases

Keep both modules independent and test incrementally.

### Phase 0 — Documentation and repository safety

- Commit this specification to `main` as a documentation-only change.
- Preserve the existing dirty feature worktree; do not mix its 11 previously reported modified files into the documentation commit.
- Do not edit application code in this phase.

### Phase 1 — Shared selection and UI entry points

- Reinspect current code and confirm the existing `TreesPage`, detail page, UI components, routes, schemas, permissions, and data repositories.
- Implement only the reusable tree-selection behavior needed by both features, keeping existing filters, row navigation, pagination, and mobile layout functional.
- Add the three-dot menu and individual/bulk action entry points.

### Phase 2 — Module 3.4.11 export

- Implement the versioned CSV ZIP contract and read-only export service.
- Add the export endpoints and authenticated download UI.
- Verify single-tree and selected-tree exports include only their related assessments and tree audit events.

### Phase 3 — Module 3.4.11 import

- Implement staging, validation, preview, SuperAdmin confirmation, conservative additive import, and result reporting.
- Keep activity-log replay disabled pending its provenance decision.
- Test malformed packages, duplicates, conflicts, and permissions.

### Phase 4 — Module 3.4.14 report generation

- Implement individual and selected-tree reports using persisted assessment data.
- Add submitted-image rendering, missing-data handling, and print/save-as-PDF layout.
- Implement selected-area or campus scope only after the boundary/map-selection gates are resolved.

### Phase 5 — Verification and handover

- Run focused backend/frontend tests, type checks, and lint/build checks that match repository practice.
- Visually inspect desktop and mobile Tree Records, menus, dialogs, selection, preview, and print layout.
- Confirm that Backup & Restore, AI model records, v20/v15 assets, APK files, Android sync, and unrelated pages remain unchanged.
- Report files changed, tests run, unresolved limitations, and confirmation that no commit/push/deployment occurred unless separately authorized.

---

## 13. Acceptance criteria

### Module 3.4.11

- Individual tree export is available from the tree row three-dot menu and tree detail page.
- Group export works only for visibly selected tree IDs and shows the selected count.
- CSV files have stable columns, preserved IDs, related assessments, and related tree activity logs.
- Export package opens as a valid ZIP and CSV files are spreadsheet-compatible.
- Import upload and validation do not mutate database records.
- Admin can preview but cannot execute import; SuperAdmin confirmation is enforced by the backend.
- Duplicate/conflict behavior is explicit; no silent GPS or assessment-history overwrite.
- Export/import operations are auditable.
- The feature does not call or modify Backup & Restore's full-system restoration flow.

### Module 3.4.14

- Individual tree report can be generated from a row menu and tree detail page.
- Selected-tree report uses the same visible selection mechanism as Module 3.4.11.
- Report includes the required tree ID, location, submitted assessment image, stored predicted condition, stored confidence, and assessment date where available.
- Report records the model version stored with each assessment; no inference or model substitution occurs.
- Missing image/data cases are clearly represented.
- User can preview and print/save as PDF.
- Selected-area/campus labels are truthful and only enabled when their geographic scope is verified.
- Report generation is auditable and does not modify assessment records.

### Shared safeguards

- Existing user changes are preserved.
- No unrelated Backup & Restore, AI/model, APK, Android, or release-management edits.
- No migrations or data-destructive actions without explicit approval.
- Tests and type checks pass for the touched areas.
