# Vane v17 APK Candidate and Production Integrity Report

Date: 2026-11-08 (Asia/Shanghai)

## Continuation summary

The preceding work had already identified v17, evaluated it against the preserved locked set, recovered the established signing material, fixed the APK builder to use Java 21, and generated an initial signed review build. That first APK contained a debug-server help string because the Android dialog hardcoded it for every build variant. The continuation moved that hint behind a debug-only `BuildConfig` value, rebuilt the release variant, recreated the local backend/web/builder containers from the current tree, and independently verified the final root APK and ZIP. Earlier v17 build history was retained; the superseded preliminary build record remains marked superseded.

Repository branch/HEAD at continuation: `feature/local-model-console` / `88ad4b24fa88b4e6ca25e8df4b11ae8e83282ffa`. Extensive staged, unstaged, and untracked user changes were present and preserved. No reset, stash, branch change, or production deployment occurred.

## Model v17 and evaluation

- Latest completed source training record: run `f3d3b730c390459989f05097ff8acd15`, status `COMPLETE`, model version 17, dataset revision 283, 326 training and 82 validation examples. The source model registry status is `READY`.
- Exact source artifact: `/app/ai_data/models/model_v17.npz`; SHA-256 `4c256fc679df7410f49cbbe330476773146689a686d3660335654ba0ac274061`. Source metadata SHA-256: `5d691d08056cff789c8192022e18955701f9470e4fadbcf92860904352f76c22`.
- Architecture: frozen DINOv2 ViT-S/14 CLS features with a logistic-regression classifier head. Embedding/preprocessing key: `dinov2_vits14|336px|resize384-bicubic-centercrop|imagenet-norm|cls|v1`; 384-dimensional features. Android input is `[1,3,336,336]`, output has 3 classes. Class order is Healthy, Spotting, Powdery Mildew.
- Android export: `/app/local_console_data/builds/export_v17`; head SHA-256 `4f055e0b388111ef6dc9a44d305cb4c54f0f02840284c47e7ebad508dce08f85`; export manifest SHA-256 `cdd401bfd2c7f46122153bd3827cb0af5b755652f635367ec97a0f67c6f9960f`. The export manifest binds the original v17 artifact SHA above. The existing DINOv2 ONNX backbone and Android loader are used. The release build's `verifyLeafModel` check passed. Python and exported Android-head probability output matched to maximum absolute delta `0.0` on 64 synthetic 384-value feature vectors.

### Locked evaluation compared with v15

The existing holdout evaluator was run on the same 47 locked images and the same cached DINOv2 features for both model heads. The 47 image hashes had zero overlap with v17's 408 active training images; they formed 40 capture groups. However, 37 test images are from source parts also represented in training, and only the 10 Spotting images from `spotting-blue` are from an entirely held-out source. This does not establish broad, independent capture-session or field generalization. The locked test was not used for fitting or model selection.

| Metric | v15 baseline | v17 candidate |
| --- | ---: | ---: |
| Evaluation samples | 47 | 47 |
| Accuracy | 40/47 = 85.11% | 39/47 = 82.98% |
| Balanced accuracy | 81.55% | 80.04% |
| Macro F1 | 0.830905 | 0.814608 |

Per-class precision / recall / F1 (support):

| Class | v15 | v17 |
| --- | --- | --- |
| Healthy (7) | 0.8333 / 0.7143 / 0.7692 | 0.8333 / 0.7143 / 0.7692 |
| Spotting (18) | 0.9333 / 0.7778 / 0.8485 | 0.8750 / 0.7778 / 0.8235 |
| Powdery Mildew (22) | 0.8077 / 0.9545 / 0.8750 | 0.8000 / 0.9091 / 0.8511 |

Confusion matrix rows are expected labels and columns predicted labels, in canonical class order `[Healthy, Spotting, Powdery Mildew]`:

```text
v15: [[5, 1, 1], [0, 14, 4], [1, 0, 21]]
v17: [[5, 1, 1], [0, 14, 4], [1, 1, 20]]
```

Spotting → Powdery Mildew errors remain 4; Powdery Mildew → Spotting increases from 0 to 1. The complete v17 evaluation report is stored at `/app/ai_data/evaluations/evaluation_v17_locked_test.json` and its real evaluation was recorded through `record_model_evaluation.py` in local Mongo `geo_tree.model_evaluations` (report source SHA-256 `27976d43f5f14b01391737ee8babe3976c7fa8eb3b281fc5122a4d2f6e5f0123`, classifier artifact SHA bound to the record).

**Approval decision: not approved.** The documented approval endpoint requires a console model with status `EVALUATED`, a complete passing held-out gate, and a checksum-valid compatible artifact. v17 is a source admin-AI training record with validation evidence, not a console-snapshot-gated model, and its same-set accuracy, balanced accuracy, and macro F1 all regress from v15. Its source record remains `READY`; its approved flag remains `false`. No Mongo approval boolean was changed. The App Release page reports `NOT_QUALIFIED` and exposes a clearly marked local review candidate; building it did not approve the model.

## Signing recovery and APK

- Recovered the existing external signing configuration at `C:\Users\Admin\GeoTreeSigning\geotree-distribution-signing.properties`. It references the pre-existing key at `C:\Users\Admin\.android\debug.keystore`; the external Docker signing mount was populated with a byte-identical copy. Password values were not printed, committed, or copied into application source.
- `keytool` certificate inspection and `apksigner` inspection of the existing v15 APK both verified SHA-256 fingerprint `071b9904d58bd907b6bfb5520555d55f31f29b2b7436b3218067d827efe43321`. The final v17 APK has the same fingerprint. The signing certificate subject is `CN=Android Debug`; it is the same certificate identity as the existing v15 artifact and is suitable for signature continuity with that APK.
- `.env` now points `GEO_TREE_SIGNING_DIR` to the external signing folder; Compose mounts it read-only at `/signing`. The APK-builder Dockerfile was corrected from Java 17 to Java 21 because the repository's `gradle/gradle-daemon-jvm.properties` requires Java 21. The build also exposed an existing persistent `/releases` directory ownership issue; ownership was corrected for that release directory only, without deleting any data.
- Final signed release APK: `C:\CAPSTONE.2\vane_v17.apk`, 215,261,595 bytes (about 205.3 MiB), SHA-256 `b4c53dc447ac12bde1acb51a066736c20e73340e87937f286ecd8f6f18e9f9e5`.
- Package ID: `com.geotree.app`. Android version: `0.8.5+local.17.model.17`; versionCode 33 (existing base 16 plus local build number 17; distinct from model version). Build variant: release. The production Render URL is compiled into the release. `verifyReleaseBaseUrl`, `verifyLeafModel`, Gradle signing validation, and `assembleRelease` all passed.
- APK Analyzer / `aapt` confirmed package and version. Extracting the APK assets confirmed embedded head and manifest both say model v17, exact class order, input `[1,3,336,336]`, and matching head SHA. The APK also contains the precise v17 source-artifact path and source SHA in the model manifest.

## ZIP and checksum verification

- Final ZIP: `C:\CAPSTONE.2\vane_v17.zip`, 139,219,943 bytes; SHA-256 `065aad3b42d37af79bb2db3a4c1966c2a7012066bb3328631db743bb00faf222`.
- Entries are exactly `vane_v17.apk`, `release-manifest.json`, and `SHA256SUMS.txt`. ZIP CRC/integrity check passed. Extraction succeeded; the extracted APK SHA equals the standalone APK SHA. Manifest records model 17, evaluation and `NOT_APPROVED` decision, architecture, source model artifact SHA, application version, versionCode, package ID, APK SHA, signer fingerprint, and build time. Both manifest checksum entries were verified.
- The pre-existing v15 APK/ZIP were not overwritten. The checked-in v15 APK remained unchanged; its known SHA-256 is `9E9971CD087BB761C5CA4B5C56AC999C82A42024F036D9F53E2F334E0823A3D0`.

## Production Connectivity and Configuration Integrity

- **Android build configuration:** authoritative release default in `android/app/build.gradle.kts` is exactly `https://geo-tree.onrender.com`; `verifyReleaseBaseUrl` passed, and generated APK DEX contains that exact URL. The debug-server hint is now compiled only in debug builds. The final APK contains zero `10.0.2.2:8000`, `127.0.0.1`, `localhost:8000`, `backend:8000`, `mongodb://`, `mongodb+srv://`, or `MONGO_URI` values.
- **Generic dependency literal:** DEX inspection found one `http://localhost/` literal inside `retrofit2.Response.error`; the disassembled method uses it solely as Retrofit's synthetic `Response.error` placeholder request. It is not the app's base URL or an API destination. The application endpoint is the Render URL above. No emulator/Docker API URL is present in this APK.
- **API/data architecture:** Android API/authentication/serialization and sync implementation were not changed in this continuation. The existing Android API points to the Render FastAPI service; no Atlas driver, URI, hostname, or credential is present in the APK. `render.yaml` declares database name `geo_tree` and leaves `MONGO_URI` as a Render-dashboard secret (`sync: false`), consistent with Android → Render FastAPI → Atlas. No Atlas credentials were read or copied to local configuration.
- **Render read-only checks:** attempted requests to `https://geo-tree.onrender.com/api/v1/health` and `/openapi.json` timed out from this environment; no HTTP status or route response could be verified. Render dashboard values are not accessible from this local checkout, so the currently deployed `MONGO_URI` destination and live Atlas cluster identity could not be independently verified. No Render or Atlas configuration/data was changed.
- **Room/offline/auth compatibility:** no Room schema, API contract, auth, synchronization, or inference workflow change was made. Android release task verified the model bundle; 247 Android debug unit tests passed, including the Room migration and leaf model store tests. The APK includes the existing ONNX Runtime backbone and v17 head for the existing on-device offline inference path.

## Docker and App Release browser check

- Running local Compose services are healthy: `web` image `geo_tree-web` (`79ac74ca7343`), `backend` (`707d3fac960c`), and `apk-builder` (`52fd473df789`, Java 21). Web is served at `http://127.0.0.1:5173`; backend at `127.0.0.1:8000`. Current frontend/backend/builder sources were rebuilt and only those services recreated; MongoDB was not recreated.
- Persistent data volumes remained mounted/present (`geo_tree_mongodb_data`, `geo_tree_ai_data`, `geo_tree_uploads`, `geo_tree_dataset_archives`, `geo_tree_model_console_data`, plus Android SDK and Gradle cache). No volume deletion/prune/reset occurred.
- Chrome opened the Docker-hosted App Release page and hard-refreshed it. For this browser check, authentication and API responses were browser fixtures containing the verified v17 registry/evaluation/release values; persistent data was not modified. The UI showed v17 as selected, showed `NOT_QUALIFIED`, locked-test comparison values and the regression reason, retained v15 in previous releases, and kept build POST count at zero until confirmation. Closing the confirmation restored body scrolling. Captured browser console/runtime errors: 0. This verifies UI rendering, not a live authenticated user session or an actual download click.
- The local release record for final build `857bcf6d2f434956a9241808ce189404` is `READY`, `modelApprovalStatus=NOT_APPROVED_CANDIDATE`, model 17, package/version metadata above. The backend's stored APK and ZIP both exist and their hashes match that record. The ZIP root artifact hash matches too. The UI provides APK and ZIP links; the browser fixture did not exercise a real authenticated download request.

## Tests, implementation, and status

- Web: 28/28 tests passed; production web build passed.
- Android: 247/247 debug unit tests passed after providing the existing offline-map region config file to the isolated builder test workspace. An earlier `testReleaseUnitTest` run had five failures because several tests assume debug BuildConfig values and the isolated workspace omitted `tools/offline_map/region.json`; the matching debug suite passed with that expected test input present.
- APK: `verifyReleaseBaseUrl`, `verifyLeafModel`, `validateSigningRelease`, `assembleRelease` passed. APK signature, package, version, v17 assets, checksums, ZIP integrity and extraction passed.
- Source changes made in this continuation: `android/app/build.gradle.kts` and `android/app/src/main/java/com/geotree/app/feature/login/ServerSettingsDialog.kt` to make the development-server hint debug-only. Existing broader staged/unstaged changes remain untouched. Prior v17 work also changed `tools/local_model_console/Dockerfile`, local model console API/UI/evaluation support, and the existing signing `.env` entry.

| State | Result |
| --- | --- |
| Model v17 evaluated | Yes, locked-set same-data comparison against v15 recorded. |
| Model v17 approved | No; it regresses baseline metrics and remains unapproved. |
| Existing signing key recovered | Yes; certificate continuity with v15 verified. |
| Signed release APK built | Yes, local review candidate; not an approval claim. |
| APK verified | Yes: package, versionCode 33, embedded model v17, signing certificate, Render default, and checksums. |
| ZIP verified | Yes: exact entries, integrity, extraction, and APK checksum match. |
| Render live health/OpenAPI verified | No; outbound requests timed out. |
| Live Atlas cluster identity verified | No; Render dashboard secret is not available locally. |
| Production modified | No. |

The deliverable `vane_v17.zip` is present and contains the signed v17 review APK. v17 is not eligible for approval based on the measured comparison; use it only as an explicitly unapproved candidate while collecting improved independent capture-session evidence.
