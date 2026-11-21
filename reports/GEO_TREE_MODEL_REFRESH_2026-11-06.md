# GEO Tree Model Refresh Report — 2026-11-06

## Release decision

**Dataset promotion and mixed-symptom approval remain blocked; the requested v15 candidate APK has now been built and verified.** The current corpus has no new tree/session-independent locked test set; 303/460 images lack capture-group metadata; 66 of 131 perceptual-hash near-duplicate candidates span the existing v15 train/validation split; and there are no independently reviewed symptom-presence labels for mixed cases. These gaps prevent a defensible field-performance claim and independently validated co-occurrence behavior. The APK packages existing v15 without retraining and is clearly a candidate, not a newly approved model.

The next registry model version would be **v16** (the source AI registry currently ends at v15). No v16 run or artifact was created. Existing model v15 was exported and packaged in Android version 0.8.5/code 16; no new model training or independent test evaluation was performed.

## 1. Repository and changes

- Repository: `C:\CAPSTONE.2`
- Branch: `feature/local-model-console`
- HEAD at inspection: `88ad4b24fa88b4e6ca25e8df4b11ae8e83282ffa`
- Remotes were inspected; nothing was fetched, pushed, or changed.
- The pre-existing worktree already contained edits to `AGENTS.md`, `README.md`, `android/app/build.gradle.kts`, the bundled head and manifest, `LeafModelStore.kt`, and Android model tests; it also contained the two refresh instruction files, `backend/scripts/add_classifier_images.py`, its tests, and existing reports. For the requested v15 APK build, I changed the Android version to 0.8.5/code 16, replaced only the three `leaf_model` bundle files after verifying an external v10 asset backup, and updated bundled model/version-precedence tests. The new candidate APK and this report are local outputs. No commits or pushes were made.
- No commits, pushes, deployments, resets, or destructive Docker operations were performed.

## 2. Local Docker environment

The existing `geo_tree` Compose project was already running and healthy. The backend health endpoint returned `{"status":"ok","service":"geo-tree-api","database":"ok","ai":"enabled","imageStorage":"local"}`.

| Service | Local binding | Persistent data |
|---|---|---|
| `web` | `127.0.0.1:5173` | — |
| `backend` | `127.0.0.1:8000` | `geo_tree_uploads`, `geo_tree_ai_data`, `geo_tree_dataset_archives`, `geo_tree_model_console_data` |
| `mongodb` | `127.0.0.1:27019` → container 27017 | `geo_tree_mongodb_data` |
| `apk-builder` | internal port 8020; not host-published | `geo_tree_model_console_data`, `geo_tree_gradle_cache`, `geo_tree_android_sdk` |

The local backend uses `mongodb://mongodb:27017` and database `geo_tree`; it is separate from Atlas. The audit and review files are in the persistent model-console volume at `/app/local_console_data/refresh-review-20261106/`.

The separate `geo_tree_model_console` metadata database contains 157 `console_images` records, with 0 console snapshots, runs, models, or builds. The 460-row source library audited below is `geo_tree.classifier_images`; the 157 console records overlap a subset of that source library. I did not import or alter the console records or create a console training snapshot.

Local startup, if needed: `docker compose up -d --build`. Web Admin URL: `http://localhost:5173`. API health URL: `http://localhost:8000/api/v1/health`. Do not use `docker compose down -v`; that would delete named-volume data. The audit directory can be backed up with `docker run --rm -v geo_tree_model_console_data:/data:ro -v <host-backup-dir>:/backup alpine tar -czf /backup/geo_tree_model_console_data.tar.gz -C /data .`. Restore only into a separate/empty volume while services are stopped; no backup or restore was needed for this audit.

## 3. Dataset audit

The active local classifier source contained **460** labeled, readable images at dataset version **231**:

| Canonical label | Total | New since v10 | v15 train | v15 validation |
|---|---:|---:|---:|---:|
| Healthy | 130 | 74 | 101 | 29 |
| Spotting | 168 | 87 | 134 | 34 |
| Powdery Mildew | 162 | 50 | 133 | 29 |
| **Total** | **460** | **211** | **368** | **92** |

All 460 active records had a canonical class, their stored images were readable, and no image-read errors were found. Uploaded-content SHA-256 values were unique (0 exact duplicate pairs). No existing labels were changed. No older records were found to have label or metadata updates after the v10 cutoff. The 211 uploads were already present in v15 training/validation; they cannot serve as a new final test set.

Contact-sheet review produced **458 background suggestions**, explicitly pending human confirmation, and left 2 ambiguous images as `unknown`. The suggestions are metadata only; they were not added as disease classes and were not used to relabel or filter images.

| Disease label | natural_foliage | handheld_soil_or_leaf_litter | white_or_pale_sheet | blue_sheet | dark_material | unknown | Total |
|---|---:|---:|---:|---:|---:|---:|---:|
| Healthy | 8 | 16 | 21 | 74 | 11 | 0 | 130 |
| Spotting | 9 | 21 | 18 | 106 | 14 | 0 | 168 |
| Powdery Mildew | 25 | 38 | 49 | 39 | 9 | 2 | 162 |

The new uploads are notably condition-skewed: the 74 new Healthy and 87 new Spotting images appear on blue sheets; the 50 new Powdery Mildew images include 36 blue-sheet and 14 natural-foliage captures. The full dataset has examples of each class in all five known background categories, but the condition mix is not balanced.

There are **111 recorded capture-group IDs covering 157 images** (Healthy 27 images/16 groups; Spotting 44/36; Powdery Mildew 86/59). **303 images have no group ID**, including all 211 uploads since v10. No EXIF capture date, camera make, or camera model was present. `source_part` is retained as batch metadata, not treated as a verified session:

| Recorded source part | Healthy | Spotting | Powdery Mildew | Total |
|---|---:|---:|---:|---:|
| Annah | 11 | 11 | 29 | 51 |
| Kyla | 5 | 10 | 10 | 25 |
| part 1 | 11 | 10 | 10 | 31 |
| part 2 | 0 | 0 | 37 | 37 |
| spotting-white | 0 | 13 | 0 | 13 |
| Unknown | 103 | 124 | 76 | 303 |

A dHash screen at Hamming distance ≤5 produced **131 near-duplicate candidates**. These are candidates, not confirmed duplicates. **66 candidate pairs cross the existing train/validation split**, including 14 cross-label pairs; they have not been individually adjudicated or grouped. The known 111 capture groups do not cross v15 train/validation, but the group check cannot resolve missing metadata or these visual-similarity candidates. The v15 split therefore is not certified leakage-free at the strongest available level.

## 4. Review queues and snapshot

The review queue contains **23 archive-labeled Spotting images** from `data-sets-spotting.zip`: 13 are current active source records and 10 occur only in the legacy benchmark. Their Spotting labels are preserved and flagged for per-image expert confirmation; archive-level labels alone are not accepted as ground truth. The symptom queue contains all 460 active records with both symptom states explicitly `unknown`.

Artifacts are stored in the local persistent `geo_tree_model_console_data` volume:

- Audit manifest: `/app/local_console_data/refresh-review-20261106/review_manifest.csv`
- Snapshot/audit ID: `geo-tree-refresh-2026-11-06-dataset-v231`
- Manifest SHA-256: `e98675a2bf1ea537b4a65cbd5db3a29a461a16da61fbc327cb91bfafdfb07a74`
- Label review queue: `.../label_review_queue.csv` (13 active + 10 legacy-only rows)
- Symptom annotation queue: `.../symptom_annotation_queue.csv` (460 rows)
- Near-duplicate review: `.../near_duplicate_candidates.csv` (131 pairs)
- Contact sheets: `.../contact_sheets/`

This is an **audit/source manifest**, not an immutable training snapshot: it references the existing source images by stable path and checksums and preserves the reconstructed v15 train/validation split, but it does not copy images into a new release snapshot or create a test split. No new tree/session-independent locked test set exists. The old 47-image v4/v10 benchmark remains a legacy comparison only.

## 5. Training, registry, and evaluation

No refresh training run was started because a credible split cannot be established from the current data. The latest local source AI model is **v15**, trained at dataset version 231 with job `68e342582eaa42afbd4f524b247d0ef7`; architecture remains frozen DINOv2 ViT-S/14 CLS features (384 dimensions) plus a balanced logistic-regression head. Its recorded configuration uses seed 42, grouped stratified 80/20 train/validation, C grid `[0.01, 0.1, 1.0, 10.0]`, selected C `10.0`, and max iterations 5000. Artifact: `/app/ai_data/models/model_v15.npz`, SHA-256 `d19528a543470fe540e9234e60003aa2bf919cb43375789d2326a3064eea4516`.

Statuses remain separate:

| Status | Version/state |
|---|---|
| Bundled in preserved old APK `geotree-0.8.4.apk` | v10 |
| Bundled in new candidate APK `geotree-0.8.5-v15-candidate.apk` | v15 |
| Latest trained local model in source AI registry | v15 (job `68e342582eaa42afbd4f524b247d0ef7`) |
| Latest active local classifier | v15 (now bundled in the candidate; no independent release approval) |
| Refresh-trained / independently evaluated candidate | none |
| Latest approved local-console model | none |
| Active refresh training run | none |
| Next registry version if a new run is later justified | v16 |

The v15 registry records **validation-only** metrics: 89/92 correct, accuracy 0.9674, balanced accuracy (macro recall) 0.9689, macro F1 0.9673. Per-class validation metrics:

| Actual class | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Healthy | 0.9667 | 1.0000 | 0.9831 | 29 |
| Spotting | 1.0000 | 0.9412 | 0.9697 | 34 |
| Powdery Mildew | 0.9333 | 0.9655 | 0.9492 | 29 |

Confusion matrix (actual rows; predicted columns ordered Healthy, Spotting, Powdery Mildew):

| | Healthy | Spotting | Powdery Mildew |
|---|---:|---:|---:|
| Healthy | 29 | 0 | 0 |
| Spotting | 0 | 32 | 2 |
| Powdery Mildew | 1 | 0 | 28 |

These scores are from the existing model's validation split. They are not independent field accuracy and have no group-level uncertainty interval. No refresh candidate was evaluated against the 47-image legacy set. Historical benchmark results remain: v4 = 41/47 accuracy 0.8723, balanced accuracy 0.8341, macro F1 0.8465; v10 = 40/47 accuracy 0.8511, balanced accuracy 0.8155, macro F1 0.8309. On the v10 legacy test, per-class precision/recall/F1/support is Healthy 0.8333/0.7143/0.7692/7, Spotting 0.9333/0.7778/0.8485/18, Powdery Mildew 0.8077/0.9545/0.8750/22. That benchmark has 40 recorded groups, but 37/47 images share a source-part value with training records and it is not a new independent test.

No new thresholds, calibration, final-test metrics, per-symptom metrics, confusion matrix for symptom outputs, or group-level intervals were produced. Those values would be fabricated without a validated candidate and a new locked test set.

## 6. Mixed symptoms

**Mixed-symptom detection is not trained or enabled.** Existing records have one mutually exclusive disease class and do not support independently verified symptom presence/absence. The 460-row review queue leaves `powdery_mildew_present=unknown` and `spotting_present=unknown`; no unreviewed symptom was converted to absent. No secondary finding or forced Powdery Mildew override was added. The existing three-class model remains usable as-is.

To complete this feature, reviewers must independently annotate both symptoms as present/absent/unknown per image, preserve provenance, reviewer role, timestamp, confidence/adjudication, and (where available) severity and evidence region. Mixed cases need both symptoms marked present; Healthy needs reviewed evidence for absence of both. Training, validation, and a new locked test must group by verified leaf/tree/session, include positives and negatives for each symptom, and span capture backgrounds. Only then can binary heads and thresholds be evaluated on grouped validation and a cautious secondary finding be considered.

## 7. Android compatibility and APK

The existing v15 model was exported and packaged into a candidate APK. Android source retains the Render release URL `https://geo-tree.onrender.com`, application ID `com.geotree.app`, versionName `0.8.5`, versionCode `16`; the release Gradle configuration has `isDebuggable=false`. The new APK DEX contains the Render URL and no MongoDB URI/configuration strings. Atlas credentials were not added or embedded. No Render or Atlas endpoint was contacted; Atlas cluster identity was not independently verified.

The preserved prior root artifact is `C:\CAPSTONE.2\geotree-0.8.4.apk`:

- Size: 215,262,463 bytes
- SHA-256: `e4ef36e6838149dba538480d29cf91f47745cd1b69cf46b0bb5f0e0fd3ab8f9a`
- Package/version: `com.geotree.app`, 0.8.4 / code 15
- Bundled model: v10, DINOv2 ViT-S/14 frozen backbone + logistic-regression head; class order Healthy, Spotting, Powdery Mildew
- Bundled head SHA-256: `3ec1c9186627f4056d6374f3af86287799df69c6383469e86faba2649685e1ce`
- Signature: APK signature scheme v2 verified; certificate SHA-256 `071b9904d58bd907b6bfb5520555d55f31f29b2b7436b3218067d827efe43321` (matches the repository's expected release signer fingerprint; certificate subject reports `CN=Android Debug`).

The new candidate is [geotree-0.8.5-v15-candidate.apk](../geotree-0.8.5-v15-candidate.apk):

- Size: 215,261,999 bytes
- SHA-256: `9e9971cd087bb761c5ca4b5c56ac999c82a42024f036d9f53e2f334e0823a3d0`
- Package/version: `com.geotree.app`, 0.8.5 / code 16; `apkanalyzer` reports `debuggable=false`.
- Bundled model: v15, DINOv2 ViT-S/14 frozen backbone + logistic-regression head; class order Healthy, Spotting, Powdery Mildew. Mixed-symptom output is explicitly disabled in the manifest.
- Bundled head SHA-256: `58958009a17833fae724a1493ea1c756cd0799dba3c923367c7d680a88c4e045`; ONNX backbone SHA-256: `58f899dce5f2e36126f30b731819943b85b6eab217e2cda6be06c046be48076f`; model manifest SHA-256: `4febcb9f8b37d2ba6dc71579ecb8705cbdfc417830ffc042fa49d11cd168c85f`.
- Export command, exit status, parity output, warnings and artifact hashes are saved at `/app/local_console_data/builds/export_v15_candidate/exporter.log` in the persistent local model-console volume.
- `apksigner verify` passed. Its signer fingerprint matches both the configured expected fingerprint and preserved 0.8.4 APK: `071b9904d58bd907b6bfb5520555d55f31f29b2b7436b3218067d827efe43321`.
- APK ZIP integrity passed. Embedded head and ONNX SHA-256 values match the manifest. The old `geotree-0.8.4.apk` remains present and unchanged (SHA-256 `e4ef36e6838149dba538480d29cf91f47745cd1b69cf46b0bb5f0e0fd3ab8f9a`).
- Existing v10 Android model assets were backed up at `C:\Users\Admin\AppData\Local\GEO_TREE\ModelRefresh\backups\leaf_model_before_v15_20261106`; the backup was left intact.

The v15 candidate manifest records the full exporter parity run over 460 images (class agreement 1.0; minimum cosine 0.99999976; maximum feature difference 3.0935e-05; maximum probability difference 7.5616e-06). The existing v10 manifest's earlier 249-image parity remains part of the preserved old APK history; v15 parity was rerun as part of this candidate build.

## 8. Tests and verification

- Backend baseline and rerun: `191 passed, 1 skipped`. Final rerun used a disposable pinned-dependency `python:3.12-slim` container with read-only `backend` and `tools` mounts; 114.99s. One Starlette/httpx TestClient deprecation warning.
- Android unit rerun: `:android:app:testDebugUnitTest --no-daemon --console=plain --rerun-tasks` — `BUILD SUCCESSFUL`; 247 tests, 0 failures, 0 errors, 0 skipped. The bundled model test loaded the v15 manifest/head and verified the 87 MB backbone checksum; the store tests verified an older downloaded v14 head cannot override bundled v15 and v16 can be selected.
- Export command: disposable `geo_tree-backend` image/container, repository `backend/scripts/export_mobile_model.py`, `requirements-export.txt` pinned `onnx==1.18.0` and `onnxruntime==1.22.0`; AI volume mounted read-only. Exit code 0. Full 460-image parity: minimum cosine `0.9999997616`, maximum feature difference `3.0935e-05`, maximum probability difference `7.5616e-06`, class agreement `1.0`.
- Release build command: `gradlew.bat :android:app:verifyReleaseBaseUrl :android:app:assembleRelease --no-daemon --console=plain -Pgeotree.signingProperties=C:\Users\Admin\GeoTreeSigning\geotree-distribution-signing.properties` — `BUILD SUCCESSFUL` (53 actionable tasks; 23 executed, 30 up-to-date).
- APK checks: package/version verified as above; release debuggable flag false; DEX has Render URL and no Mongo URI, `MONGODB_URI`, or Mongo-related strings; v15 model manifest/head and checksums verified; APK signature and ZIP integrity verified. `adb devices -l` listed no connected devices, so no device/emulator install or offline inference test was performed.
- Local Docker services were healthy and the local API/database health endpoint passed. The data audit was read-only against source classifier records; review files were written only to the local model-console volume.
- Not run: retraining, training lifecycle/cancellation, creation of a new independent locked test, fresh field evaluation, mixed-symptom tests, device/emulator offline inference/persistence. The v15 bundle is a candidate; no independent field validation or mixed-symptom capability is claimed.

## 9. Production safety and unchanged features

No Render or Atlas writes, migrations, restarts, or reconfiguration occurred. No test trees, assessments, or uploads were made to production. The local training backend uses its local Docker Mongo service. No tree tagging, tree IDs, QR, GPS, maps, navigation, tree records, synchronization contracts, or Museum App resources were changed. Existing application records and the prior APK remain untouched; Android model assets now bundle v15, with v10 preserved in the external backup. No production health check was attempted; Atlas identity remains unverified.

## 10. Rollback and remaining work

The prior root APK `geotree-0.8.4.apk` is unchanged and remains the direct installation rollback. To restore the working tree's Android model assets, copy the three files from `C:\Users\Admin\AppData\Local\GEO_TREE\ModelRefresh\backups\leaf_model_before_v15_20261106` back to `android/app/src/main/assets/leaf_model/`, then restore Gradle `versionName = "0.8.4"` and `versionCode = 15` if reverting the source build configuration. Verify the old APK SHA and v10 manifest/head hashes recorded in the backup before using it.

The packaged v15 APK is not independently field-validated and mixed-symptom detection is disabled. A future promotion decision still requires a new tree/session-independent locked test set; human review of the 23 archive-labeled Spotting files; group metadata or adjudication for the 303 ungrouped images; resolution of the 66 cross-split near-duplicate candidates; and, for mixed-symptom support, reviewed independent symptom annotations followed by grouped threshold selection and evaluation. The package built here is a signed candidate, not a claim that these evaluation blockers have passed.
