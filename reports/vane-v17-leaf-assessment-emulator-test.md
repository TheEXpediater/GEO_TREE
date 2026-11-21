# GEO Tree v17 Leaf Assessment: Emulator Test

Date: 2026-11-09 (Asia/Shanghai)

## Result summary

The v17 model initialized and produced one clearly visible, verified on-device assessment that matched the selected image's ground-truth class. A Spotting inference was recorded in logcat after selecting the intended image, but the matching result screen was not captured, so it does not meet the requested visible-result pass criterion. A Healthy sample was not completed. Backend sync and persistence remain unverified because Render was unreachable during the test; the emulator was left offline to prevent queued local records from uploading later without review.

| Check | Result | Evidence |
| --- | --- | --- |
| App launch and model initialization | PASS | App opened on the Android emulator and reported `AI ready — DINOv2 ViT-S/14 · v17 · on this phone`. |
| Powdery Mildew sample `IMG_7246.HEIC` | PASS | Explicitly selected, confirmed in review, and the actual result screen showed Powdery Mildew 94%, model v17, and tree `SAMPLE-LOCATION-28`. Logcat recorded 0.9357. [Result screenshot](vane-v17-leaf-assessment-screenshots/result_pm_7246.png), [review screenshot](vane-v17-leaf-assessment-screenshots/review_pm_confirm.png). |
| Spotting sample `IMG_7274.HEIC` | BLOCKED | Review screen confirmed the intended image and logcat recorded `Spotting 1.0000`, but the result UI was not visibly captured. Per the visible-result criterion this is not a pass. [Review screenshot](vane-v17-leaf-assessment-screenshots/review_spot_7274.png). |
| Healthy sample | BLOCKED | No completed visible assessment. |
| Backend sync and server persistence | BLOCKED | Sync Now reported the server unavailable; WorkManager retried. No successful HTTP response or server-side record check was observed. |
| Full assessment-to-server flow | BLOCKED | No evidence that any test assessment reached the backend. |

## Test setup

- Emulator: `GeoTree_Test`, serial `emulator-5554`, Android 17 / API 37 / x86_64.
- Installed package: `com.geotree.app`, version `0.8.5+local.17.model.17`, version code 33.
- The tree selected for the explicit samples was `SAMPLE-LOCATION-28`, which had no prior assessments at the time it was checked.
- The selected images came from the locked evaluation rows in `experiments/dinov3-splus/evaluation/holdout_predictions.csv`: three healthy candidates, three Spotting candidates, and three Powdery Mildew candidates. Only the Spotting and Powdery Mildew selections described above reached inference.
- The app had an existing authenticated session at test start. No credentials, email, or session token are included in this report.

## Observed predictions

For the confirmed Powdery Mildew sample `0033_IMG_7246.HEIC`, the screen displayed Powdery Mildew at 94%. Logcat reported:

```text
On-device assessment: Powdery Mildew 0.9357 (model v17 BUNDLED; 3024x4032; load 16 ms, decode 854 ms, preprocess 253 ms, inference 283 ms...)
```

For the confirmed Spotting sample `0058_IMG_7274.HEIC`, logcat reported:

```text
On-device assessment: Spotting 1.0000 (model v17 BUNDLED; 3024x4032; ...)
```

The result screen did not remain available for capture after that run; a screenshot file that contained account details was redacted and is not used as evidence. There were also earlier ambiguous UI-selection predictions, including one locally attached to `SEMI-0013`; they are excluded from the sample claims and are disclosed here because they affected local test state. [Current assessment state screenshot](vane-v17-leaf-assessment-screenshots/current_assessment_state.png) records the local state without credentials.

## Sync and data safety

The app displayed pending sync for the visible Powdery Mildew result. A later Sync Now attempt reported the server unreachable and WorkManager logged a retry. The release build did not expose the underlying HTTP exception details, and no successful health response, sync response, or Atlas identity check was observed. The emulator network was then disabled and verified offline. Local pending test records may remain on this emulator; they were not verified as server writes. Keep the emulator offline until those local records are reviewed or intentionally discarded.

## Conclusion

This test verifies v17 model initialization and one visible, correct Powdery Mildew prediction on-device. It does not establish Healthy or Spotting UI success, broad field accuracy, or backend persistence. The Spotting result has inference-log evidence only. No production code, model, authentication flow, API URL, or APK was changed or rebuilt during this assessment.
