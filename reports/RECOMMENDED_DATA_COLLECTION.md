# Recommended Data Collection and Next Evaluation

## Highest-value next images

### Priority 1: verified Spotting and close lookalikes from new capture sessions

V10’s four Spotting false negatives are on the pale-paper Spotting session and all are assigned Powdery Mildew; they represent three capture groups because s18 and s21 are the same recorded group. Three of these error groups have near Spotting feature neighbors. Collect new, expert-confirmed Spotting leaves from trees and sessions absent from both current train and test. Include mild/sparse spots (the current failure mode), stronger cases, and visually similar Healthy and Powdery Mildew leaves photographed in the same session and lighting. Do not add more consecutive views of a single leaf as if they were independent samples.

### Priority 2: matched three-class captures in natural deployment conditions

For every collection session, capture Healthy, Spotting, and Powdery Mildew under the same camera, background, lighting, distance, and angle wherever field conditions allow. The current sources include PM-only `part 2` and Spotting-only `spotting-white`/`spotting-blue` batches. Add matched classes to those condition types. Prioritize in-situ foliage and hand-held/soil scenes that resemble ordinary phone use; keep flat-paper examples only as one controlled condition, not as a class cue.

### Priority 3: resolve label and metadata risk

Have an experienced plant-health reviewer confirm the 23 archive-labeled Spotting photos and the seven v10 test errors before using them as label truth. Record label source, reviewer, confidence, disease severity, and adjudication. A classifier prediction is not label evidence. Preserve the original label and image; record any adjudication as a new versioned annotation.

### Initial balanced collection tranche

Use an initial pilot of 30 independent leaves per class across at least three new capture sessions (10 Healthy, 10 Spotting, 10 Powdery Mildew per session), with several trees represented in each session. This is a collection pilot for learning coverage and label quality, not an accuracy guarantee or the final locked test size. For each leaf, choose one primary image for split accounting; keep any additional views in the same leaf group. Include a close symptom view plus a context view only if both are supported by the intended Android inference workflow, and keep both grouped.

For each sample retain the original high-resolution file and SHA-256; assign stable `tree_id`, `leaf_id`, and `capture_session_id`; record timestamp, device/camera, source/background, approximate distance/angle, lighting, leaf side, severity rubric, and label provenance. These fields should be metadata only; do not change tree-tagging or production data flows. Avoid 960×1280 / quality-72-only batches for one class.

## Class and condition coverage targets

The current active matrix shows all three classes somewhere in paper, ground, and dark-material conditions, but the source-batch matrix contains class-only batches and source metadata is missing for 92/249 files. Future collection should fill these cells with balanced, independently labeled leaves:

| Condition/source gap | Add | Keep controlled |
|---|---|---|
| New natural foliage/on-tree scenes | All 3 classes from multiple trees and new sessions; include clear, mild, and ambiguous lookalikes | Same device, exposure range, framing, and distance within each matched session |
| Hand-held over soil/leaf litter | Spotting plus visually similar Healthy and Powdery Mildew leaves | Avoid linking one class to one person’s hand, ground, or capture date |
| Pale blue/white sheet | All 3 classes under matched light and camera settings; do not add Spotting-only batches | Keep paper as a separate condition stratum, not a proxy for class |
| Dark material | All 3 classes if this condition occurs in intended use; otherwise treat as robustness-only | Avoid class-exclusive dark backgrounds |
| Low-resolution inputs | Prefer original capture resolution and ensure lesion details survive Android resize/crop | If the app must accept small images, collect all classes at those sizes and report a separate stratum |

## Next independent evaluation protocol

1. Freeze a new dataset manifest and image hashes before model training. The existing 47 images are a legacy benchmark only; do not use them as the sole tuning or promotion test again.
2. Split at the strongest available identity level: tree, then capture session, then leaf, then near-duplicate group. Keep all same-leaf views and near-duplicates together. Hold out complete trees/sessions for the final test; do not let a source part, camera session, or person’s capture batch span training/validation/test if it identifies the same capture setup.
3. Keep stratification at the class level while making the held-out set session/tree independent. Every class needs multiple independent trees and sessions. The current 47-image set has only 40 recorded groups; 37 photos use source-part values also present in active training, and no tree/session IDs exist to resolve the overlap.
4. Plan for about 100 independent leaf groups per class in the final test as a starting precision target for class recall (roughly ±10 percentage points at 95% under a simple worst-case binomial calculation). Tree/session clustering increases uncertainty, so use a tree/session-cluster bootstrap and increase the number of leaves if its interval remains wide. Do not count multiple photos of one leaf as independent support.
5. Use grouped cross-validation or leave-one-session/tree-out evaluation on the training data for hyperparameter selection. Keep validation metrics separate from final-test metrics. Freeze model, preprocessing, class order, and thresholds before opening the new final test.
6. Compare every candidate and the current v10 on the same new test images, labels, and Android preprocessing. Report test count and independent group/tree/session counts, overall accuracy, macro F1, per-class precision/recall/F1, support, confusion matrix, and paired group-level confidence intervals.

## Promotion criteria (relative to v10; no invented absolute score floor)

Use paired bootstrap resampling by independent tree/session group. Pre-register this decision rule before test labels are opened:

- **Overall accuracy:** candidate is non-inferior to v10 only if the lower 95% confidence bound for candidate-minus-v10 is at least zero.
- **Macro F1:** require the lower 95% confidence bound for the paired change to be greater than zero.
- **Spotting recall:** require the lower 95% confidence bound for the paired change to be greater than zero; this is the targeted failure mode.
- **Powdery Mildew recall:** require non-inferiority, with the lower 95% confidence bound for the paired change at least zero.
- If any interval crosses its required boundary, call the result inconclusive and collect more independent groups; do not promote based on validation scores or a favorable point estimate alone.

This relative rule avoids inventing an accuracy target. If product owners later require an absolute floor or accept a non-inferiority margin, they should approve and record it before the next test is unsealed.

## Confidence calibration and manual review

The current 0.6 confidence cutoff is not a reliable uncertainty rule for v10 on the legacy set: all seven wrong predictions are at confidence ≥0.609, while the only prediction below 0.6 is correct. Do not tune a threshold on the 47 images.

- Fit temperature scaling or another simple calibrator on grouped validation data only; do not fit it on the final test.
- Report Brier score, reliability diagram and expected calibration error, plus calibrated confidence by class and capture condition.
- Choose a review threshold from validation data and a pre-agreed acceptable error risk. At inference, send low calibrated confidence, small top-two probability margin, or out-of-distribution/capture-quality cases to “Uncertain — manual review” instead of forcing one of the three classes.
- Report coverage and error rate among auto-classified images overall and for each class, with group-bootstrap confidence bounds. Evaluate the fixed decision rule once on the final test.

## Model experiments after data quality improves

Keep the frozen DINOv2 ViT-S/14 backbone and preprocessing fixed for the first controlled experiments. V4 uses C=1.0 and v10 C=0.1; v10’s grouped training CV scores for C=0.1 and C=1.0 were nearly tied (0.9050 vs 0.9044). Compare the regularization choices using leave-one-session/tree-out validation, not the old locked test. Also test a calibrated linear head and a simple nonlinear head only as separate experiments. Do not fine-tune or replace the backbone until verified labels, independent trees/sessions, and balanced condition coverage are materially larger.

## Audit boundaries

No retraining, model activation, model replacement, data deletion, production Render/Atlas access, deployment, commit, or push occurred in this audit. The current active model remains v10. The only repository outputs are these three Markdown reports.
