# AGENTS.md

## 1. Mission

Build and maintain **Vane**, the administrative portal and model-training workflow for the GEO Tree tamarind leaf classifier.

The current production model family for this project is **DINOv2 ViT-S/14** (`dinov2_vits14`). The current canonical disease classes are:

1. `Healthy`
2. `Spotting`
3. `Powdery Mildew`

The primary engineering objective is to improve the reliability and field generalization of this classifier through better data curation, reproducible training, honest evaluation, and verified Android packaging. The goal is not to maximize a single headline accuracy number or to introduce a newer architecture without evidence.

Vane is an operational admin product, not a replacement Android application. The Android application remains **GEO Tree**. The requested APK artifact name for this task is `vane_v18.apk`; that filename does not rename the Android application or automatically set its Android version to 18.

## 2. Current task priorities

Work in this order. Do not skip the diagnostic and data-integrity steps to get to training faster.

1. Remove the DINOv3 experiment from active code paths, model choices, training selection, and APK selection.
2. Diagnose and fix the DINOv2 `dinov2_vits14` load failure reported as `HTTP Error 504: Gateway Time-out`.
3. Verify the exact active dataset after the user's recent Powdery Mildew image removals. Do not restore removed images or silently change labels.
4. Create a reproducible dataset snapshot and train a DINOv2 ViT-S/14 candidate.
5. Evaluate the candidate against the current approved/bundled DINOv2 model using identical data and preprocessing.
6. Inspect class-specific errors and decide whether the candidate is safe to package.
7. Use the existing supported packaging pipeline to create and verify `C:\CAPSTONE.2\vane_v18.apk` (or the equivalent repository-root path if the verified repository is elsewhere).
8. Produce a factual report containing dataset counts, training configuration, evaluation results, artifact checksums, APK identity, and any unresolved limitations.

Do not start a training run until the DINOv2 loader passes a clean preflight and the dataset snapshot has been verified.

## 3. Karpathy-inspired engineering principles

Apply these principles to every model change:

- **Understand before changing.** Read the actual implementation, data flow, logs, and artifacts. Trace the failing call to its source. Do not guess from filenames or UI messages.
- **Make the smallest complete change.** Prefer a clear fix to the existing DINOv2 pipeline over a rewrite, framework migration, or new model architecture.
- **Data before cleverness.** Inspect labels, duplicates, split leakage, class balance, capture conditions, and failure examples before changing the model or adding complex losses.
- **One experiment, one hypothesis.** Change one meaningful variable at a time. Record the hypothesis, configuration, seed, dataset snapshot, code revision, and result. Do not mix unrelated changes into one run.
- **Measure, then decide.** Preserve a baseline and compare candidates on the same independent evaluation data. Training loss and validation accuracy alone do not establish improvement.
- **Make every run reproducible.** A run must be traceable to immutable inputs and a complete configuration. Prefer deterministic behavior where supported and record unavoidable nondeterminism.
- **Inspect examples, not only averages.** Review false positives, false negatives, uncertain cases, and per-class confusion. Keep image IDs and prediction details so errors can be audited.
- **Prefer simple, legible code.** Use explicit data contracts, straightforward functions, clear names, and focused tests. Avoid speculative abstractions and hidden side effects.
- **Fail loudly and safely.** A missing checkpoint, malformed dataset, unsupported export, or failed checksum must stop the relevant stage. Never silently substitute another architecture or artifact.
- **Keep the known-good path intact.** Experiments produce candidates. They do not overwrite the currently approved model, APK, or rollback artifact.

Do not describe a model as "perfect" or "production-ready" without evidence. The objective is measurable improvement and transparent limitations.

## 4. Repository and change-control rules

Before editing:

1. Confirm the actual repository root. The expected working project is `C:\CAPSTONE.2`, but verify it rather than assuming it.
2. Record the current branch, Git status, uncommitted changes, and relevant commit hash.
3. Inspect the README, `AGENTS.md`, training scripts, model loader, dataset services, database schema, model registry, evaluation code, exporter, APK packaging scripts, and relevant tests.
4. Trace the active training path from the UI/API request through job creation, worker execution, checkpoint loading, training, evaluation, registry write, export, and APK packaging.
5. Identify the active database and storage locations. Do not assume a local database and production database are interchangeable.
6. Preserve all pre-existing user changes. Do not reset, stash, clean, overwrite, or delete unrelated work.

Do not push, change remotes, rewrite Git history, force-push, deploy, restart, migrate, or modify production services unless the user explicitly requests it. Production verification is read-only.

### Product invariants to preserve

- Use **Vane** for the web admin product. The Android application remains **GEO Tree**.
- Do not perform an unrelated web redesign or change unrelated settings/navigation as part of model recovery. If a UI change is genuinely required, follow the repository's `DESIGN.md` and required design-skill instructions before editing.
- Uploading, editing, relabeling, or deleting an image must only perform that requested data operation. These actions must never start or enqueue training implicitly. Training starts only through the explicit training workflow.
- Preserve existing image management, registration/tagging, QR, GPS, maps, monitoring, offline persistence, sync, authentication, and API contracts.
- Do not alter production data or endpoints during local training and verification.

## 5. DINOv3 removal and DINOv2-only policy

The user has rejected the DINOv3 experiment and wants the established DINOv2 model restored as the only active training architecture.

### 5.1 Find all DINOv3 references

Search the repository, configuration, dependency manifests, training workers, API schemas, frontend model selectors, model registry integration, packaging code, scripts, tests, and documentation for DINOv3 identifiers and experiment-specific paths.

Classify each result as:

- active runtime/training integration;
- DINOv3-only experiment code or dependency;
- DINOv3 checkpoint or exported artifact;
- historical run metadata or report;
- shared infrastructure also used by DINOv2.

### 5.2 Remove safely

- Remove DINOv3 from active architecture selectors, API options, job dispatch, model loading, training, export, and APK model selection.
- Remove DINOv3-only code, configuration, and dependencies when no remaining code requires them.
- Delete DINOv3-only checkpoints and generated artifacts only after verifying their exact paths and confirming they are not shared, the only copy of user data, or required by another model.
- Do not delete shared PyTorch caches, shared pretrained weights, user-uploaded images, dataset snapshots, database volumes, or historical records as a shortcut.
- Keep historical run metadata read-only when removing it would damage auditability. It must not appear as an available or selectable active model.
- Do not add a DINOv3 fallback, automatic architecture switch, or mixed DINOv2/DINOv3 pipeline.
- After cleanup, prove that a training request resolves to `dinov2_vits14` and cannot dispatch DINOv3.

If a DINOv3 artifact's ownership or dependency is ambiguous, leave it untouched, isolate it from active use, and report the exact path and reason.

## 6. DINOv2 loader and HTTP 504 recovery

The observed error is:

`Could not load dinov2_vits14: HTTP Error 504: Gateway Time-out`

Do not assume the 504 is caused by the model architecture. Identify the exact URL, library call, process, and environment that returns it.

### 6.1 Diagnose the failing request

- Trace the exception to the exact DINOv2 repository or checkpoint download operation.
- Record the requested URL/host, HTTP status, timeout, runtime environment, library versions, and whether the failure occurs while fetching repository code or model weights.
- Distinguish an upstream gateway timeout from DNS, proxy, TLS, rate-limit, firewall, local timeout, corrupt cache, and package-version problems.
- Reproduce the loader independently of the full training job.
- Do not create a training run when the backbone cannot be loaded and a forward pass cannot be completed.

### 6.2 Make loading reliable

- Keep the exact supported DINOv2 ViT-S/14 model and its expected pretrained weights. Pin the repository revision or package version when the existing implementation supports it.
- Prefer an already verified local cache or an explicitly configured approved weight location over downloading the same files for every training run.
- If download is necessary, use bounded retries with exponential backoff for transient network/server failures (such as 502, 503, 504, and appropriate rate limits), a reasonable connect/read timeout, and clear logging. Do not retry indefinitely.
- Download to a temporary file and atomically move it into the cache only after the file is complete and valid. Prevent concurrent jobs from corrupting the same cache entry.
- Validate the downloaded file/archive and, when an authoritative checksum is available, verify it before loading.
- Keep cache paths configurable and persistent across worker restarts. Do not place large weights in ephemeral storage unless the platform explicitly guarantees persistence.
- Provide a clear preflight command/test that loads `dinov2_vits14`, checks the expected embedding/output shape, and performs a small forward pass on the intended device.
- Ensure the training worker does not perform repeated network downloads during epochs.
- Do not switch to DINOv3, another DINOv2 size, a random mirror, an unverified checkpoint, or a randomly initialized backbone to hide the problem.
- Do not claim the timeout is fixed until the same environment used by the training worker completes the loader preflight successfully.

If the official source is still unreachable, preserve the current active model, stop before training, and report the exact network/source blocker plus the safe cache or operator action required.

## 7. Dataset integrity after image removals

The user's recent removals of some Powdery Mildew images are intentional. The active dataset must reflect the current user-approved records.

### 7.1 Establish the source of truth

- Identify which database/collection, storage prefix, or dataset version is the current active source.
- Record the active dataset state before making changes. Do not restore deleted Powdery Mildew records from old archives, backups, ZIP files, previous snapshots, or local folders.
- Do not delete additional images as a balancing shortcut.
- Confirm whether the user's removals affected source records, dataset membership, labels, or only a draft/snapshot. Report discrepancies instead of silently reconciling them.

### 7.2 Validate every included sample

- Check image readability, dimensions, file size, label validity, and stable image ID.
- Calculate exact duplicate hashes and flag near-duplicate candidates where feasible.
- Preserve the original label, label provenance, review state, and source record.
- Do not infer ground truth from a model prediction, filename, archive name, background, leaf color, or capture condition.
- Keep questionable or unlabeled samples out of supervised training until human-reviewed; do not silently discard them from the source of truth.
- Treat background, lighting, camera angle, distance, leaf side, and capture session as metadata, never as disease classes.

### 7.3 Snapshot and split rules

Create an immutable snapshot for this training run containing stable image IDs/references, current labels, content hashes, source provenance, metadata that exists, split/group IDs, and inclusion/exclusion reasons.

- Report total eligible images and counts for `Healthy`, `Spotting`, and `Powdery Mildew` before and after exclusions.
- Explicitly report the new Powdery Mildew count following the user's removals.
- Group images from the same leaf, tree, capture session, burst, or near-duplicate set into the same split whenever the available metadata or image evidence permits.
- Use group-aware and class-aware splitting where possible. Never split near-identical images between training and validation/test.
- Keep training, validation, and locked test sets separate. Validation may guide model selection; the locked test set must not guide training, tuning, threshold choice, or checkpoint selection.
- If there is no valid independent locked test set, disclose that limitation. Do not claim independent field accuracy.
- Never rebalance validation or test data by duplication or synthetic sampling.
- Use augmentations only on training data and only when they preserve the disease evidence and plausible field appearance.

If the Powdery Mildew class is now too small or too noisy for reliable training/evaluation, do not manufacture balance or claim a reliable three-class result. Report the counts, proceed only with an explicitly qualified candidate when technically useful, and identify the additional reviewed data needed.

## 8. DINOv2 training workflow

### 8.1 Preflight

Before training, verify:

- the active architecture is exactly `dinov2_vits14`;
- the pretrained backbone and classifier head load successfully;
- the expected preprocessing, input size, normalization, embedding dimension, and class order match the existing supported implementation;
- device selection and memory are valid for the current machine/worker;
- the immutable snapshot exists and its counts match the database query;
- all splits are disjoint by stable ID and group where required;
- the current approved/bundled model and its checksum are safely preserved;
- output paths have enough space and are not production paths by accident.

Run a small batch forward pass and a short smoke-training step before the full run. A smoke test is not a performance result.

### 8.2 Establish a baseline

Evaluate the currently approved/bundled DINOv2 model on the same evaluation set and preprocessing that will be used for the candidate. Save per-image predictions and metrics. If a compatible baseline cannot be run, state why and avoid unsupported claims of improvement.

### 8.3 Train one controlled candidate

- Start from the established DINOv2 ViT-S/14 pipeline unless measured evidence justifies a focused change.
- Preserve the existing optimizer, scheduler, batch size, resolution, and fine-tuning strategy as the baseline configuration before testing changes.
- Record random seed, code revision, dataset snapshot ID/hash, class counts, split IDs, model/repository revision, preprocessing, optimizer, learning rate, weight decay, scheduler, batch size, epochs, augmentations, early-stopping/checkpoint-selection rule, hardware, and library versions.
- Use validation data for checkpoint selection and early stopping only.
- Save checkpoints and logs to a run-specific directory. Never overwrite the active/approved model during training.
- Keep a failed run and its logs for diagnosis; do not register an incomplete checkpoint as a valid candidate.
- Do not change architecture, image resolution, loss, augmentation, class weights, sampler, or thresholds all at once.

### 8.4 Handle the reduced Powdery Mildew class carefully

- Determine whether the new class distribution creates material imbalance.
- First measure a straightforward baseline with the current approved training recipe.
- Consider class weighting, focal loss, or a weighted sampler only as separate, documented experiments supported by training-set counts and validation evidence.
- Do not duplicate examples across splits. Avoid aggressive oversampling that causes the model to memorize a small set of Powdery Mildew leaves.
- Do not apply background-based rules or alter `argmax` to favor one disease.
- Inspect whether Powdery Mildew false negatives are confused with Spotting, Healthy, or uncertain/poor-quality samples. Correct source labels only through human review.

## 9. Evaluation and model improvement

A candidate is not better just because its training loss falls or its validation accuracy rises.

### 9.1 Required evaluation

For the three-class classifier, report:

- test-set size and correct/incorrect counts;
- overall accuracy and balanced accuracy;
- per-class precision, recall, F1, and support;
- macro F1;
- confusion matrix;
- per-class false positives and false negatives;
- validation metrics separately from locked-test metrics;
- confidence/calibration results when the implementation supports them;
- performance slices by background, capture condition, tree, or session when those metadata are available and sample counts make the slice meaningful.

Always state the evaluation dataset/snapshot ID and whether it is independent and locked.

### 9.2 Error analysis

- Save a reproducible CSV/JSON of per-image ground truth, prediction, class scores, confidence, image ID, split, and relevant capture metadata.
- Inspect the most consequential errors, especially Powdery Mildew versus Spotting and pale/white-background examples.
- Separate label errors, low-quality images, distribution shift, class overlap, and model errors. Do not silently relabel data to fit predictions.
- Use a small reviewed error set to form the next experiment hypothesis. Do not tune against the locked test set.
- Keep uncertainty/manual-review behavior for ambiguous or out-of-distribution images where the existing application supports it.

### 9.3 Candidate comparison and promotion

- Compare baseline and candidate with identical test images, labels, preprocessing, and metric code.
- Show absolute metric differences and per-class changes, not only a single aggregate score.
- Flag regressions in Powdery Mildew recall and Spotting recall explicitly.
- Do not promote a candidate automatically. Keep it as a candidate until the evidence and release checks support selection.
- Never overwrite the current approved model or remove the rollback artifact.

The three-class softmax scores are competing class scores, not independent probabilities that two symptoms coexist. Do not add multi-symptom claims, secondary disease labels, or co-occurrence thresholds without separately trained and validated outputs and trustworthy human-reviewed annotations.

## 10. Model registry and artifact integrity

Each completed candidate must have a manifest containing, when available:

- model version and architecture (`dinov2_vits14`);
- canonical class order;
- preprocessing and input shape;
- embedding dimension and classifier-head details;
- immutable dataset snapshot ID/hash and class/split counts;
- complete training configuration and random seed;
- code revision and environment/library versions;
- evaluation protocol and metrics;
- artifact path/reference, file size, and SHA-256;
- creation time and run ID.

Keep these concepts distinct: current APK-bundled model, current approved model, latest trained candidate, latest evaluated candidate, and active training run. A latest candidate is not automatically approved or bundled.

Write model artifacts to a new versioned path. Validate that the artifact can be reopened and produces finite outputs with the expected shape and class order. Preserve prior approved artifacts for rollback.

## 11. Android APK packaging: `vane_v18.apk`

The Android app remains GEO Tree. The requested output filename is `vane_v18.apk`.

### 11.1 Packaging boundaries

- Use the existing supported APK packaging/export process and exact asset path/format expected by the current Android model loader.
- Bundle the exact DINOv2 candidate selected for this build. Do not select `latest` implicitly if it could resolve to another artifact.
- Do not change the application ID/package name, launcher identity, app name, signing identity, API base URL, authentication, permissions, navigation, registration, QR, GPS, map, monitoring, offline storage, sync behavior, or unrelated Android functionality.
- Do not include Atlas credentials, service secrets, training endpoints, localhost URLs, debug configuration, or private keys in the APK.
- Do not replace the production Render endpoint with a local, emulator, Docker, or development URL.
- Inspect the existing `versionName` and `versionCode`. Increment them only if the documented release sequence or Android update requirement demands it. Do not set either value to 18 merely because the APK filename contains `v18`.
- If the supported packaging flow cannot select the model without unrelated Android source/configuration changes, stop and report the exact blocker rather than rewriting the app.

### 11.2 Required APK checks

Before declaring the artifact ready, verify:

- APK exists, is readable, and is a release build rather than a debug build;
- expected application ID and app version/versionCode;
- signing certificate matches the established release signing identity;
- exact selected DINOv2 model version is bundled;
- bundled model manifest, class order, preprocessing, and asset checksum match the candidate;
- APK SHA-256 and file size;
- production HTTPS API base URL remains unchanged;
- Android model loader can load the packaged artifact and complete an inference smoke test in the existing emulator/device test path when available.

Create `vane_v18.apk` at the verified repository root (expected: `C:\CAPSTONE.2\vane_v18.apk`). If that path already exists, back it up with a timestamp before replacement. Keep older APKs and model artifacts for rollback. Do not overwrite the only known-good APK.

Do not label the APK production-ready if the candidate failed evaluation gates or packaging/inference verification. It may be retained as an explicitly marked experimental candidate only when the user-requested build is technically safe and the limitation is clearly reported.

## 12. Security, data protection, and production isolation

- Never commit `.env` files, credentials, API tokens, database credentials, signing material, uploaded private images, local databases, checkpoints, model weights, or generated APKs unless the repository has an explicit release-artifact policy.
- Do not expose local training services publicly or create a tunnel.
- Keep training uploads, snapshots, logs, checkpoints, and generated candidates in their approved storage domain.
- Do not redirect local training writes to production Atlas/Render or production writes to a local database.
- Do not run destructive Docker cleanup, volume deletion, database reset, broad cache deletion, or production migration commands.
- Validate user-supplied paths and image uploads. Do not trust browser-provided filesystem paths.

## 13. Tests and acceptance criteria

Run focused tests before and after changes. Add or update tests where needed.

### DINOv3 removal

- No active UI/API/job path can select or launch DINOv3.
- DINOv2 training selection resolves to `dinov2_vits14`.
- DINOv2 is not silently replaced by another architecture when loading fails.

### DINOv2 loader

- Preflight loads the intended pretrained DINOv2 weights in the actual worker environment.
- Cache hit works without a network request.
- A transient 5xx/504 is retried within bounded limits.
- An incomplete/corrupt download is rejected and never installed as a valid cache entry.
- A failed load leaves the current approved model untouched and creates no misleading completed training run.

### Dataset and training

- Snapshot counts match the active dataset query, including the reduced Powdery Mildew count.
- User-removed images are not restored.
- No exact duplicate or group leakage exists across splits where IDs/metadata allow detection.
- Smoke training completes; full training records its configuration and logs.
- Candidate artifact reopens and passes inference shape/finite-output checks.

### Evaluation and packaging

- Baseline and candidate are evaluated with the same locked test data and preprocessing.
- Per-class metrics and confusion matrix are generated.
- APK contains the exact selected DINOv2 artifact and passes identity/signature/checksum checks.
- Existing app behavior, production endpoint, and rollback artifacts remain intact.

Do not weaken or delete tests to make changes pass. Clearly mark tests as passed, failed, blocked, or not run. A skipped test is not a pass.

## 14. Execution discipline

- Execute the requested work end to end where the repository and environment permit. Do not stop after writing a plan if the implementation can be completed safely.
- Do not ask the user to repeat details already stated here or in the repository.
- If a destructive action, production mutation, unavailable credential, or ambiguous data deletion is encountered, stop only that action, preserve the safe state, and report the blocker.
- Keep changes focused on DINOv3 removal, DINOv2 reliability, dataset integrity, training/evaluation, and the requested APK. Do not perform an unrelated Vane UI redesign.
- If a web UI change becomes necessary, inspect the project's current design brief and follow the repository's required design skill instructions before making visual changes.
- Keep logs and reports concise but complete. Do not bury a failure behind a success summary.

## 15. Final report format

At completion, provide:

1. Verified repository path, branch, initial/final Git status, and commit hash.
2. DINOv3 references removed from active paths and the exact DINOv3-only files/artifacts deleted or intentionally retained, with reasons.
3. Exact root cause of the DINOv2 HTTP 504 and the fix; include the loader preflight result and cache behavior.
4. Active dataset source, snapshot ID/hash, total eligible images, per-class counts, and the updated Powdery Mildew count.
5. Split/group methodology and any leakage or label-quality limitations.
6. Training run ID, seed, architecture, preprocessing, full hyperparameters, hardware, duration, and checkpoint selected.
7. Baseline-versus-candidate validation and locked-test metrics, confusion matrix, and notable false positives/negatives.
8. Whether the candidate was accepted, kept experimental, or rejected, and why.
9. APK output path, file size, SHA-256, application ID/version, signing verification, and exact bundled model version/checksum.
10. Tests run with exact pass/fail/blocked/not-run counts.
11. Confirmation that production endpoints, app identity, existing active model, and rollback artifacts were preserved.
12. Remaining risks or manual actions. Do not claim success for an unverified step.

The task is complete only when the DINOv2 loader works in the training environment, the updated dataset is accounted for, the candidate is honestly evaluated, and the requested APK is verified or a specific blocker is documented.


---

# Project Instruction Addendum â€” VANE Admin Onboarding & Help Center

> **Merge this section into the active root `CLAUDE.md`; do not replace the existing engineering charter.** Preserve all existing architecture, deployment, security, data-protection, AI/model, Android, and Museum-isolation instructions. The repository snapshot supplied for this task contains older GEO Tree charter files and does not show a root `CLAUDE.md`, so inspect the actual checkout before editing project instructions.

## Feature Goal

Implement a client-friendly onboarding and in-app help system for the existing React + TypeScript + Vite administration website. The client-facing product is referred to as **VANE** in the current brief. Use the current application's configured brand assets and visual design; do not perform a broad repository rename merely to update tutorial copy. Never rename API routes, Python package names, MongoDB collections, Android application identifiers, Docker resources, deployment services, or other internal identifiers for this feature.

The feature consists of:

1. A welcome modal shown after an administrator's first successful sign-in.
2. A short guided tour that highlights real page elements and can be skipped or replayed.
3. A contextual question-mark help control available on every authenticated admin page.
4. A centralized Help Center with page guides and a way to replay the introduction.
5. Page-specific illustrated help content stored separately from business logic.

Keep all explanations in plain language focused on what a client sees, what they can do, and what happens after an action. Do not explain APIs, database schemas, model architecture, server internals, or developer-only implementation details in client-facing copy.

## First-Login Welcome Modal

Display the modal only after authentication has resolved and an administrator has entered the protected admin application. Do not show it on the login screen, while authentication is loading, to unauthenticated visitors, or to Field Tester accounts.

Suggested copy:

- Title: **Welcome to VANE Admin!**
- Description: **Your central workspace for managing tamarind tree records, field information, leaf assessments, and application users.**
- Primary action: **Start Guided Tour**
- Secondary action: **Explore on My Own**
- Tertiary action: **Skip for Now**
- Checkbox: **Don't show this again**

Behavior must be explicit and tested:

- `Start Guided Tour`: launch the real guided tour; mark onboarding complete only after the tour reaches its final step.
- `Explore on My Own`: close the modal and persist an `explored` state so the user is not prompted on every subsequent login.
- `Skip for Now`: close for the current browser session only; do not record completion. It may be offered again on a later session.
- `Don't show this again`: persist a user-specific suppression choice.
- Closing the modal with Escape or its close control must behave like `Skip for Now`, not silently count as completion.
- Users must always be able to reopen the introduction from the Help Center.

Prefer the existing authenticated user ID (or another stable immutable account ID) as the per-user storage key. Do not key preferences by a display name. Use versioned keys so a later major tutorial revision can be shown intentionally. Browser-local persistence is acceptable for this feature; avoid adding a backend schema or endpoint unless the active repository already has a suitable user-preferences mechanism. Document that browser-local preferences do not automatically synchronize across devices.

## Guided Tour

Build a short, skippable, route-aware tour that takes approximately 1â€“2 minutes. It must highlight real elements in the live UI, not just display a sequence of decorative screenshots. Add stable `data-tour` attributes to the relevant controls/sections and avoid brittle selectors based on incidental CSS class names.

The tour should introduce the major workflow:

1. Dashboard overview and recent activity.
2. Tree Records search, filters, and opening a record.
3. Tree Map markers and selecting a tree.
4. Leaf Assessments and the distinction between historical evidence and training images.
5. Classifiers and managing class images.
6. Models & Training status and validation information.
7. Mobile Settings, including App release, AI model, and Dataset tabs.
8. Users and role access.
9. Activity Log.

A tour step may navigate to another existing route. Maintain the current step across that navigation and wait until the target element is mounted before positioning the callout. Provide Previous, Next/Finish, Skip Tour, and a visible progress indicator. If a target cannot be found or a page fails to load, fail gracefully with a helpful fallback rather than leaving an invisible overlay or blocking the user. Respect reduced-motion preferences.

Do not add a new tour dependency without first checking whether the current dependencies and existing UI primitives can support an accessible implementation. The supplied snapshot's `web/package.json` does not list a product-tour package.

## Contextual Page Help

Provide a small `?` button near the page heading, preferably at the upper-right of the page header. Every authenticated admin route must have exactly one working help entry point, including detail and map routes. Use the shared page-header/layout components where possible; add a fallback for any route that does not render the shared page header.

Clicking `?` opens a responsive contextual help panel. Each guide must contain these four sections:

1. **What is this page for?**
2. **What can you do here?**
3. **How to use the main features** (short numbered instructions)
4. **Important reminders**

Include the page's own illustration, a link to the full Help Center, and a way to start/replay the guided tour. Keep the panel dismissible, keyboard accessible, and usable on small screens.

## Help Center

Add a persistent **Help Center** link near the bottom of the admin sidebar, above the signed-in account section. Add a protected `/help` route using the existing application shell and access rules.

The Help Center should include:

- A short Getting Started introduction.
- A Start Introduction / Replay Guided Tour action.
- Searchable or clearly grouped page guides.
- A quick way to open the guide for the current page.
- A concise, client-friendly FAQ/reminders area where it adds value.

Do not require the client to watch one long video or read one long manual to learn a feature. Keep help content contextual and scannable.

## Page Guide Registry

Keep guide copy and route matching in a centralized help-content module, separate from page business logic. Match the routes in a specificity-safe order, especially `/trees/map` before `/trees/:treeId`, `/field-evidence/map`, and `/classifiers/:classId` before their parent routes. Mobile Settings help must change with its active `tab` query parameter.

Use these page-specific topics, verified against the current route/component structure:

| Route | Page | Guide content |
|---|---|---|
| `/` | Dashboard | Explain live summary cards, charts, recent activity, quick links, and the model/status summary. Never invent or hardcode metrics. |
| `/trees` | Tree Records | Explain Tree Code search, active/archived/all status, photo and tag filters, sorting, pagination, and opening a row. Explain that GPS coordinates are field evidence and are not edited here. |
| `/trees/:treeId` | Tree Record detail | Explain the registration photo, GPS position/accuracy, descriptive details, tags, map link, and historical leaf assessments. Explain archive/restore accurately: archiving hides a record from active lists/field devices after sync; it does not delete its photos or assessment history. |
| `/trees/map` | Tree Map | Explain valid-GPS tree markers, search/status/tag filters, marker or list selection, selected-tree details, and the separate count of records without valid GPS. |
| `/field-evidence/map` | Field Evidence Map | Explain that evidence is grouped by tree location and can include registration photos and leaf-assessment records. Explain selecting a marker, reviewing the evidence list, and opening a tree or historical scan. |
| `/assessments` | Leaf Assessments | Explain search/filter by tree, status, predicted condition and date range; opening a scan; and viewing the evidence map. Failed attempts are also historical records. Historical scans are read-only, and later model versions do not rewrite old results. |
| `/images` | Images | Explain the separate Registration, Training, and Evidence collections. Registration images belong to tree records; training images are curated per classifier; assessment evidence is read-only. Do not imply that field scans automatically become training images. |
| `/tags` | Tags | Explain creating/editing web-only tags with a name, colour, and optional description. Tags organize tree records and are not the same as leaf-classifier labels. |
| `/classifiers` | Classifiers | Explain that these are leaf-condition classes, not general tree tags. Cover adding/renaming classes, opening Manage Images, image counts/readiness, and safe deletion confirmation. |
| `/classifiers/:classId` | Classifier training images | Explain supported image upload/drag-and-drop, reviewing upload results, selecting/deleting images, and duplicate rejection. A successful change queues the existing model rebuild workflow automatically. Field assessment photos are not added automatically. |
| `/models` | Models & Training | Explain model status, active version, training/validation counts, validation metrics, confusion matrix, jobs, and version history. A rebuild is available only when readiness checks permit it. Explain that validation metrics describe the evaluated dataset and are not a guarantee of field accuracy; a failed new run leaves the previous active model in place. |
| `/mobile?tab=release` | Mobile Settings â€” App release | Explain the exact APK served by the download route, release history, checks, QR code, download link, and checksum. Do not claim a release is published or healthy unless the live page says so. |
| `/mobile?tab=model` | Mobile Settings â€” AI model | Explain the installed mobile model profile and recorded evaluation details in plain language. Do not present web training metrics as a guarantee of on-device field performance. |
| `/mobile?tab=dataset` | Mobile Settings â€” Dataset | Explain ZIP archive upload, validation report, per-class counts, excluded/flagged files, manifest download, and archive status. Uploading validates/stages an archive; it does not replace the active training dataset, start training, or change installed phones. |
| `/users` | Users | Explain listing/searching accounts, creating/editing accounts, assigning roles where permitted, account status, and password management. Explain role boundaries: Super Admin has full admin control; Admin has field/data/classifier capabilities but cannot grant Super Admin unless authorized; Field Tester uses the Android field app only. Initial passwords are shown once and must be passed securely outside the app. Users cannot change their own role. |
| `/activity` | Activity Log | Explain filtering by area and person, reading the actor/action/time, and pagination. Clarify that entries record significant actions and do not contain passwords or tokens. |
| `/help` | Help Center | Explain finding guides, opening contextual help, and replaying the introduction. |

Before finalizing help text, inspect the active page source and update any wording that no longer matches the live controls. Never invent buttons, filters, permissions, status meanings, or workflow outcomes.

## Illustrations and Visual Treatment

Use the illustrations provided in the VANE onboarding kit. Copy them into a stable public asset folder such as `web/public/help/illustrations/` while preserving descriptive filenames. The manifest maps each image to a route. Keep the assets separate from API/business logic so the guide copy and artwork can be updated independently.

The illustrations are decorative learning aids, not screenshots of the live application. Do not present generated example values, mock tables, or mock labels as actual VANE records. Build the real onboarding/help UI using current components, real routes, real controls, and actual data. Keep image alt text descriptive and avoid redundant decoration for screen readers.

## UX, Accessibility, and Safety

- Match the existing website palette, typography, spacing, cards, buttons, modal and drawer patterns.
- Keep the interface restrained; a small `?` control should not dominate the page.
- Ensure responsive behavior, keyboard navigation, accessible names, focus management, Escape handling, and reduced motion.
- Do not cover destructive actions or important status messages with tour overlays.
- Do not show sample metrics as live values.
- Do not expose user email addresses or private data in illustrations or tutorial screenshots.
- Do not change backend data, model-training behavior, authentication rules, role enforcement, Android flows, deployment, hosting, or production records for this help feature.
- Keep content concise, practical, and client-facing.

## Required Tests and Completion Report

Add tests for:

- First-login modal display after authentication, and correct exclusion of logged-out/Field Tester users.
- Per-user onboarding state, `Explore on My Own`, `Skip for Now`, `Don't show this again`, tour completion, and reopening the tour.
- Contextual help route matching for all listed routes, including route specificity and Mobile Settings query tabs.
- The question-mark control being present and actionable on every admin page.
- Help Center navigation and page-guide search/open behavior.
- Tour Previous/Next/Skip/Finish, route transitions, missing targets, keyboard dismissal, and reduced-motion fallback as practical.

Run the existing web test suite, typecheck, and production build. Report exact commands and results. Do not claim completion if any of these were not run or if tests fail. Preserve all existing tests and unrelated features.

