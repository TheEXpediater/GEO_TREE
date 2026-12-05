# VANE Artwork and Asset Catalog

## Canonical Android transparent PNGs

The four handoff PNGs were copied byte-for-byte into Android's `drawable-nodpi` resources. Their RGBA alpha channels were inspected, and the release source archive remains outside the repository in the Downloads handoff folder.

| File | Approx. dimensions | Best use | Notes |
|---|---:|---|---|
| `vane_tamarind_tree_hero.png` | 1346 × 1168 | Welcome/login art, branded loading, tutorial Step 1, dashboard action | Isolated transparent tree illustration; no embedded text or logo |
| `vane_leaf_healthy.png` | 496 × 325 | Healthy Leaf card/detail | Transparent decorative leaf illustration |
| `vane_leaf_spotting.png` | 463 × 320 | Spotting Leaf card/detail | Transparent decorative leaf illustration |
| `vane_leaf_powdery_mildew.png` | 410 × 319 | Powdery Mildew Leaf card/detail | Transparent decorative leaf illustration |

Android resource directory: `android/app/src/main/res/drawable-nodpi/`. Use `ContentScale.Fit` / equivalent. Keep transparent artwork inside a soft cream or pale-green image well. Do not crop the main subject, flatten the alpha, or bake a card title into the PNG.

## Source originals

The external handoff retains the 15 source PNG originals extracted from the supplied illustration archive. Dimensions and alpha channels were inspected; only the four ready-to-use illustrations above were added to the Android app.

The supplied source archive included:

- `Tamarind Tree Location Monitor-15.png`
- `Tamarind Tree Botanical Asset Sheet-13.png`
- `Tamarind Tree Monitoring Asset Sheet-14.png`
- `Tamarind Tree Health Asset Pack-12.png`
- `Tamarind Tree UI Asset Collection-11.png`
- `Tamarind Nature Asset Collection-10.png`
- `Detailed Tamarind Tree Cutout-9.png`
- `VANE Smart Tamarind Care Asset Sheet-8.png`
- `Tamarind Tree Monitoring Asset Sheet-7.png`
- `Tamarind Tree Botanical Asset Collection-6.png`
- `Realistic Tamarind Tree Cutout-5.png`
- `Tamarind Tree with Pods and Leaves-4.png`
- `Photorealistic Tamarind Tree Cutout-3.png`
- `VANE Leaf Monitoring Asset Pack-2.png`
- `VANE Tamarind Care Asset Collection-1.png`

## Preview

The external handoff's `asset_preview.jpg` is a visual contact sheet only. It was not copied into Android resources.

## Destination guidance

For Android, the chosen assets are under:

`android/app/src/main/res/drawable-nodpi/`

Canonical resource names:

- `vane_tamarind_tree_hero.png`
- `vane_leaf_healthy.png`
- `vane_leaf_spotting.png`
- `vane_leaf_powdery_mildew.png`

Use the project's established web public/source-asset directory only if the web client actually needs these illustrations. Avoid unnecessary duplicate platform copies.

## Branding and scientific caution

The tree/leaf artwork is not the VANE logo. Use the actual existing VANE V-mark/wordmark from the repository for brand identity and launcher resources.

The artwork is generated/decorative UI illustration, not validated botanical diagnostic photography. Do not claim that it proves a disease, symptom, cause, severity, or treatment. Keep the Leaf page copy neutral unless the repository contains validated content or an agricultural specialist approves it.
