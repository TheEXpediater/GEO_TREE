# Repository cleanup audit

Date: 2026-11-23  
Repository: `C:\CAPSTONE.2`  
Branch/HEAD: `feature/local-model-console` / `fa272e0f5d0833aa9157e9bc35c7d494211d4345`

The initial Git inspection showed pre-existing staged, unstaged, and untracked work across Android, web, backend, and documentation. No reset, stash, clean, commit, or stage operation was used. Those unrelated changes were preserved.

## Root inventory

Before this cleanup the root had **28 files and 17 directories**. The one root file removed was the ignored DINOv3-only checkpoint listed below. After cleanup the root has **27 files and the same 17 directories**.

| Before file | Bytes | After |
|---|---:|---|
| `.env` | 184 | kept |
| `.env.example` | 1,368 | kept |
| `.gitattributes` | 242 | kept |
| `.gitignore` | 2,786 | kept |
| `AGENTS.md` | 27,687 | kept |
| `ai_batch_test.bat` | 614 | kept |
| `build.gradle.kts` | 267 | kept |
| `CLAUDE.md` | 41,897 | kept |
| `CLAUDE_MD_ADDENDUM.md` | 14,172 | kept |
| `compose.dev.yaml` | 752 | kept |
| `compose.yaml` | 5,340 | kept |
| `DESIGN.md` | 14,255 | kept |
| `dinov3_vits16plus_pretrain_lvd1689m-4057cbaa.pth` | 114,924,783 | moved to the external archive; DINOv3-only pretrained checkpoint, SHA-256 `4057cbaaad8c16657adb09d6815f28d4164eeba30532fde23f0d17313124caea` |
| `geotree-0.8.5-v15.zip` | 139,199,891 | kept; archive/rollback material |
| `gradle.properties` | 157 | kept |
| `gradlew` | 8,762 | kept |
| `gradlew.bat` | 2,966 | kept |
| `local.properties` | 50 | kept; ignored local configuration |
| `README.md` | 115,426 | kept |
| `render.yaml` | 1,646 | kept |
| `run.bat` | 460 | kept |
| `settings.gradle.kts` | 541 | kept |
| `skills-lock.json` | 295 | kept |
| `VANE_Final_UI_Server_Repair_Codex_Pack.zip` | 842,415 | kept; user handoff archive |
| `vane_v18.apk` | 227,894,761 | kept; verified version-39 rollback/build artifact |
| `vane_v18.backup-20261123-005735.apk` | 227,110,233 | kept; rollback artifact |
| `vane_v18.backup-20261123-010629.apk` | 227,895,701 | kept; rollback artifact |
| `vane_v20.apk` | 215,261,227 | kept; rollback artifact |

The after-root listing is the same list with only `dinov3_vits16plus_pretrain_lvd1689m-4057cbaa.pth` omitted. No APK, user archive, secret/config file, model-v20 artifact, or rollback copy was removed. Direct deletion was rejected by the shell safety policy; exact reviewed candidates were moved intact to `C:\Users\Admin\Downloads\VANE_DINOv3_Archive_20261123` so the active repository is clean and the files remain recoverable.

## DINOv3 cleanup

Moved the exact DINOv3-only training directory `experiments/dinov3-splus/training` out of the repository after confirming no active Android/backend/web/scripts/Compose references. It contained 36,562 files (218 tracked plus its ignored experiment-local virtual environment), 1,041,785,083 bytes, including vendored DINOv3 source, its duplicate source ZIP, DINOv3 feature cache, training utilities, and a dedicated virtual environment. The tracked model feature cache and training source were DINOv3-specific; this directory was not a shared PyTorch cache.

Also moved `experiments/dinov3-splus/weights/dinov3_classifier_head.json` (40,780 bytes; SHA-256 `d1e55830305fc17a24452b7226d7417260c411bbd382507d32ac1aa6a7ce2b56`) and the root DINOv3 checkpoint. Their archive paths are `dinov3_classifier_head.json` and `dinov3_vits16plus_pretrain_lvd1689m-4057cbaa.pth`. These artifacts were not referenced by active code and are unrelated to DINOv2.

Retained all 209 files under the experiment's `data/`, its 4 evaluation files, 4 historical reports, the DINOv3 license, and 173 files under `android-test/`. The latter is an isolated historical DINOv2 Android/parity fixture, not a DINOv3 runtime path. Dataset inputs, evaluation evidence, and legal/audit material were left intact.

## Documentation consolidation

Replaced the long mobile redesign handoff with [`mobile/STATUS.md`](mobile/STATUS.md) and consolidated this cleanup record here. Moved its superseded timestamped status/inventory copies, the empty cleanup template, the older mobile UX specification, and completed `docs/mobile-tutorial-preparation/` planning folder into `C:\Users\Admin\Downloads\VANE_DINOv3_Archive_20261123\superseded-docs` after checking active references. Kept the current mobile visual design system, tutorial documentation, source branding, help illustration archive, model evaluation reports, dataset audit/provenance, and operational reports.

The APKs, backups, source zip, `.env`, `local.properties`, and other binary archives remain because the matching external backup or safe disposal condition was not established. The root was reduced by one file; the larger repository reduction came from moving the isolated DINOv3 training directory. The archive is outside the repository and retains the original bytes; this move does not free disk space.

## Integrity and reference checks

- The handoff's three leaf PNG SHA-256 values match the Android drawable resources. The preview JPG is not an app resource.
- DINOv3 training and binary paths had no active references outside historical records before removal. DINOv2 runtime remains `dinov2_vits14`.
- DINOv2 model v20 stayed byte-identical in the existing version-39 APK, the new version-40 debug candidate, and the AVD in-place update. The source model directory was restored to its exact pre-build v15 bytes.
- Android unit tests passed: 255 passed, 0 failed, 0 skipped. APK/signing/model checks passed. Docker and physical-phone checks remain blocked; details are in [mobile status](mobile/STATUS.md).

---

# Repository cleanup and pending-push repair

Date: 2026-12-05  
Branch: `feature/local-model-console`  
Commit before cleanup: `1f83119` (amended during this cleanup)  
Remote before cleanup: `origin/feature/local-model-console` = `fa272e0`

## Why this cleanup was required

The push of `1f83119` was rejected with `GH001: Large files detected`. The single offending blob was
`artifacts/archive/previous-mobile-builds/geotree-0.8.5-v15.zip` at 132.75 MB (139,199,891 bytes,
SHA-256 `6c591125e3c39fa985302a4341a7d9f99c2ecc86d7dd9150c8878a31c940887f`). It was introduced only
in that one unpushed commit, so amending that commit removes it from the branch history. No shared
commit, `main`, or remote history was rewritten.

## External archive

All removed material was copied to `C:\CAPSTONE_PROJECT_ARCHIVE\root-cleanup-20261205\`, each file
SHA-256 verified against the repository copy before the repository copy was deleted. The per-file
manifest is `C:\CAPSTONE_PROJECT_ARCHIVE\root-cleanup-20261205\MANIFEST.txt`.

| Item | Kind | Verified against app |
|---|---|---|
| `VANE_HOME_REDESIGN_ASSETS/` | completed design package | `vane_home_leaf_conditions.webp` and `vane_home_open_map_banner.webp` are byte-identical to `android/app/src/main/res/drawable-nodpi/` resources |
| `VANE_HOME_REDESIGN_REFERENCES/` | reference screenshots | visual reference only; no code reference |
| `VANE_LEAF_CONDITIONS_PREMIUM_KIT/` | completed design package | kit photography is byte-identical to `drawable-nodpi/leaf_field_*.jpg`; the app's `vane_leaf_field_healthy.jpg` is the documented 1131×711 derived crop |
| `VANE_SETTINGS_TUTORIAL_REDESIGN_KIT/` | completed design package | all 18 icon PNGs and the three botanical backgrounds are byte-identical to `drawable-nodpi/vane_icon_*.png` and `vane_*_botanical_background.png` |
| `VANE_TUTORIAL_REFERENCE_KIT/` | completed design package | `step_01`–`step_05` JPGs are byte-identical to `drawable-nodpi/vane_tutorial_step_*.jpg` |
| `VANE_HOME_REDESIGN_IMPLEMENTATION.md`, `CODEX_VANE_HOME_PREMIUM_ART_DIRECTION_PROMPT.md` | completed implementation briefs | no active reference |
| `VANE_Home_Hero_Orchard.webp`, `VANE_Home_Illustration_Pack.zip`, `VANE_LEAF_CONDITIONS_KIT.zip`, `VANE_LEAF_CONDITIONS_PREMIUM_KIT.zip`, `VANE_Final_UI_Server_Repair_Codex_Pack.zip` | root design/handoff archives | hero image is byte-identical to `drawable-nodpi/vane_home_hero_orchard.webp` |
| `home-background-build.log`, `home-build.log`, `home-compile.log`, `home-polish-build.log`, `home-tests.log` | one-time build logs | no reference |
| `reports/leaf-*.png` (6 temporary validation screenshots) | temporary exports | no reference; no cycle-appropriate documentation depended on them |
| `artifacts/archive/previous-mobile-builds/geotree-0.8.5-v15.zip` | obsolete build archive | rejected by GitHub; preserved outside Git |
| `artifacts/validation/healthy_clean_rect.jpg` | intermediate export | superseded by `healthy-detail-v21.1.png` and `vane_leaf_field_healthy.v20-baked-caption.jpg`, both still in the repository and still referenced from `mobile/STATUS.md` |

## Preserved in the repository

- Application code and resources: `android/`, `backend/`, `web/`, `scripts/`, `tools/`, `deploy/`,
  `gradle/`, `experiments/`, and every asset under `android/app/src/main/res/`.
- Project instructions and documents: `AGENTS.md`, `CLAUDE.md`, `CLAUDE_MD_ADDENDUM.md`,
  `README.md`, `DESIGN.md`, `docs/` (including `docs/mobile/` and the branding sources), and the
  substantive `.md` reports under `reports/`.
- Build configuration: `build.gradle.kts`, `settings.gradle.kts`, `gradle.properties`, `gradlew`,
  `gradlew.bat`, `render.yaml`, `compose.yaml`, `compose.dev.yaml`, `ai_batch_test.bat`, `run.bat`,
  `skills-lock.json`, `.env.example`.
- Rollback artifacts, kept locally and untracked: `VANEv21.apk`, `VANEv21.1.apk`, `VANE.apk`, and the
  `.apk` files in `artifacts/archive/previous-mobile-builds/`.

## `.gitignore` additions

Root-level APK distribution files, old mobile build ZIPs/APKs, the archived design packages and root
design `.md`/`.zip` files, temporary `reports/*.png|jpg` exports, `artifacts/validation/*.tmp`, and
`*.tsbuildinfo`. `web/tsconfig.tsbuildinfo` was removed from tracking because it is a generated
incremental TypeScript cache. `*.log`, `.env`, `*.jks`, `*.keystore`, `local.properties`, `.gradle/`,
and `build/` were already covered and left intact.
