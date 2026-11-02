# AGENTS.md

## Mission

Build and maintain GEO Tree as a reliable offline-first Android app with a separate, local-only web console for managing leaf-image datasets, training models, evaluating them, and packaging approved model versions into Android APKs.

The web console is a model-development tool. It is not a replacement for the production Android backend.

## Non-negotiable boundaries

1. **Do not modify tree tagging.** Do not change tree registration, tree IDs/tags, QR/tag generation or scanning, GPS/geotagging, maps, navigation, tree records, monitoring workflows, offline storage, or their sync/API contracts. If a model-console requirement appears to need one of these changes, stop and report the conflict rather than changing it.
2. **Preserve production connectivity.** The Android app must retain its existing Render API base URL, MongoDB Atlas-backed production flow, authentication, and existing environment/configuration. Never replace production endpoints with localhost, Docker service names, emulator addresses, or development URLs. Never point the Android app at the local training database.
3. **Keep training local.** The web console and its training data/artifacts must run locally through the existing Docker setup or a minimal extension of it. They must not write to Render or Atlas. Do not expose the local console publicly or create a tunnel unless explicitly requested.
4. **Do not invent model results.** Accuracy, precision, recall, F1, test counts, and pass/fail status must come from an actual reproducible evaluation. Never hard-code a target score or claim a model passed without running the evaluation.
5. **Protect data and secrets.** Never commit `.env` files, credentials, private datasets, uploaded images, trained weights, checkpoints, or generated APKs. Keep large/local artifacts outside normal Git history and document their local storage paths.
6. **Preserve existing behavior.** Do not redesign unrelated screens, change application architecture without evidence, or upgrade dependencies just because newer versions exist.

## Inspect before editing

- Confirm the actual repository root, current branch, working-tree state, remotes, and project structure. Do not assume a path from an old conversation or edit a backup/recovery copy.
- Read the existing `README`, Gradle files, Docker Compose files, `.env.example` files, FastAPI routes, model-training scripts, inference/preprocessing code, and tests before choosing an implementation.
- Find the actual Android model format, loader, input dimensions, normalization, class ordering, and asset path. Follow the current inference pipeline; do not assume TFLite, ONNX, PyTorch, or TorchScript until verified.
- Identify the actual production API configuration and add regression checks proving it remains unchanged.
- Record the baseline test results before making changes. If a baseline test cannot run, state exactly why.

## Engineering style

- Prefer the smallest complete solution. Make direct changes; avoid speculative abstractions, frameworks, service layers, and configuration systems.
- Read the code, trace the real data flow, then edit. Do not rewrite working modules to make them look cleaner.
- Keep functions focused and names concrete. Avoid clever code, hidden side effects, duplicate sources of truth, and unnecessary indirection.
- Reuse the current stack and established project conventions. Add a dependency only when the existing stack cannot reasonably do the job.
- Make state transitions explicit: dataset draft, dataset snapshot, training run, evaluated candidate, approved model, and APK build.
- Fail loudly and explainably. Surface actionable errors in the web UI and logs. Do not silently skip images, classes, tests, or model-conversion steps.
- Prefer deterministic commands and reproducible outputs. Record configuration, dataset version, random seed, code revision, and artifact checksum for every training run.
- Do not weaken or delete tests to make a change pass. Add focused tests for new behavior.

## Local model-training console

The console must be accessible in a local browser and use Docker-managed local services and persistent volumes. Keep its data store and uploaded files separate from production Atlas data.

Required capabilities:

- Show the currently bundled Android model and its version, architecture, class labels, input/preprocessing details, artifact checksum, and the date/source of its evaluation when known.
- Maintain a dataset library for the existing classes: `Healthy`, `Spotting`, and `Powdery Mildew`, unless the repository proves that its canonical labels differ. Do not silently rename or reorder classes.
- Upload individual images and batches; preview images; assign or correct labels; edit supported metadata; search/filter; and delete records with confirmation.
- Validate file type, file size, image readability, dimensions, label validity, and duplicate content. Show rejected files and the reason for rejection.
- Track every image's dataset membership and split. Keep training, validation, and test data distinct.
- Support immutable dataset snapshots so a training run can always be reproduced against the exact images and labels used.
- Show dataset counts by class and split, class imbalance, missing labels, duplicates, and validation warnings before training.
- Start, monitor, cancel safely, and inspect training runs. Show real progress, logs, configuration, and failure reasons.
- Register each resulting model as a versioned artifact. Keep the prior approved model available for comparison and rollback.

Do not build a generic dataset platform. Build only what this repository's current model pipeline needs.

## Evaluation rules

- Find and use the repository's real evaluation pipeline where possible. If it is inadequate, improve it with the smallest defensible change.
- Evaluate a candidate against a fixed, held-out test set that was not used for training, checkpoint selection, hyperparameter tuning, or threshold tuning.
- Prevent image leakage across splits. Detect exact duplicates by content hash; where feasible, flag near-duplicates and images from the same capture/session that may leak across splits.
- Use stratified splits when creating a new split, and show per-class sample counts. Do not silently create a misleading test result when a class has too few samples.
- Report at minimum: test-set size, correct/incorrect counts, overall accuracy, per-class precision/recall/F1, macro F1, and a confusion matrix. Show class support and clearly label validation metrics versus final test metrics.
- Compare every candidate with the currently approved model on the same test set and preprocessing pipeline.
- Make pass/fail gates explicit and configurable. Do not invent a numeric accuracy target. A model with missing classes, invalid artifacts, incompatible preprocessing, or incomplete evaluation cannot be approved.
- Keep historical results immutable. If labels or the test set are changed, create a new dataset/test-set version and clearly identify that results are not directly comparable.

## Model registry and APK packaging

- Distinguish the **model currently bundled in the APK** from the **latest trained candidate** and the **latest approved model**.
- Store a manifest for every model containing at least: version, architecture, class order, preprocessing, input shape, training dataset snapshot, training configuration, code revision, evaluation metrics, artifact path, SHA-256 checksum, and creation time.
- Verify that an exported candidate is compatible with the Android app's current model loader before offering an APK build.
- Build the APK using the existing Android Gradle project and the selected model artifact. Do not replace the inference runtime or change the model architecture unless the existing format cannot support the requested workflow and the reason is documented.
- Copy the chosen model into the exact asset location and format expected by the existing Android code. Include or embed its manifest/version so the app can identify the bundled model.
- Preserve all existing Render/Atlas production endpoints, auth, API behavior, application ID, signing setup, and unrelated app features. Do not bake local training URLs or secrets into the APK.
- Show the selected model version, build variant, build result, APK path, file size, checksum, and build logs. Provide a local download/copy action.
- Keep previous model artifacts available. Never overwrite the current approved model or the only known-good Android model during training or export.
- APKs and model binaries are build outputs, not source files; keep them out of Git unless the repository already has a deliberate, documented release-artifact policy.

## Local security and reliability

- Bind the console to localhost by default. Do not expose it to the LAN or internet unless explicitly requested.
- Do not add arbitrary shell execution to the web UI. The backend may invoke only fixed, allowlisted training/export/Gradle commands with validated arguments.
- Validate upload paths and filenames; prevent path traversal; generate server-side storage names; never trust user-supplied paths.
- Use persistent Docker volumes for local metadata and artifacts. Document backup and restore behavior.
- Make long-running jobs visible and recoverable after a page refresh or service restart where practical. Do not report a job as complete until its process and output validation have succeeded.

## Git and cleanup rules

- Work only in the verified active repository. Never modify backup, recovery, or unrelated project folders.
- Remove repository-owned APK files and obsolete Claude instruction Markdown files only as explicitly requested. Before deletion, list the exact paths; delete only matching files inside the active repository. Do not delete source code, model weights, datasets, signing material, or unrelated Markdown documentation.
- Keep this `AGENTS.md` as the active repository guidance. Do not recreate `CLAUDE.md` unless explicitly requested.
- Create a focused feature branch if the repository is on a shared/default branch and the working tree permits it. Never discard pre-existing user changes, force-reset, force-push, or rewrite history.
- Make small, meaningful commits. Do not commit secrets, datasets, model binaries, checkpoints, APKs, logs, or local databases. Check `git status` and the staged diff before every commit.
- Do not push or change Git remotes without explicit authorization. Report the branch and commit hashes at the end.

## Verification and completion report

Run the existing test suite before and after implementation, then add/run tests for:

- local Docker startup, health checks, persistence, and production-data isolation;
- image upload, validation, duplicate handling, label CRUD, dataset snapshots, and deletion;
- split integrity and duplicate/leakage checks;
- training job lifecycle, cancellation, logs, and error handling;
- reproducible evaluation and correct metrics/confusion matrix;
- model registry, checksum verification, and rollback safety;
- model export compatibility and APK packaging;
- unchanged production endpoint configuration and unchanged tree-tagging workflows.

At completion, report:

1. What changed and what was deliberately left untouched.
2. Exact local startup commands and local web URL.
3. Docker services, ports, volumes, and local data/artifact paths.
4. Dataset counts and actual model evaluation results, including per-class metrics and test-set sizes.
5. Available model versions and which one is bundled in the APK.
6. APK build command, output path, size, and SHA-256 if a build was completed.
7. Tests run and exact pass/fail counts. Clearly disclose anything not run.
8. Git branch, commits, working-tree status, and whether anything was pushed.
9. Any remaining limitations or manual steps.

A task is not complete because the UI exists. It is complete only when the local upload-to-evaluation-to-model-registry-to-APK workflow works end to end and the protected production/tagging behavior has regression coverage.
