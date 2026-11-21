# DINOv3 ViT-S+/16 Evaluation — Status Report

**Status: blocked before candidate weights/training/export.** This is an experiment workspace only. No DINOv3 checkpoint was obtained, so no DINOv3 classifier, Android model, APK, or candidate evaluation is claimed.

## 1. Original repository protection

The original repository at `C:\CAPSTONE.2` was inspected read-only. Its pre-existing Git changes were preserved; this work did not edit or reset source files, model assets, APKs, credentials, registries, databases, endpoints, or releases. The Android project copy and all experiment files are under `C:\CAPSTONE.2_DINOV3_SPLUS_TEST`. No Docker database was started or modified.

The copy contains the current Android project and root Gradle wrapper/configuration, with build caches and local signing configuration excluded. Baseline model and evaluation inputs were copied separately into `data/`.

## 2. Exact Android baseline

The bundled model is **v15**, identified from the copied Android `leaf_model/manifest.json` and classifier head:

- Backbone: DINOv2 ViT-S/14, frozen.
- Feature method: 384-dimensional CLS token; L2 normalization before the classifier.
- Input: `[1, 3, 336, 336]`, RGB/NCHW.
- Preprocessing: EXIF upright; resize shorter side to 384 using Pillow bicubic; center crop 336; ImageNet mean `[0.485, 0.456, 0.406]` and standard deviation `[0.229, 0.224, 0.225]`.
- Head: multinomial logistic regression, class-balanced, C=10, max iterations 5000; classes in order **Healthy, Spotting, Powdery Mildew**.
- Android runtime: ONNX Runtime Android **1.22.0**.
- Application ID/version in the source copy: `com.geotree.app`, version `0.8.5` / code 16. This production configuration was not built or changed for this experiment.
- Backbone ONNX: 87,098,063 bytes; SHA-256 `58f899dce5f2e36126f30b731819943b85b6eab217e2cda6be06c046be48076f`.
- Head JSON SHA-256: `58958009a17833fae724a1493ea1c756cd0799dba3c923367c7d680a88c4e045`.
- Original model metadata identifies server artifact SHA-256 `d19528a543470fe540e9234e60003aa2bf919cb43375789d2326a3064eea4516`.

The existing model’s metadata reports 368 training and 92 validation images (460 total), with grouped splitting recorded by `split_group` or image SHA-256, seed 42. Per-class counts are train/validation: Healthy 101/29, Spotting 134/34, Powdery Mildew 133/29. The active image dataset itself resides in the local Docker-backed store; Docker Desktop’s Linux engine was unavailable (`docker ps` could not connect), so no raw active dataset export was attempted.

## 3. Fixed held-out baseline

The existing recovery workspace supplied a fixed legacy holdout manifest and its 207-row DINOv2 feature cache. The cache key exactly matches the v15 embedding key. The locked test contains 47 images (Healthy 7, Spotting 18, Powdery Mildew 22) and 40 recorded groups. The baseline head was evaluated read-only against the 47 cached test features. This reproduces model-head inference on the preserved DINOv2 embeddings; it does not re-run the backbone over raw test pixels.

| Metric | v15 baseline |
|---|---:|
| Accuracy | 0.8511 |
| Balanced accuracy | 0.8155 |
| Macro F1 | 0.8309 |

| Class | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Healthy | 0.8333 | 0.7143 | 0.7692 | 7 |
| Spotting | 0.9333 | 0.7778 | 0.8485 | 18 |
| Powdery Mildew | 0.8077 | 0.9545 | 0.8750 | 22 |

Confusion matrix (rows are actual, columns predicted; class order Healthy, Spotting, Powdery Mildew):

```text
[[5, 1, 1],
 [0, 14, 4],
 [1, 0, 21]]
```

Spotting → Powdery Mildew: **4**. Powdery Mildew → Spotting: **0**. The holdout is the legacy fixed benchmark, not a verified tree/session-independent set. Its source batches have known class/source confounding and overlapping source-part names with training data; the audit says tree IDs are absent and session independence cannot be certified. Background-specific ground truth is unavailable. Source-part breakdowns are retained in `reports/baseline_v15_metrics.json` as capture-source proxies, not background labels.

## 4. DINOv3 license and checkpoint access

The complete official license text is saved at `licenses/DINOv3-LICENSE.md` (7,503 bytes; SHA-256 `25d122eb8f5b880fd23c736fb6ea8018ee45c12237e00b8a86d14c653904999e`). The official DINOv3 model card specifies ViT-S+/16 as 29M parameters, 384-dimensional embeddings, four register tokens, patch size 16, SwiGLU and RoPE. The requested primary feature is the CLS token. The current 336-pixel crop is divisible by 16, but candidate input normalization and model-specific handling still require implementation and validation.

The official checkpoint target indicated by Meta’s repository is:

`https://dl.fbaipublicfiles.com/dinov3/dinov3_vits16plus/dinov3_vits16plus_pretrain_lvd1689m-4057cbaa.pth`

A direct request before and after the user reported authorized access returned **HTTP 403 Forbidden**. No authorized URL was included in the message, no checkpoint appeared in the experiment weights folder, and no matching checkpoint exists in the searched local Torch/Hugging Face caches. Opening the checkpoint URL in the local browser was rejected by the execution environment policy. This environment therefore has no working authorized checkpoint URL or file. I did not use mirrors, unofficial weights, or bypass access controls. There is no checkpoint checksum to report.

Required attribution for any eventual DINOv3 test app/documentation is **“Built with DINOv3”**. The license copy and this requirement are recorded here. Since no candidate materials were acquired, no test distribution/APK was created.

## 5. Dataset, candidate training, and candidate evaluation

No DINOv3 features were extracted and no classifier was trained. The candidate and baseline therefore cannot be compared on the same held-out predictions. Candidate training/validation counts, feature cache, seeds, classifier configuration, extraction time, and fitting time are **not applicable**. No test images were used for tuning, and no labels were modified or synthesized.

The 249-image active library described in the existing dataset audit and the v15 model’s 460-row training snapshot are different recorded snapshots. Because the local MongoDB/Docker service was unavailable, the v15 training images and exact group assignment could not be exported or reconstructed locally. The 47-image legacy benchmark remains available only through the existing DINOv2 feature cache and its manifest.

## 6. Export and runtime compatibility

The existing application uses ONNX Runtime Android 1.22.0 and an ONNX backbone that emits a 384-value feature vector. No DINOv3 export was attempted without the actual official weights. Consequently RoPE/SwiGLU operator support, graph conversion, output tensor shape, Python-versus-ONNX numerical parity, Android parity, and device compatibility are **unverified**. No operation was approximated or removed.

## 7. Android project, APK, and device

The copied Android project is at `C:\CAPSTONE.2_DINOV3_SPLUS_TEST\android`. The original app ID and model in that copy have not been relabeled or substituted. No DINOv3 test app was completed, and no APK was built.

- Requested APK path: `C:\CAPSTONE.2_DINOV3_SPLUS_TEST\release\geotree-dinov3-splus-test.apk` — **not created**.
- APK size/SHA-256: **not applicable**.
- Device: SDK `adb.exe` was found at `C:\Users\Admin\AppData\Local\Android\Sdk\platform-tools\adb.exe`; `adb devices -l` showed no connected device. An AVD named `Medium_Phone` is configured but was not launched.
- Installation, offline candidate inference, latency, PSS/memory, startup time, crashes, OOM, and ANR checks: **not run**.
- Android Studio is installed and was opened on the isolated project copy. No APK build was run because the copied app still contains the baseline DINOv2 model and there is no DINOv3 artifact to integrate.

## 8. Host resources

At inspection, system RAM was 15.79 GiB, GPU was NVIDIA GeForce GTX 1050 Ti with 4 GiB VRAM (about 1 GiB already in use), and C: had about 9.54 GiB free. CUDA is available at the driver level; Python 3.13 has no Torch installation. No large download, Torch install, or extraction was performed. Batch-size-1 frozen extraction and CPU fallback remain appropriate if access is granted and dependencies are installed in this isolated workspace.

## 9. Completion states

| Stage | Result |
|---|---|
| Isolated project and baseline artifacts copied | **Complete** |
| Exact baseline identified | **Complete** |
| Baseline scored on fixed 47-image cached-feature holdout | **Complete** |
| Official DINOv3 weights downloaded and verified | **Blocked: official endpoint 403; access request required** |
| Frozen DINOv3 features extracted / classifier trained | **Not run** |
| DINOv3 candidate evaluation | **Not run** |
| Android-compatible export / parity | **Not run** |
| Experimental app build / APK hash | **Not built** |
| Device install / real-device test | **Not run; no device connected** |

## References

- Official implementation: https://github.com/facebookresearch/dinov3
- Official model card: https://github.com/facebookresearch/dinov3/blob/main/MODEL_CARD.md
- Official license: https://github.com/facebookresearch/dinov3/blob/main/LICENSE.md
- Official access request: https://ai.meta.com/resources/models-and-libraries/dinov3-downloads/

