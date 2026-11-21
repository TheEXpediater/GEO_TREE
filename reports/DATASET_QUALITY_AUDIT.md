# Classifier Dataset Quality Audit

## Scope

The active local classifier library in `geo_tree.classifier_images` contains 249 active records as of the audit. The model v10 training run reused 249 embeddings at dataset version 226; its recorded train/validation split is 197/52. This audit read local Docker MongoDB and image artifacts only. All 249 active-image thumbnails were reviewed in class contact sheets; full-resolution metadata and selected cross-label similarity candidates were checked. No image, label, split, model, or production record was changed. Thumbnail-based appearance notes are screening observations, not agronomic diagnosis.

## Counts and independence

| Class | Active files | v10 train | v10 validation | Distinct split groups |
|---|---:|---:|---:|---:|
| Healthy | 56 | 40 | 16 | 45 |
| Spotting | 81 | 64 | 17 | 73 |
| Powdery Mildew | 112 | 93 | 19 | 85 |
| **Total** | **249** | **197** | **52** | **203** |

There are 249 uploaded/active files, 249 unique SHA-256 contents, and 203 distinct stored `split_group` values. Twenty-six groups contain multiple photos: 18 groups of 2, 2 of 3, 3 of 4, and one each of 5, 6, and 7 images; 72 files belong to multi-photo groups. These 203 IDs are the best available estimate of independent capture/leaf groups, not a verified count of unique leaves. Actual tree and leaf IDs were not stored. Across source metadata, 92/249 files (Healthy 29, Spotting 37, Powdery Mildew 26) have no `source_part`. The number of actual capture sessions cannot be established from these records.

## Class by recorded source part

`source_part` is a source-batch proxy; it is not a validated capture-session ID. `UNKNOWN` means the active record has no source-part value.

| Active source part | Healthy | Spotting | Powdery Mildew | Total |
|---|---:|---:|---:|---:|
| Annah | 11 | 11 | 29 | 51 |
| Kyla | 5 | 10 | 10 | 25 |
| part 1 | 11 | 10 | 10 | 31 |
| part 2 | 0 | 0 | 37 | 37 |
| spotting-white | 0 | 13 | 0 | 13 |
| UNKNOWN | 29 | 37 | 26 | 92 |

| Locked test source part | Healthy | Spotting | Powdery Mildew | Test images | Active training same source-part value |
|---|---:|---:|---:|---:|---:|
| Annah | 3 | 3 | 8 | 14 | 51 |
| Kyla | 1 | 2 | 3 | 6 | 25 |
| part 1 | 3 | 3 | 2 | 8 | 31 |
| part 2 | 0 | 0 | 9 | 9 | 37 |
| spotting-blue | 0 | 10 | 0 | 10 | 0 |

For 37/47 locked images, a source-part value also appears among the current training records. Stored group IDs and raw hashes do not overlap, but source/session independence is not established by this. The 47-image set has 40 groups; class group counts are Healthy 7, Spotting 16, Powdery Mildew 17. Keep it as a fixed legacy benchmark and create a new session/tree-level holdout before the next promotion decision.

## Background screening matrix

The coarse background estimates below were made from corner-color screening on downscaled thumbnails, with an explicit mixed/uncertain category. They are useful for finding broad capture-condition skew, not ground-truth semantic labels. Categories: flat blue/pale paper; dark fabric/material; soil/ground; foliage/green background; mixed/uncertain (hands, multi-background, or corners that do not support a stable assignment).

| Class | Blue/pale paper | Dark material | Soil/ground | Foliage/green | Mixed/uncertain | Total |
|---|---:|---:|---:|---:|---:|---:|
| Healthy | 21 | 16 | 9 | 2 | 8 | 56 |
| Spotting | 37 | 22 | 18 | 1 | 3 | 81 |
| Powdery Mildew | 52 | 14 | 24 | 4 | 18 | 112 |

The visual review confirms all three classes appear in paper, soil/ground, and dark-material settings, but condition balance is uneven and many records have unknown source metadata. Foliage/green counts are very small in all classes. More importantly, some recorded batches are class-exclusive: active `part 2` has 37 Powdery Mildew and no Healthy/Spotting; `spotting-white` has 13 Spotting and no other class. The locked test has a PM-only `part 2` batch (9 images) and a Spotting-only `spotting-blue` batch (10 images). These conditions make class and source/background easy to correlate within those batches even though broad backgrounds also occur in other classes.

## Resolution and quality

| Class | Dimensions | Count |
|---|---|---:|
| Healthy | 3024x4032 | 50 |
| Healthy | 4032x3024 | 6 |
| Spotting | 3024x4032 | 67 |
| Spotting | 5712x4284 | 1 |
| Spotting | 960x1280 | 13 |
| Powdery Mildew | 2864x3082 | 1 |
| Powdery Mildew | 3024x4032 | 104 |
| Powdery Mildew | 3072x4096 | 1 |
| Powdery Mildew | 4032x3024 | 6 |

All 249 records have readable generated thumbnails and READY embeddings. 236 images are at least 3024px on their long dimension. The 13 images at 960×1280 are all Spotting and belong to the `spotting-white` archive batch; that archive manifest estimates JPEG quality 72 and shows no EXIF. Their low resolution/compression is class-specific, which can suppress small lesion details and is a potential shortcut. Per-class median stored file sizes are Healthy 2,432,315 bytes, Spotting 1,749,618 bytes, and Powdery Mildew 2,666,806 bytes. No uniform sharpness or blur score exists for all 249 files; visual review shows framing and symptom scale vary.

## Exact and near duplicates

Exact active-image SHA-256 duplicates: **0 pairs**. A pHash and dHash screen on thumbnails (Hamming distance ≤5) found one pHash pair and eight dHash pairs. These are candidate similarities, not automatic duplicates. All 249 active split groups remain within one v10 train/validation partition; no group crosses the split.

### Cross-label visual review candidates

Full-resolution review found different leaf specimens in these pairs; no exact duplicate or certain label conflict was established. Similar background and centered leaf framing remain reasons for a human label check:

- Healthy ID `9a4e1de8bb0e47a8b9c9affd6d6fcc40` (`2f70c9bb-4e37-4be4-89ed-285823b86058.jpg`) vs Powdery Mildew ID `6b19fb94ded1478c815ed757cdc6f1a6` (`143664de-9e49-476b-8042-9dc7428e1e0d.jpg`), pHash distance 4.
- Healthy ID `43173dca58d24c5285b500403cc2ccb0` (`e35aaa9b-ff4f-4507-88fc-9f535fc2d6e7.jpg`) vs Spotting ID `16f48757be1e478cba437769f947b757` (`e89ad698-2d98-4e07-b1df-8233aa74b6aa.jpg`), dHash distance 4.
- Healthy ID `3f517df225b4404588c402861a9abf69` (`f36078ba-4905-4949-b637-9e922c97cda6.jpg`) vs Spotting ID `85559e07bc434b2587d2b4a2b518ad1f` (`b31d85d0-69f3-4c10-83f9-e80d9526f5c4.jpg`), dHash distance 4.

Other low-distance same-class pairs include Healthy IDs `20a27270b90c40f1b4039c2d694a73cb` / `43173dca58d24c5285b500403cc2ccb0`, Powdery Mildew IDs `07724ef015ff49d59b87e7603ad8d172` / `dca9342faab84e11adfde2883033fbbd`, `8bfd06de298746a995372a9ae580af91` / `701b364a112b4c258781851967e630f5`, and `d5618d62a7b046b3862e24e55f14263f` / `e3069b6564c5474eaa8039adad5cf5d6`. These pairs share stored groups or are candidates for repeated views; the group field should remain authoritative for splitting.

### Label review queue (no automatic corrections)

- Review all 23 archive-labeled Spotting files because the import manifest records an owner-asserted archive-level label and no per-image class folders or expert adjudication: train batch `s01_e02e78d43ace.jpg` through `s13_678a06b38903.jpg`; held-out blue batch `s14_d473dce403b9.jpg`, `s15_68bfff1f5458.jpg`, `s16_5a76083a5cac.jpg`, `s17_ead84bd96b07.jpg`, `s18_5fb5e9f3a908.jpg`, `s19_bc8fbf523a1f.jpg`, `s20_9a2a99cf43e4.jpg`, `s21_627e2ec8dc3f.jpg`, `s22_c454091f4e01.jpg`, `s23_30af764d8afb.jpg`. The held-out s18/s21 pair shares group `sf25396d88369` and is near-similar (0.971); keep together.
- Review locked errors `Annah/Healthy/IMG_7287.HEIC`, `Annah/Healthy/IMG_7291.HEIC`, `part 1/Molds/dae9d0aa-9922-4239-a650-e323719f9671.jpg`, and Spotting s14/s18/s21/s22. The first two appear visually healthy at full frame; the Powdery Mildew/Spotting cases show small dark marks whose diagnosis cannot be confirmed from this audit.
- Review the three cross-label pHash/dHash pairs listed above. They appear to be different leaves, not literal duplicate files. Do not alter labels based on hash similarity or model predictions alone.

## Dataset bias and pipeline interpretation

The active set is image-imbalanced (Powdery Mildew 112 vs Spotting 81 vs Healthy 56), while the head uses balanced class weights. Recorded group counts are 85, 73, and 45 respectively. Imbalance may affect boundary estimates, but is not a sufficient explanation for the observed regression. The more specific risks are source-exclusive batches, low-resolution Spotting-only archive images, absent tree/session IDs for 92 images, and ungraded/owner-asserted labels.

Inference uses frozen DINOv2 ViT-S/14 CLS features (384 dimensions) followed by a balanced logistic-regression head; no backbone or preprocessing change was made. Hard Spotting examples have nearby Spotting training features even where the linear head chooses Powdery Mildew, indicating feature overlap and a decision-boundary issue. The small image set and source/session structure prevent a definitive causal claim.
