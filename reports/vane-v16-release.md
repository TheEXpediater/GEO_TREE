# Vane v16 Local Release and UI Verification

Date: 2026-11-08

## Model v16

1. **Training run:** `d65bd03fccfe485785cb436451df3e34`, completed successfully (`COMPLETE`) at `2026-11-08T13:24:38.057Z`.
2. **Dataset snapshot:** source admin-AI dataset revision `278`; 331 training and 82 validation examples. The legacy training registry records a revision rather than an immutable console snapshot ID. Class distribution was Healthy 101/29, Spotting 134/34, Powdery Mildew 96/19 (train/validation).
3. **Trained artifact:** `/app/ai_data/models/model_v16.npz` (host-side backend data directory `models/model_v16.npz`). SHA-256: `74eea89cbcd4b3be8c51b9561abe06ce26119d0b651af7ca4c1e5f8db38ae0de`.
4. **Registry:** local console `console_models` already had v16, linked to source model `74660044526c47aebb8d3fe1479f6e2c` and the run above. Status `READY`, artifact available and checksum verified, Android compatibility `COMPATIBLE`; approval remains `false`. This was not a missing-record issue. The model API excluded a valid unapproved trained candidate from `eligibleForApk`, and the App Release selector filtered it out. The API/UI now expose completed compatible candidates for local review/build without changing approval. The existing training completion hook synchronizes future successful runs; no registry reseed or fake approval was made.
5. **Evaluation:** recorded validation accuracy `0.9512195121951219`, macro-F1 `0.9478632478632479`, macro-precision `0.94516`, macro-recall `0.95304` on 82 examples. No independent locked test-set evaluation is recorded for this source model; v16 is therefore still marked unapproved.
6. **Android compatibility:** DINOv2 ViT-S/14 embedding key `dinov2_vits14|336px|resize384-bicubic-centercrop|imagenet-norm|cls|v1`; Android input `[1,3,336,336]`, feature `[1,384]`, 3 outputs. Class order is exactly `Healthy`, `Spotting`, `Powdery Mildew`. The source-trained head is exported as `classifier_head.json`, Android's existing ONNX backbone is reused. Preprocessing and backbone compatibility checks passed. On 64 synthetic feature vectors, exported-head probabilities had max absolute difference `0.0` from the source Python head.
7. **Android export/manifest:** isolated staging directory `/app/local_console_data/builds/export_v16`; manifest identifies model v16 and architecture, original artifact reference/checksum, input/output metadata, class order, and validation metrics. Manifest SHA-256: `8a2486f46e8fd38e7a320139fded823277460e8465a930e5f00b19227b388ae5`. Exported `classifier_head.json` SHA-256: `721eb4773d0879ae37a5d829d7c39765e62b8e539420e8fca6f53b2a4e58bd6a`. Reused Android backbone SHA-256: `58f899dce5f2e36126f30b731819943b85b6eab217e2cda6be06c046be48076f`.

## APK and ZIP

The requested files `C:\CAPSTONE.2\vane_v16.apk` and `C:\CAPSTONE.2\vane_v16.zip` were **not produced**. The established release signing configuration cannot sign: `GEO_TREE_SIGNING_DIR` is unset, Compose defaults to `.local-signing-empty`, and the APK-builder's `/signing` mount contains no signing properties or keystore. The builder explicitly fails with “existing distribution signing properties are not mounted.” No unsigned/debug APK was substituted.

- Configured expected signing fingerprint: `071b9904d58bd907b6bfb5520555d55f31f29b2b7436b3218067d827efe43321`. Without the private keystore, the signer certificate cannot be verified for this build.
- Existing Android config inspected: package `com.geotree.app`, base version `0.8.5`, versionCode `16`, production API `https://geo-tree.onrender.com`. The existing release pipeline would allocate its next build version; no actual v16 APK versionCode, size, APK checksum, or embedded APK model can be reported because no APK was built.
- No v16 APK release record was created. The pre-existing v15 release and files were preserved. Before this work, `geotree-0.8.5-v15.apk` SHA-256 was `9E9971CD087BB761C5CA4B5C56AC999C82A42024F036D9F53E2F334E0823A3D0`; `geotree-0.8.5-v15.zip` SHA-256 was `6C591125E3C39FA985302A4341A7D9F99C2ECC86D7DD9150C8878A31C940887F`.
- ZIP contents, APK signature/package/version, extraction, and ZIP integrity are **not applicable / unverified** because the signed APK prerequisite is blocked. No prior release was overwritten.

## Docker deployment

- **Frontend service:** Compose service `web`, using `web/Dockerfile.local`, Vite dev server (`npm run dev -- --host 0.0.0.0`). It has no host source bind mount; restarting the previous container could only reuse its baked frontend source. This was the stale-assets root cause.
- **Rebuild/recreate:** `docker compose build web` then `docker compose up -d --no-deps --force-recreate web`. The backend was also locally rebuilt/recreated to serve the model-candidate API changes: `docker compose build backend` then `docker compose up -d --no-deps --force-recreate backend`. No `--no-cache` was needed.
- **Running state:** `web` container `geo-tree-web`, image `geo_tree-web:latest`, image ID `86ddbde6c01a`, healthy; backend `geo-tree-backend`, image ID `f6c51e1fb213`, healthy; MongoDB `geo-tree-mongodb`, healthy. Host mappings: web `127.0.0.1:5173->5173`, backend `127.0.0.1:8000->8000`, MongoDB `127.0.0.1:27019->27017`. Application URL: `http://127.0.0.1:5173`.
- **Served build check:** frontend returned HTTP 200; Vite-served transformed modules contained current image-navigation and scroll-lock code. Chrome hard-refreshed with cache bypass, then opened and exercised the Docker-hosted application.
- **Persistent data:** existing volumes remained present, including `geo_tree_mongodb_data`, `geo_tree_ai_data`, `geo_tree_uploads`, `geo_tree_dataset_archives`, and `geo_tree_model_console_data` (also Android SDK and Gradle cache volumes). Only web/backend containers were rebuilt/recreated. No volume deletion, prune, database reset, or destructive migration was run.

## UI fixes and browser verification

- **Overlay scroll lock:** overlapping-dialog lock/ref-count and original body overflow restoration remained present. Focus restoration uses `focus({preventScroll:true})`. In Chrome, deletion confirmations and image preview close restored body overflow; closing the release confirmation did as well.
- **Image preview navigation:** previous/next buttons followed the displayed collection order; previous was disabled at the first image and next at the last. Next button, Left Arrow, Right Arrow and Escape were exercised. Arrow input while focused in a text input was ignored. The navigation controls were visible and usable at a 390 × 844 mobile viewport.
- **Deletion / scrollbar:** test fixture provided 24 synthetic images; two successive two-image delete batches issued four mocked DELETE requests. At scroll position 500, scroll position remained 500 after the first batch, body overflow was restored after both, and the page remained scrollable. Fixture APIs were mocked so no training image was actually deleted from persistent data.
- **Filters/order:** the preview was opened from the displayed test collection, navigated from `test-image-00.jpg` through to `test-image-23.jpg`; endpoint disabled state was verified. The fixture had one active class filter, so the test verifies displayed order under that filter. It did not test multiple filter values against a real dataset.
- **Release UI:** App Release fixture showed v16, selected v16 by default, displayed the unapproved-candidate warning, and issued no build request before explicit confirmation. Confirmation was not submitted because the real signer configuration is missing.
- **Browser errors:** 0 captured console errors, window errors, and unhandled promise rejections during the mocked UI checks. Browser network requests were mocked for auth, training images/deletes, and local release data; this is not a claim that every real authenticated API/network path was exercised.
- **Web tests/build:** `npm test` passed: 7 test files, 28 tests. `npm run build` passed. Backend local console tests passed: 14 tests. Python compile checks passed. The tests do not replace manual UI testing; Chrome checks are separately described above.

## Changed files and status

Task-specific code changes: `backend/app/local_model_console.py`, `backend/tests/test_local_model_console.py`, `web/src/features/mobile/ReleaseTab.tsx`, `web/src/api/hooks.ts`, and `web/src/components/ui/Overlay.tsx`. Existing `web/src/features/classifiers/ClassImagesPage.tsx` navigation work was preserved. The working tree contained many staged and unstaged user changes before this task; they were preserved. No Android source was changed for the v16 export/build task.

| Status | Result |
| --- | --- |
| Implemented | Local eligible-candidate API/UI handling, without approval changes; modal scroll restoration and image navigation preserved. |
| Built | Frontend and backend Docker images; frontend production web build. |
| Deployed in Docker | Yes, local web/backend containers recreated; frontend HTTP 200 and current source served. |
| Opened in browser | Yes, Chrome against `http://127.0.0.1:5173`, with cache-bypass hard refresh. |
| APK signed | No; established private signing properties/keystore are absent from the configured mount. |
| APK verified | No APK exists to verify. |
| ZIP verified | No ZIP exists to inspect/extract. |

The remaining release blocker is supplying the established local signing properties and keystore through the configured signing directory. No production service, Atlas, or Render resource was modified.
