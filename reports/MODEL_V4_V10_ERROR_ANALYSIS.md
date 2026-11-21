# Classifier v4 vs v10 Error Analysis

## Scope and reproducibility

Both preserved classifier heads were evaluated read-only against the same 47 locked image features using the repository preprocessing key `dinov2_vits14|336px|resize384-bicubic-centercrop|imagenet-norm|cls|v1`. The v4 artifact SHA-256 is `7be23f8e3e051abb47089b39506b7a48772edb6cc5818e2219a67cee9d5aca41`; v10 is `d9e3ecffd2ab404e186ca8f7b26e7c5c25e06a9837b208a7e59259e9ea24903f`. The v4 file hash was checked against the local Docker artifact. Inputs are the locked manifest and feature cache in `C:\GEO_TREE_RECOVERY\spotting-retrain-2026-10-30\manifests\`. No model, dataset image, split, production service, or active-model pointer was changed.

## Result

| Metric | v4 | v10 | Change |
|---|---:|---:|---:|
| Correct / images | 41 / 47 | 40 / 47 | −1 image |
| Accuracy | 0.8723 | 0.8511 | −0.0213 |
| Macro F1 | 0.8465 | 0.8309 | −0.0156 |
| Spotting recall | 0.8333 (15/18) | 0.7778 (14/18) | −0.0556 |
| Powdery Mildew recall | 0.9545 (21/22) | 0.9545 (21/22) | 0 |
| Healthy recall | 0.7143 (5/7) | 0.7143 (5/7) | 0 |

The paired difference is one image: 6 errors are shared, one image is correct only under v4, none are correct only under v10, and 40 are correct under both. Exact paired McNemar test has one discordant pair and p=1.0; this 47-image result does not establish a reliable population-level regression. The v10 score is lower on this fixed set, but the difference is not evidence that its general performance is worse.

### Confusion matrices

Rows are actual class; columns are predicted class. Order: Healthy, Spotting, Powdery Mildew.

**v4**

| | Healthy | Spotting | Powdery Mildew |
|---|---:|---:|---:|
| Healthy | 5 | 2 | 0 |
| Spotting | 0 | 15 | 3 |
| Powdery Mildew | 1 | 0 | 21 |

**v10**

| | Healthy | Spotting | Powdery Mildew |
|---|---:|---:|---:|
| Healthy | 5 | 1 | 1 |
| Spotting | 0 | 14 | 4 |
| Powdery Mildew | 1 | 0 | 21 |

V10’s four Spotting false negatives are all predicted as Powdery Mildew. The sole correctness regression is `s21_627e2ec8dc3f.jpg`: v4 assigns Spotting at 0.580, while v10 assigns Powdery Mildew at 0.718. It shares a capture-group ID with `s18_5fb5e9f3a908.jpg`, so those two test photos are not independent leaf examples.

## Image-level paired comparison

Confidence is the largest softmax probability from each existing head. `Both wrong; prediction changed` means correctness stayed wrong although the predicted class changed. For condition codes, see the visual metadata table immediately below. The capture-group ID is the available grouping identifier; it is not a verified tree or botanical leaf ID.

| Image ID / source path | Filename | Actual | v4 prediction / confidence | v10 prediction / confidence | Comparison | Source / group / condition | Resolution |
|---|---|---|---|---|---|---|---:|
| Annah/Healthy/IMG_7287.HEIC | IMG_7287.HEIC | Healthy | Spotting / 0.727 | Spotting / 0.754 | Both wrong | Annah / `gd783f9f7d7c7` / A | 3024×4032 |
| Annah/Healthy/IMG_7288.HEIC | IMG_7288.HEIC | Healthy | Healthy / 0.945 | Healthy / 0.751 | Both correct | Annah / `gf33d06d83f1f` / A | 3024×4032 |
| Annah/Healthy/IMG_7291.HEIC | IMG_7291.HEIC | Healthy | Spotting / 0.493 | Powdery Mildew / 0.741 | Both wrong; prediction changed | Annah / `gde3701946433` / A | 3024×4032 |
| Annah/Mold/IMG_7232.HEIC | IMG_7232.HEIC | Powdery Mildew | Powdery Mildew / 0.961 | Powdery Mildew / 0.929 | Both correct | Annah / `gc5a736782992` / A | 3024×4032 |
| Annah/Mold/IMG_7233.HEIC | IMG_7233.HEIC | Powdery Mildew | Powdery Mildew / 0.743 | Powdery Mildew / 0.689 | Both correct | Annah / `gc5a736782992` / A | 3024×4032 |
| Annah/Mold/IMG_7234.HEIC | IMG_7234.HEIC | Powdery Mildew | Powdery Mildew / 0.982 | Powdery Mildew / 0.960 | Both correct | Annah / `g452a5f1a74c4` / A | 3024×4032 |
| Annah/Mold/IMG_7246.HEIC | IMG_7246.HEIC | Powdery Mildew | Powdery Mildew / 0.936 | Powdery Mildew / 0.881 | Both correct | Annah / `gd671d220987a` / A | 3024×4032 |
| Annah/Mold/IMG_7261.HEIC | IMG_7261.HEIC | Powdery Mildew | Powdery Mildew / 0.958 | Powdery Mildew / 0.906 | Both correct | Annah / `ge27991d4605a` / A | 3024×4032 |
| Annah/Mold/IMG_7262.HEIC | IMG_7262.HEIC | Powdery Mildew | Powdery Mildew / 0.987 | Powdery Mildew / 0.924 | Both correct | Annah / `ge27991d4605a` / A | 3024×4032 |
| Annah/Mold/IMG_7263.HEIC | IMG_7263.HEIC | Powdery Mildew | Powdery Mildew / 0.976 | Powdery Mildew / 0.827 | Both correct | Annah / `ge27991d4605a` / A | 3024×4032 |
| Annah/Mold/IMG_7264.HEIC | IMG_7264.HEIC | Powdery Mildew | Powdery Mildew / 0.917 | Powdery Mildew / 0.729 | Both correct | Annah / `ge27991d4605a` / A | 3024×4032 |
| Annah/Spotting/IMG_7269.HEIC | IMG_7269.HEIC | Spotting | Spotting / 0.809 | Spotting / 0.740 | Both correct | Annah / `g19899058985d` / A | 3024×4032 |
| Annah/Spotting/IMG_7270.HEIC | IMG_7270.HEIC | Spotting | Spotting / 0.766 | Spotting / 0.606 | Both correct | Annah / `g19899058985d` / A | 3024×4032 |
| Annah/Spotting/IMG_7274.HEIC | IMG_7274.HEIC | Spotting | Spotting / 0.991 | Spotting / 0.980 | Both correct | Annah / `g8e4f5599c1cc` / A | 3024×4032 |
| Kyla/Healthy/85d72fcc-62f0-49d8-a124-c8127d0a8091.jpg | 85d72fcc-62f0-49d8-a124-c8127d0a8091.jpg | Healthy | Healthy / 0.743 | Healthy / 0.942 | Both correct | Kyla / `g9e9f3d6307ea` / K | 3024×4032 |
| Kyla/Mold/0bf372bd-9a7d-41d9-82e0-5ad615ff1c5a.jpg | 0bf372bd-9a7d-41d9-82e0-5ad615ff1c5a.jpg | Powdery Mildew | Powdery Mildew / 0.982 | Powdery Mildew / 0.828 | Both correct | Kyla / `g5e09742c68d4` / K | 3024×4032 |
| Kyla/Mold/fd77c687-8dac-41a3-91d3-da3e75239a2d.jpg | fd77c687-8dac-41a3-91d3-da3e75239a2d.jpg | Powdery Mildew | Powdery Mildew / 0.820 | Powdery Mildew / 0.773 | Both correct | Kyla / `g5c08468a209c` / K | 3024×4032 |
| Kyla/Mold/ff76252b-4ff3-489d-9e1e-ca1781e7d266.jpg | ff76252b-4ff3-489d-9e1e-ca1781e7d266.jpg | Powdery Mildew | Powdery Mildew / 0.983 | Powdery Mildew / 0.915 | Both correct | Kyla / `gba07db2d730c` / K | 3024×4032 |
| Kyla/Spotting/91b6dab0-384b-4bbb-94a8-7f42da219399.jpg | 91b6dab0-384b-4bbb-94a8-7f42da219399.jpg | Spotting | Spotting / 0.974 | Spotting / 0.887 | Both correct | Kyla / `g978a0a344817` / K | 3024×4032 |
| Kyla/Spotting/cc648d1f-bdb0-4a28-b45d-ba8459e38c21.jpg | cc648d1f-bdb0-4a28-b45d-ba8459e38c21.jpg | Spotting | Spotting / 0.987 | Spotting / 0.948 | Both correct | Kyla / `ga62cfe407b2e` / K | 3024×4032 |
| part 1/Healthy/45660c06-fff5-4c77-b148-04f686a09e62.jpg | 45660c06-fff5-4c77-b148-04f686a09e62.jpg | Healthy | Healthy / 0.810 | Healthy / 0.689 | Both correct | part 1 / `g29e65753051e` / P1 | 3024×4032 |
| part 1/Healthy/a680e74c-c9d1-42c5-b1b6-aa5c2a565829.jpg | a680e74c-c9d1-42c5-b1b6-aa5c2a565829.jpg | Healthy | Healthy / 0.989 | Healthy / 0.980 | Both correct | part 1 / `gb398bde7d3d3` / P1 | 3024×4032 |
| part 1/Healthy/e8a80ad5-d363-41d9-ac3d-81911bf49f4c.jpg | e8a80ad5-d363-41d9-ac3d-81911bf49f4c.jpg | Healthy | Healthy / 0.948 | Healthy / 0.918 | Both correct | part 1 / `g99080d6302df` / P1 | 3024×4032 |
| part 1/Molds/dae9d0aa-9922-4239-a650-e323719f9671.jpg | dae9d0aa-9922-4239-a650-e323719f9671.jpg | Powdery Mildew | Healthy / 0.572 | Healthy / 0.609 | Both wrong | part 1 / `gb2664be7729a` / P1 | 3024×4032 |
| part 1/Molds/eb4b247c-4287-4c2a-b1f2-ead0ec151590.jpg | eb4b247c-4287-4c2a-b1f2-ead0ec151590.jpg | Powdery Mildew | Powdery Mildew / 0.989 | Powdery Mildew / 0.966 | Both correct | part 1 / `gf248bd92ba46` / P1 | 3024×4032 |
| part 1/Spot/4313714a-f6cc-4010-9292-2226c5cfdfe2.jpg | 4313714a-f6cc-4010-9292-2226c5cfdfe2.jpg | Spotting | Spotting / 0.998 | Spotting / 0.984 | Both correct | part 1 / `g3834bf60fe4a` / P1 | 3024×4032 |
| part 1/Spot/6ef7e57b-949d-4f0f-9ed9-e1fe53aed2ca.jpg | 6ef7e57b-949d-4f0f-9ed9-e1fe53aed2ca.jpg | Spotting | Spotting / 0.999 | Spotting / 0.993 | Both correct | part 1 / `gaa27f04dc794` / P1 | 3024×4032 |
| part 1/Spot/d4b6aab6-841f-4e61-abf8-d6c2da29a265.jpg | d4b6aab6-841f-4e61-abf8-d6c2da29a265.jpg | Spotting | Spotting / 0.993 | Spotting / 0.958 | Both correct | part 1 / `g64c2c924d5ca` / P1 | 3024×4032 |
| part 2/powdery mildew/16acb660-9d88-4b0b-ab8c-53d8830b9b5b.jpg | 16acb660-9d88-4b0b-ab8c-53d8830b9b5b.jpg | Powdery Mildew | Powdery Mildew / 0.897 | Powdery Mildew / 0.776 | Both correct | part 2 / `gc998b30219bd` / P2 | 3024×4032 |
| part 2/powdery mildew/2d47da00-203b-4a94-b04b-acb2b8589362.jpg | 2d47da00-203b-4a94-b04b-acb2b8589362.jpg | Powdery Mildew | Powdery Mildew / 0.853 | Powdery Mildew / 0.872 | Both correct | part 2 / `g3108e0a8762a` / P2 | 3024×4032 |
| part 2/powdery mildew/3ec4ba3d-d2e6-431b-8ed0-fce75f77c751.jpg | 3ec4ba3d-d2e6-431b-8ed0-fce75f77c751.jpg | Powdery Mildew | Powdery Mildew / 0.653 | Powdery Mildew / 0.528 | Both correct | part 2 / `g7138f643ff48` / P2 | 3024×4032 |
| part 2/powdery mildew/978d2fd5-aa24-4508-849f-d421700f1a1c.jpg | 978d2fd5-aa24-4508-849f-d421700f1a1c.jpg | Powdery Mildew | Powdery Mildew / 0.815 | Powdery Mildew / 0.662 | Both correct | part 2 / `gc998b30219bd` / P2 | 3024×4032 |
| part 2/powdery mildew/a59832a7-52b8-4d67-b855-36fb55b1aeca.jpg | a59832a7-52b8-4d67-b855-36fb55b1aeca.jpg | Powdery Mildew | Powdery Mildew / 0.919 | Powdery Mildew / 0.801 | Both correct | part 2 / `gec6008bf7d63` / P2 | 3024×4032 |
| part 2/powdery mildew/IMG_9555.HEIC | IMG_9555.HEIC | Powdery Mildew | Powdery Mildew / 0.998 | Powdery Mildew / 0.952 | Both correct | part 2 / `gf03f694ab78f` / P2 | 3024×4032 |
| part 2/powdery mildew/IMG_9556.HEIC | IMG_9556.HEIC | Powdery Mildew | Powdery Mildew / 0.998 | Powdery Mildew / 0.918 | Both correct | part 2 / `g16e877bf8b09` / P2 | 3024×4032 |
| part 2/powdery mildew/IMG_9557.HEIC | IMG_9557.HEIC | Powdery Mildew | Powdery Mildew / 0.994 | Powdery Mildew / 0.911 | Both correct | part 2 / `g5e797f35c93e` / P2 | 3024×4032 |
| part 2/powdery mildew/IMG_9560.HEIC | IMG_9560.HEIC | Powdery Mildew | Powdery Mildew / 1.000 | Powdery Mildew / 0.995 | Both correct | part 2 / `g899f223a3aa9` / P2 | 3024×4032 |
| s14_d473dce403b9.jpg | photo_6273723214366185263_y.jpg | Spotting | Powdery Mildew / 0.550 | Powdery Mildew / 0.654 | Both wrong | spotting-blue / `sb63a133240a2` / SB | 960×1280 |
| s15_68bfff1f5458.jpg | photo_6273723214366185264_y.jpg | Spotting | Spotting / 0.994 | Spotting / 0.684 | Both correct | spotting-blue / `s6f7bac16f9b6` / SB | 960×1280 |
| s16_5a76083a5cac.jpg | photo_6273723214366185265_y.jpg | Spotting | Spotting / 0.802 | Spotting / 0.650 | Both correct | spotting-blue / `s80d6c17d0c77` / SB | 960×1280 |
| s17_ead84bd96b07.jpg | photo_6273723214366185266_y.jpg | Spotting | Spotting / 0.845 | Spotting / 0.650 | Both correct | spotting-blue / `sa40cfa893e7e` / SB | 960×1280 |
| s18_5fb5e9f3a908.jpg | photo_6273723214366185267_y.jpg | Spotting | Powdery Mildew / 0.701 | Powdery Mildew / 0.786 | Both wrong | spotting-blue / `sf25396d88369` / SB | 960×1280 |
| s19_bc8fbf523a1f.jpg | photo_6273723214366185268_y.jpg | Spotting | Spotting / 0.950 | Spotting / 0.751 | Both correct | spotting-blue / `sb40e3d03300a` / SB | 960×1280 |
| s20_9a2a99cf43e4.jpg | photo_6273723214366185269_y.jpg | Spotting | Spotting / 0.875 | Spotting / 0.653 | Both correct | spotting-blue / `s88542759645b` / SB | 960×1280 |
| s21_627e2ec8dc3f.jpg | photo_6273723214366185270_y.jpg | Spotting | Spotting / 0.580 | Powdery Mildew / 0.718 | Regressed: v4 only correct | spotting-blue / `sf25396d88369` / SB | 960×1280 |
| s22_c454091f4e01.jpg | photo_6273723214366185271_y.jpg | Spotting | Powdery Mildew / 0.781 | Powdery Mildew / 0.644 | Both wrong | spotting-blue / `s92a90751947f` / SB | 960×1280 |
| s23_30af764d8afb.jpg | photo_6273723214366185272_y.jpg | Spotting | Spotting / 0.832 | Spotting / 0.611 | Both correct | spotting-blue / `s9bcc128c4294` / SB | 960×1280 |

### Visual condition key

| Code / source rows | Background and lighting seen in the images | Camera angle and apparent distance | Symptom visibility |
|---|---|---|---|
| A — Annah (14 images: H3 / S3 / PM8) | Hand-held leaf against soil/leaf litter; outdoor ambient light with some shade and uneven brightness. | Close leaf view, hand-held and variably oblique; physical distance is not recorded. | Visible leaf surface varies; no validated severity grade. |
| K — Kyla (6: H1 / S2 / PM3) | Hand-held leaf over ground/leaf litter, outdoor ambient light. | Close, variably angled; no scale or distance metadata. | No systematic severity score. |
| P1 — part 1 (8: H3 / S3 / PM2) | Detached leaves on pale blue/gray paper, relatively even/cool light. | Mostly top-down; framing varies. | Disease marks are small in several examples; not expert graded. |
| P2 — part 2 (9: all PM) | Detached leaves on pale blue/white paper. | Mostly top-down, close whole-leaf framing. | Visible markings vary; no independent severity grade. |
| SB — spotting-blue session (10: all Spotting) | Detached photos on pale blue/white background; the source import manifest calls this session `blue`. | Mostly top-down; several leaves occupy a small part of the frame. Source images are 960×1280. | Sparse dark specks are visible in some images; severity is not independently graded. |

The visual descriptions are observations, not disease diagnoses. Angle is described qualitatively; no camera-distance, lighting-meter, or severity metadata exists for these photos. The locked test contains 47 images from 40 recorded groups: Healthy 7 groups, Spotting 16, Powdery Mildew 17.

### Required correctness subsets

**Incorrect under both v4 and v10 (6):** IMG_7287.HEIC; IMG_7291.HEIC; `part 1/Molds/dae9d0aa-9922-4239-a650-e323719f9671.jpg`; s14_d473dce403b9.jpg; s18_5fb5e9f3a908.jpg; s22_c454091f4e01.jpg.

**Correct under v4, incorrect under v10 (1):** s21_627e2ec8dc3f.jpg.

**Incorrect under v4, correct under v10:** none.

**Correct under both (40):**
- `Annah/Healthy/IMG_7288.HEIC`; `Annah/Mold/IMG_7232.HEIC`; `Annah/Mold/IMG_7233.HEIC`; `Annah/Mold/IMG_7234.HEIC`; `Annah/Mold/IMG_7246.HEIC`.
- `Annah/Mold/IMG_7261.HEIC`; `Annah/Mold/IMG_7262.HEIC`; `Annah/Mold/IMG_7263.HEIC`; `Annah/Mold/IMG_7264.HEIC`; `Annah/Spotting/IMG_7269.HEIC`.
- `Annah/Spotting/IMG_7270.HEIC`; `Annah/Spotting/IMG_7274.HEIC`; `Kyla/Healthy/85d72fcc-62f0-49d8-a124-c8127d0a8091.jpg`; `Kyla/Mold/0bf372bd-9a7d-41d9-82e0-5ad615ff1c5a.jpg`; `Kyla/Mold/fd77c687-8dac-41a3-91d3-da3e75239a2d.jpg`.
- `Kyla/Mold/ff76252b-4ff3-489d-9e1e-ca1781e7d266.jpg`; `Kyla/Spotting/91b6dab0-384b-4bbb-94a8-7f42da219399.jpg`; `Kyla/Spotting/cc648d1f-bdb0-4a28-b45d-ba8459e38c21.jpg`; `part 1/Healthy/45660c06-fff5-4c77-b148-04f686a09e62.jpg`; `part 1/Healthy/a680e74c-c9d1-42c5-b1b6-aa5c2a565829.jpg`.
- `part 1/Healthy/e8a80ad5-d363-41d9-ac3d-81911bf49f4c.jpg`; `part 1/Molds/eb4b247c-4287-4c2a-b1f2-ead0ec151590.jpg`; `part 1/Spot/4313714a-f6cc-4010-9292-2226c5cfdfe2.jpg`; `part 1/Spot/6ef7e57b-949d-4f0f-9ed9-e1fe53aed2ca.jpg`; `part 1/Spot/d4b6aab6-841f-4e61-abf8-d6c2da29a265.jpg`.
- `part 2/powdery mildew/16acb660-9d88-4b0b-ab8c-53d8830b9b5b.jpg`; `part 2/powdery mildew/2d47da00-203b-4a94-b04b-acb2b8589362.jpg`; `part 2/powdery mildew/3ec4ba3d-d2e6-431b-8ed0-fce75f77c751.jpg`; `part 2/powdery mildew/978d2fd5-aa24-4508-849f-d421700f1a1c.jpg`; `part 2/powdery mildew/a59832a7-52b8-4d67-b855-36fb55b1aeca.jpg`.
- `part 2/powdery mildew/IMG_9555.HEIC`; `part 2/powdery mildew/IMG_9556.HEIC`; `part 2/powdery mildew/IMG_9557.HEIC`; `part 2/powdery mildew/IMG_9560.HEIC`; `s15_68bfff1f5458.jpg`.
- `s16_5a76083a5cac.jpg`; `s17_ead84bd96b07.jpg`; `s19_bc8fbf523a1f.jpg`; `s20_9a2a99cf43e4.jpg`; `s23_30af764d8afb.jpg`.

## What the actual errors look like

- `Annah/Healthy/IMG_7287.HEIC` (group `gd783f9f7d7c7`): a close, hand-held leaf over leaf litter; no obvious disease mark is visible at the provided view. Both heads call it Spotting (0.727 / 0.754). The training nearest-neighbor set is mixed: 3 of the top 5 are Spotting, and two are Powdery Mildew. This is a difficult appearance/background example; the prediction does not establish that the Healthy label is wrong.
- `Annah/Healthy/IMG_7291.HEIC` (group `gde3701946433`): similar hand-held/soil context, with no obvious lesion visible at full frame. V4 calls Spotting at 0.493; v10 changes to Powdery Mildew at 0.741, still wrong. The top neighbor is Healthy, while the v10 class centroid is slightly closer to Powdery Mildew than Healthy.
- `part 1/Molds/dae9d0aa-9922-4239-a650-e323719f9671.jpg` (group `gb2664be7729a`): detached leaf on blue paper. Small dark surface marks are visible, but the image alone does not establish whether they are mildew, spotting, or another mark. Both heads call it Healthy (0.572 / 0.609). Nearest Healthy and Powdery Mildew feature similarities are nearly tied (0.9601 / 0.9600); request human label review.
- s14, s18, s21, and s22 are Spotting examples photographed on pale paper. Small dark specks are visible, but diagnosis/severity is not independently confirmed. Both models assign Powdery Mildew to s14, s18, and s22; v10 additionally regresses s21. s18 and s21 share group `sf25396d88369` and the source manifest flags them as near-similar (0.971); count them as one leaf group for error interpretation.
- V10’s seven wrong predictions all have confidence at or above 0.609; none would be sent to manual review by the current 0.6 cutoff. The single prediction below 0.6 is correct. The current cutoff therefore does not catch any of the observed v10 mistakes.

## Why more training images did not produce a higher score

V4 used 125 training and 32 validation images; v10 used 197 training and 52 validation images. Spotting training support rose from 35 to 64, but the new head corrected none of v4’s six locked-set errors. The only changed correctness outcome is s21, from correct to wrong. More files do not necessarily add independent leaves, diagnostic symptom variation, or new capture conditions.

Both heads use the same frozen DINOv2 ViT-S/14 CLS feature extractor (384 dimensions), 336px input, 384px resize, bicubic center crop, ImageNet normalization, and multinomial logistic-regression head with balanced class weights. V4 selected C=1.0; v10 selected C=0.1. On v10’s training-only grouped CV, C=0.1 scored macro-F1 0.9050 and C=1.0 scored 0.9044, a near tie. V4’s corresponding selected-C score was 0.8318. These are internal CV numbers on different datasets, not comparable held-out test results. Because training data and C both changed, this audit cannot attribute s21’s regression to regularization alone.

Frozen-feature diagnostics also show overlap rather than a simple absence of Spotting examples: the nearest v10-training examples for s14 and s18 are mostly Spotting, and the Spotting class centroid is closer than Powdery Mildew for s14, s18, and s21. Yet v10’s linear head assigns them to Powdery Mildew. For s22 the two centroids are nearly tied. This is consistent with overlapping frozen features and a changed linear decision boundary; it does not prove a backbone limitation by itself.

## Test-set limitation

The test is image-disjoint from active training by the preserved raw-hash screen and has no shared recorded `split_group` IDs with the 249 active images. However, 37 of the 47 test rows have source-part values (Annah, Kyla, part 1, part 2) that also occur in active training. Source-part is not a guaranteed session ID, and tree IDs are absent, so session/tree independence cannot be certified for those 37. The ten `spotting-blue` photos are a distinct named session from the active `spotting-white` photos. Treat this as a fixed legacy image benchmark, not a clean estimate of performance on unseen trees and capture sessions.
