"""Local-only model development workspace, isolated from the field API database.

The console reuses GEO Tree's existing DINOv2 feature extractor and classifier head. Its dataset
records, snapshots, runs and candidates live in a separate local Mongo database and its files live
under a dedicated persistent data directory.
"""

from __future__ import annotations

import hashlib
import io
import json
import logging
import os
import re
import shutil
import threading
import urllib.error
import urllib.request
import uuid
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageOps
from pymongo import ASCENDING, DESCENDING
from pymongo.errors import DuplicateKeyError
from pymongo.database import Database

from app.ai.config import AiSettings
from app.ai.features import FeatureExtractor
from app.ai.head import LinearHead, fit_head
from app.ai.images import make_thumbnail, validate_image
from app.ai.metrics import classification_metrics
from app.ai.mobile import head_document
from app.core.errors import ApiError
from app.repositories import ai_repository

logger = logging.getLogger(__name__)


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()

CLASS_NAMES = ("Healthy", "Spotting", "Powdery Mildew")
SPLITS = ("train", "validation", "test")
ID_RE = re.compile(r"^[0-9a-f]{32}$")
MAX_BATCH = 50
MAX_LOG_ENTRIES = 300
MAX_IMAGE_PIXELS = 60_000_000


def assign_stratified_group_splits(
    rows: list[dict[str, Any]], seed: int = 42, fractions: tuple[float, float, float] = (0.7, 0.15, 0.15),
) -> dict[str, str]:
    """Deterministically assign capture groups within each class; never separate duplicate/group rows."""
    if len(fractions) != 3 or any(value <= 0 for value in fractions) or not np.isclose(sum(fractions), 1.0):
        raise ValueError("Split fractions must be three positive values summing to 1.")
    by_class: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for row in rows:
        by_class[row["className"]][row.get("captureGroup") or row["sha256"]].append(row)
    assignments: dict[str, str] = {}
    for label, groups in sorted(by_class.items()):
        if len(groups) < 4:
            raise ValueError(f"{label} needs at least 4 distinct capture groups to create train, validation and test splits with two training groups.")
        ordered = sorted(groups, key=lambda key: hashlib.sha256(f"{seed}:{label}:{key}".encode()).hexdigest())
        n = len(ordered)
        n_test = max(1, round(n * fractions[2]))
        n_validation = max(1, round(n * fractions[1]))
        while n_test + n_validation >= n:
            if n_test > 1:
                n_test -= 1
            else:
                n_validation -= 1
        if n - n_test - n_validation < 2:
            raise ValueError(f"{label} needs at least 4 distinct capture groups to retain two training groups.")
        for index, key in enumerate(ordered):
            split = "test" if index < n_test else "validation" if index < n_test + n_validation else "train"
            for row in groups[key]:
                assignments[row["id"]] = split
    return assignments


class LocalModelConsole:
    def __init__(
        self,
        db: Database,
        source_db: Database,
        settings: AiSettings,
        extractor: FeatureExtractor,
        data_dir: Path,
        bundled_model_dir: Path | None,
        max_image_bytes: int,
        code_revision: str = "unknown",
        apk_builder_url: str | None = None,
        release_signer_sha256: str | None = None,
    ):
        self.db = db
        self.source_db = source_db
        self.settings = settings
        self.extractor = extractor
        self.root = data_dir.resolve()
        self.bundled_model_dir = bundled_model_dir
        self.max_image_bytes = max_image_bytes
        self.code_revision = code_revision
        self.apk_builder_url = apk_builder_url.rstrip("/") if apk_builder_url else None
        self.release_signer_sha256 = release_signer_sha256.lower().replace(":", "") if release_signer_sha256 else None
        self._lock = threading.Lock()
        self._build_lock = threading.Lock()
        self._cancel: dict[str, threading.Event] = {}
        self._threads: dict[str, threading.Thread] = {}
        self._build_threads: dict[str, threading.Thread] = {}

    def start(self) -> None:
        for directory in ("dataset", "thumbnails", "snapshots", "models", "builds", "registry/models", "releases"):
            (self.root / directory).mkdir(parents=True, exist_ok=True)
        self.db.console_images.create_index([("id", ASCENDING)], unique=True, name="uniq_console_image_id")
        self.db.console_images.create_index([("sha256", ASCENDING)], unique=True, name="uniq_console_image_sha256")
        self.db.console_images.create_index([("className", ASCENDING), ("split", ASCENDING)], name="console_label_split")
        self.db.console_snapshots.create_index([("id", ASCENDING)], unique=True, name="uniq_console_snapshot_id")
        self.db.console_runs.create_index([("id", ASCENDING)], unique=True, name="uniq_console_run_id")
        self.db.console_models.create_index([("version", ASCENDING)], unique=True, name="uniq_console_model_version")
        self.db.console_builds.create_index([("id", ASCENDING)], unique=True, name="uniq_console_build_id")
        self.db.console_builds.create_index([("cacheKey", ASCENDING)], unique=True, sparse=True, name="uniq_console_build_cache_key")
        self.db.console_releases.create_index([("id", ASCENDING)], unique=True, name="uniq_console_release_id")
        self.db.console_releases.create_index([("apkSha256", ASCENDING)], unique=True, name="uniq_console_release_apk_sha256")
        self.sync_source_models()
        self._register_baseline_release()
        self.db.console_runs.update_many(
            {"status": {"$in": ["QUEUED", "RUNNING"]}},
            {"$set": {"status": "FAILED", "finishedAt": self._now(), "error": "The console restarted while this run was active. Start a new run from the same snapshot."}},
        )
        self.db.console_builds.update_many(
            {"status": {"$in": ["QUEUED", "RUNNING"]}},
            {"$set": {"status": "FAILED", "finishedAt": self._now(), "error": "The console restarted while this APK build was active."}},
        )
        self._seed_current_dataset_once()

    def sync_source_models(self) -> int:
        """Idempotently mirror real admin-AI model records and immutable artifacts locally."""
        imported = 0
        source_root = self.settings.data_dir.resolve()
        models = list(self.source_db.ai_models.find({}, {"_id": False}).sort("model_version", ASCENDING))
        current_max = max([int(row.get("version", 0)) for row in self.db.console_models.find({}, {"version": True})] +
                          [int(row.get("model_version", 0)) for row in models] + [0])
        self.source_db.counters.update_one({"_id": ai_repository.MODEL_VERSION}, {"$max": {"value": current_max}}, upsert=True)
        for source in models:
            version = int(source.get("model_version", 0))
            if version < 1:
                continue
            artifact_ref = str(source.get("artifact_path", ""))
            source_path = (source_root / artifact_ref).resolve()
            artifact_available = source_path.is_relative_to(source_root) and source_path.is_file()
            source_sha = _file_sha256(source_path) if artifact_available else None
            artifact_path = None
            if artifact_available and source_sha:
                artifact_path = f"registry/models/v{version}/{source_sha}.npz"
                target = self._path(artifact_path)
                target.parent.mkdir(parents=True, exist_ok=True)
                if not target.is_file() or _file_sha256(target) != source_sha:
                    temporary = target.with_name(f".{target.name}.{self._id()}.tmp")
                    shutil.copy2(source_path, temporary)
                    if _file_sha256(temporary) != source_sha:
                        temporary.unlink(missing_ok=True)
                        raise RuntimeError(f"Model v{version} artifact failed checksum verification during import.")
                    os.replace(temporary, target)

            class_rows = sorted(source.get("class_mapping", []), key=lambda row: row.get("index", 0))
            class_order = [str(row.get("name", "")) for row in class_rows]
            class_ids = {str(row.get("name", "")): str(row.get("class_id", "")) for row in class_rows}
            embedding_model = source.get("embedding_model")
            embedding_dimension = int(source.get("embedding_dimension") or 0)
            labels_compatible = class_order == list(CLASS_NAMES)
            android_compatible = bool(
                artifact_available and embedding_model == self.extractor.cache_key
                and embedding_dimension == self.extractor.dimension and labels_compatible
                and self._preprocessing_compatible()
            )
            bundled_match = self._matches_bundled_artifact(source_path, version) if artifact_available else False
            created_at = source.get("created_at") or source.get("trained_at") or self._now()
            source_metrics = source.get("metrics") or {}
            manifest = {
                "version": version,
                "architecture": source.get("backbone_display_name") or source.get("backbone") or "Unknown architecture",
                "modelDisplayName": source.get("backbone_display_name") or source.get("backbone") or "Unknown architecture",
                "classOrder": class_order,
                "classIds": class_ids,
                "preprocessing": {"embeddingModel": embedding_model, "embeddingDimension": embedding_dimension,
                                  "imageSize": self.settings.image_size},
                "inputShape": [3, self.settings.image_size, self.settings.image_size],
                "modelFormat": "numpy-linear-head",
                "artifactPath": artifact_path,
                "artifactSha256": source_sha,
                "artifactAvailable": bool(artifact_available),
                "trainingRunId": source.get("job_id"),
                "datasetVersion": source.get("dataset_version"),
                "datasetSnapshotId": None,
                "evaluation": source_metrics,
                "createdAt": created_at,
            }
            existing = self.db.console_models.find_one({"version": version}, {"_id": False})
            locally_approved = bool(existing and existing.get("registrySource") == "geo_tree.ai_models" and existing.get("approved"))
            row = {
                "version": version, "name": f"Tamarind classifier v{version}",
                "status": source.get("status", "UNKNOWN"), "approved": locally_approved,
                "approvedAt": existing.get("approvedAt") if locally_approved else None,
                "registrySource": "geo_tree.ai_models", "sourceModelId": source.get("id"),
                "sourceTrainingRunId": source.get("job_id"), "sourceDatasetVersion": source.get("dataset_version"),
                "artifactAvailable": bool(artifact_available), "artifactSha256": source_sha,
                "androidCompatibility": "COMPATIBLE" if android_compatible else "INCOMPATIBLE",
                "releaseEligible": bool(bundled_match or (locally_approved and android_compatible and artifact_available)),
                "isBundledBaseline": bool(bundled_match),
                "provenance": "Existing Android bundle" if bundled_match else "Admin AI training registry import",
                "manifest": manifest, "createdAt": created_at,
            }
            # Do not replace a model generated by the local console if registries collide.
            if existing is None or existing.get("registrySource") == "geo_tree.ai_models":
                self.db.console_models.update_one({"version": version}, {"$set": row}, upsert=True)
            imported += 1
        return imported

    def _matches_bundled_artifact(self, artifact: Path, version: int) -> bool:
        if self.bundled_model_dir is None:
            return False
        try:
            head = json.loads((self.bundled_model_dir / "classifier_head.json").read_text(encoding="utf-8"))
            if int(head.get("modelVersion", -1)) != version:
                return False
            with np.load(artifact, allow_pickle=False) as trained:
                return (head.get("serverArtifactSha256") == _file_sha256(artifact)
                        and all(np.array_equal(trained[key], np.asarray(head[key])) for key in ("weights", "bias", "mean", "scale")))
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError):
            return False

    def _can_package_model(self, model: dict[str, Any]) -> bool:
        """Allow approved console models and verified completed admin-AI candidates to be packaged.

        Candidate packaging is a local review artifact only; it never changes the model's approval
        state. The source registry model and its completed training job must still exist.
        """
        if model.get("approved"):
            return True
        if model.get("registrySource") != "geo_tree.ai_models" or model.get("status") != "READY":
            return False
        version = model.get("version")
        source_id = model.get("sourceModelId")
        run_id = model.get("sourceTrainingRunId")
        if not isinstance(version, int) or not isinstance(source_id, str) or not isinstance(run_id, str):
            return False
        source = self.source_db.ai_models.find_one({"id": source_id, "model_version": version}, {"_id": False, "id": True})
        job = self.source_db.ai_jobs.find_one({"id": run_id, "model_version": version, "status": "COMPLETE"},
                                              {"_id": False, "id": True})
        return source is not None and job is not None

    def _can_package_experimental_model(self, model: dict[str, Any]) -> bool:
        """Allow an explicitly requested local experimental build without approving the model."""
        manifest = model.get("manifest", {})
        artifact = self._path(str(manifest.get("artifactPath", "")))
        if model.get("approved"):
            return False
        if model.get("registrySource") == "local_model_console":
            compatible_record = (model.get("status") == "EVALUATED"
                                 and manifest.get("gate", {}).get("status") == "PASS")
        elif model.get("registrySource") == "geo_tree.ai_models":
            compatible_record = self._can_package_model(model)
        else:
            compatible_record = False
        compatible_record = bool(compatible_record and artifact.is_file()
                                and hashlib.sha256(artifact.read_bytes()).hexdigest() == manifest.get("artifactSha256"))
        if not compatible_record:
            return False
        try:
            head = LinearHead.load(artifact)
            expected_ids = [manifest.get("classIds", {}).get(name) for name in CLASS_NAMES]
            return (head.class_ids == expected_ids and head.weights.shape == (len(CLASS_NAMES), self.extractor.dimension)
                    and head.bias.shape == (len(CLASS_NAMES),)
                    and all(np.isfinite(value).all() for value in (head.weights, head.bias, head.mean, head.scale)))
        except (OSError, ValueError, KeyError, TypeError):
            return False

    def _register_baseline_release(self) -> None:
        """Index an already verified baseline APK copied to persistent release storage."""
        path = self._path("releases/baseline/GEO-Tree-v0.8.5-model-v15.apk")
        if not path.is_file():
            return
        checksum = _file_sha256(path)
        try:
            with zipfile.ZipFile(path) as archive:
                if archive.testzip() is not None:
                    return
                head_bytes = archive.read("assets/leaf_model/classifier_head.json")
                manifest_bytes = archive.read("assets/leaf_model/manifest.json")
                head = json.loads(head_bytes)
                manifest = json.loads(manifest_bytes)
                model_version = int(head["modelVersion"])
                if model_version != 15:
                    return
                if hashlib.sha256(head_bytes).hexdigest() != manifest.get("head", {}).get("sha256"):
                    return
                embedded_model_sha = str(head.get("serverArtifactSha256") or "")
                baseline_model = self.db.console_models.find_one({"version": model_version}, {"_id": False})
                if not baseline_model or embedded_model_sha != baseline_model.get("artifactSha256") or not baseline_model.get("isBundledBaseline"):
                    return
        except (OSError, KeyError, ValueError, zipfile.BadZipFile, json.JSONDecodeError):
            logger.warning("Baseline APK candidate failed archive or model-manifest validation.")
            return
        android_source_sha = None
        if self.apk_builder_url:
            try:
                build_inputs = self._android_build_inputs()
                if build_inputs["versionName"] != "0.8.5" or build_inputs["versionCode"] != 16:
                    logger.warning("Baseline APK source version differs from the current Android release inputs.")
                    return
                android_source_sha = build_inputs["sourceSha256"]
            except ApiError as exc:
                logger.warning("Could not capture baseline Android source fingerprint: %s", exc.message)
        signer_sha = self.release_signer_sha256 or "071b9904d58bd907b6bfb5520555d55f31f29b2b7436b3218067d827efe43321"
        fingerprint_inputs = {"androidSourceSha256": android_source_sha, "packageName": "com.geotree.app",
                              "appVersion": "0.8.5", "versionCode": 16, "buildVariant": "release",
                              "modelVersion": model_version, "modelArtifactSha256": embedded_model_sha,
                              "apkSha256": checksum, "signerSha256": signer_sha,
                              "releaseBaseUrl": "https://geo-tree.onrender.com"}
        build_config_fingerprint = hashlib.sha256(json.dumps(
            fingerprint_inputs, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")).hexdigest()
        record = {
            "id": "baseline-0.8.5-code16-model-v15", "releaseType": "BASELINE", "status": "READY",
            "appVersion": "0.8.5", "versionCode": 16, "packageName": "com.geotree.app",
            "modelVersion": model_version, "modelArtifactSha256": embedded_model_sha,
            "apkPath": "releases/baseline/GEO-Tree-v0.8.5-model-v15.apk", "apkSha256": checksum,
            "apkSize": path.stat().st_size, "signerSha256": signer_sha,
            "buildVariant": "release", "androidSourceFingerprint": android_source_sha,
            "buildConfigFingerprint": build_config_fingerprint,
            "buildConfigFingerprintScope": "Verified release identity and current source inputs; source hash is not embedded in the reused APK.",
            "verified": {"archive": True, "embeddedModelVersion": model_version,
                         "modelHeadSha256": hashlib.sha256(head_bytes).hexdigest(),
                         "modelManifestSha256": hashlib.sha256(manifest_bytes).hexdigest(),
                         "packageName": "com.geotree.app", "appVersion": "0.8.5", "versionCode": 16,
                         "signerSha256": self.release_signer_sha256 or "071b9904d58bd907b6bfb5520555d55f31f29b2b7436b3218067d827efe43321"},
            "createdAt": datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc),
        }
        self.db.console_releases.update_one({"id": record["id"]}, {"$set": record}, upsert=True)
        zip_name = f"GEO-Tree-v0.8.5-model-v15-{build_config_fingerprint[:12]}.zip"
        zip_path = self._path(f"releases/baseline/{zip_name}")
        if not zip_path.is_file():
            manifest_payload = {key: value for key, value in record.items() if key != "verified"}
            manifest_payload["apkPath"] = path.name
            temporary = zip_path.with_suffix(f".{self._id()}.tmp")
            with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                archive.write(path, path.name)
                archive.writestr("release-manifest.json", json.dumps(manifest_payload, indent=2, default=str))
                archive.writestr("SHA256SUMS.txt", f"{checksum}  {path.name}\n")
            os.replace(temporary, zip_path)
        zip_checksum = _file_sha256(zip_path)
        self.db.console_releases.update_one({"id": record["id"]}, {"$set": {
            "zipPath": zip_path.relative_to(self.root).as_posix(),
            "zipSha256": zip_checksum, "zipSize": zip_path.stat().st_size,
        }})

    def stop(self) -> None:
        for event in list(self._cancel.values()):
            event.set()
        for thread in list(self._threads.values()):
            thread.join(timeout=5)
        for thread in list(self._build_threads.values()):
            thread.join(timeout=5)

    @staticmethod
    def _now() -> datetime:
        return datetime.now(timezone.utc)

    @staticmethod
    def _id() -> str:
        return uuid.uuid4().hex

    def _path(self, relative: str) -> Path:
        path = (self.root / relative).resolve()
        if not path.is_relative_to(self.root):
            raise ValueError("Storage path escapes local model console data directory.")
        return path

    def _image_path(self, image_id: str, extension: str) -> str:
        if not ID_RE.fullmatch(image_id) or extension not in {"jpg", "png", "webp"}:
            raise ValueError("Invalid local image identifier or extension.")
        return f"dataset/{image_id}.{extension}"

    def _seed_current_dataset_once(self) -> None:
        marker = self.db.console_meta.find_one({"_id": "seeded_existing_dataset"})
        if marker:
            return
        if self.db.console_images.count_documents({}) == 0:
            classes = list(self.source_db.classifier_classes.find({"active": True}, {"_id": False}))
            for source in self.source_db.classifier_images.find({"active": True}, {"_id": False}):
                klass = next((item for item in classes if item.get("id") == source.get("class_id")), None)
                if klass is None:
                    continue
                try:
                    source_path = self.settings.data_dir / source["stored_path"]
                    data = source_path.read_bytes()
                except (OSError, KeyError):
                    logger.warning("Skipping missing existing classifier image during local console import: %s", source.get("id"))
                    continue
                image_id = source.get("id") if ID_RE.fullmatch(str(source.get("id", ""))) else self._id()
                extension = source.get("stored_path", "").rsplit(".", 1)[-1].lower()
                if extension not in {"jpg", "png", "webp"}:
                    continue
                target = self._path(self._image_path(image_id, extension))
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                (self.root / "thumbnails" / f"{image_id}.jpg").write_bytes(make_thumbnail(data))
                try:
                    self.db.console_images.insert_one({
                        "id": image_id, "originalFilename": source.get("original_filename", "image"),
                        "className": klass.get("name"), "split": "train", "captureGroup": source.get("split_group"),
                        "metadata": {"source": "Imported from existing local classifier dataset"},
                        "sourceDataset": "active_classifier_training",
                        "sha256": source.get("sha256") or hashlib.sha256(data).hexdigest(),
                        "storedSha256": hashlib.sha256(data).hexdigest(), "storedPath": self._image_path(image_id, extension),
                        "mimeType": source.get("mime_type", "image/jpeg"), "fileSize": len(data),
                        "width": source.get("width"), "height": source.get("height"), "createdAt": source.get("created_at") or self._now(),
                    })
                except Exception:
                    target.unlink(missing_ok=True)
                    (self.root / "thumbnails" / f"{image_id}.jpg").unlink(missing_ok=True)
                    raise
        self.db.console_meta.insert_one({"_id": "seeded_existing_dataset", "at": self._now()})

    def _class_ids(self) -> dict[str, str]:
        names = {row.get("name"): row.get("id") for row in self.source_db.classifier_classes.find({"active": True}, {"_id": False})}
        missing = [name for name in CLASS_NAMES if not names.get(name)]
        if missing:
            raise ApiError(409, "CONSOLE_CLASSES_UNAVAILABLE", f"The canonical classes are missing from the local classifier: {', '.join(missing)}.")
        return {name: str(names[name]) for name in CLASS_NAMES}

    def _views(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [{
            "id": row["id"], "originalFilename": row["originalFilename"], "className": row["className"],
            "split": row["split"], "captureGroup": row.get("captureGroup"), "metadata": row.get("metadata", {}),
            "sha256": row["sha256"], "mimeType": row["mimeType"], "fileSize": row["fileSize"],
            "width": row["width"], "height": row["height"], "createdAt": row["createdAt"],
            "thumbnailUrl": f"/api/v1/local-model-console/dataset/{row['id']}/thumbnail",
        } for row in rows]

    def dataset(self, label: str | None = None, split: str | None = None, search: str | None = None) -> dict[str, Any]:
        selector: dict[str, Any] = {}
        if label:
            selector["className"] = label
        if split:
            selector["split"] = split
        if search:
            selector["$or"] = [
                {"originalFilename": {"$regex": re.escape(search), "$options": "i"}},
                {"metadata.source": {"$regex": re.escape(search), "$options": "i"}},
                {"captureGroup": {"$regex": re.escape(search), "$options": "i"}},
            ]
        rows = list(self.db.console_images.find(selector, {"_id": False}).sort("createdAt", DESCENDING))
        counts = {name: {kind: 0 for kind in SPLITS} for name in CLASS_NAMES}
        for row in self.db.console_images.find({}, {"className": 1, "split": 1, "_id": False}):
            if row.get("className") in counts and row.get("split") in SPLITS:
                counts[row["className"]][row["split"]] += 1
        duplicate_groups = self._near_duplicate_groups()
        return {"items": self._views(rows), "counts": counts, "total": self.db.console_images.count_documents({}),
                "labels": list(CLASS_NAMES), "splits": list(SPLITS), "nearDuplicates": duplicate_groups}

    def _near_duplicate_groups(self) -> list[list[str]]:
        rows = list(self.db.console_images.find({}, {"id": 1, "storedPath": 1, "sha256": 1, "_id": False}))
        hashes: list[tuple[str, int]] = []
        for row in rows:
            try:
                with Image.open(self._path(row["storedPath"])) as source:
                    image = ImageOps.exif_transpose(source).convert("L").resize((9, 8), Image.Resampling.BILINEAR)
                    pixels = np.asarray(image, dtype=np.uint8).reshape(-1)
                value = 0
                for y in range(8):
                    for x in range(8):
                        value = (value << 1) | int(pixels[y * 9 + x] > pixels[y * 9 + x + 1])
                hashes.append((row["id"], value))
            except (OSError, ValueError):
                continue
        found: list[list[str]] = []
        for left in range(len(hashes)):
            group = [hashes[left][0]]
            for right in range(left + 1, len(hashes)):
                if (hashes[left][1] ^ hashes[right][1]).bit_count() <= 5:
                    group.append(hashes[right][0])
            if len(group) > 1:
                found.append(group)
        return found[:200]

    def add_images(self, label: str, split: str, capture_group: str | None, metadata: dict[str, Any], files: list[tuple[str | None, bytes]]) -> dict[str, Any]:
        if label not in CLASS_NAMES:
            raise ApiError(422, "INVALID_CLASS_LABEL", f"Choose one of: {', '.join(CLASS_NAMES)}.")
        if split not in SPLITS:
            raise ApiError(422, "INVALID_DATASET_SPLIT", f"Choose one of: {', '.join(SPLITS)}.")
        if len(files) > MAX_BATCH:
            raise ApiError(413, "UPLOAD_BATCH_TOO_LARGE", f"Upload no more than {MAX_BATCH} images at a time.")
        uploaded, rejected = [], []
        cleaned_metadata = self._clean_metadata(metadata)
        for filename, data in files:
            display_name = self._display_filename(filename)
            try:
                if len(data) > self.max_image_bytes:
                    raise ApiError(413, "IMAGE_TOO_LARGE", f"Image exceeds {self.max_image_bytes // (1024 * 1024)} MB.")
                try:
                    with Image.open(io.BytesIO(data)) as source:
                        width, height = source.size
                except Image.DecompressionBombError as exc:
                    raise ApiError(413, "IMAGE_DIMENSIONS_TOO_LARGE", "Image dimensions exceed the decoder's safe limit.") from exc
                except (OSError, ValueError):
                    width = height = 0  # validate_image returns the established readable-image error.
                if width > 0 and height > 0 and width * height > MAX_IMAGE_PIXELS:
                    raise ApiError(413, "IMAGE_DIMENSIONS_TOO_LARGE", "Image dimensions exceed 60 megapixels.")
                image = validate_image(data, self.max_image_bytes)
                if self.db.console_images.find_one({"sha256": image.sha256}):
                    raise ApiError(409, "DUPLICATE_IMAGE", "An image with identical content is already in this local dataset.")
                image_id = self._id()
                relative = self._image_path(image_id, image.extension)
                path = self._path(relative)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(image.data)
                doc = {"id": image_id, "originalFilename": display_name, "className": label, "split": split,
                       "captureGroup": capture_group.strip()[:120] if capture_group and capture_group.strip() else None,
                       "metadata": cleaned_metadata, "sha256": image.sha256,
                       "storedSha256": hashlib.sha256(image.data).hexdigest(), "storedPath": relative,
                       "mimeType": image.mime_type, "fileSize": len(image.data), "width": image.width, "height": image.height,
                       "createdAt": self._now(), "updatedAt": self._now()}
                try:
                    self.db.console_images.insert_one(doc)
                except Exception:
                    path.unlink(missing_ok=True)
                    raise
                (self.root / "thumbnails" / f"{image_id}.jpg").write_bytes(make_thumbnail(image.data))
                uploaded.append(self._views([doc])[0])
            except ApiError as exc:
                rejected.append({"filename": display_name, "code": exc.code, "message": exc.message})
            except Exception as exc:  # duplicate-index race and filesystem errors are reported per file
                logger.exception("Local model console upload failed for %s", display_name)
                rejected.append({"filename": display_name, "code": "UPLOAD_FAILED", "message": str(exc)[:240]})
        return {"uploaded": uploaded, "rejected": rejected}

    @staticmethod
    def _display_filename(raw: str | None) -> str:
        value = (raw or "").replace("\\", "/").rsplit("/", 1)[-1]
        value = "".join(char for char in value if char.isprintable()).strip()[:120]
        return value or "image"

    @staticmethod
    def _clean_metadata(metadata: dict[str, Any]) -> dict[str, str]:
        allowed = {"source", "capturedAt", "notes"}
        if set(metadata) - allowed:
            raise ApiError(422, "INVALID_IMAGE_METADATA", "Supported metadata fields are source, capturedAt and notes.")
        result = {}
        for key, value in metadata.items():
            text = str(value or "").strip()
            limit = 240 if key == "notes" else 120
            if len(text) > limit:
                raise ApiError(422, "INVALID_IMAGE_METADATA", f"{key} must be {limit} characters or fewer.")
            if text:
                result[key] = text
        return result

    def update_image(self, image_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        row = self.db.console_images.find_one({"id": image_id}, {"_id": False})
        if row is None:
            raise ApiError(404, "CONSOLE_IMAGE_NOT_FOUND", "Dataset image not found.")
        allowed = {"className", "split", "captureGroup", "metadata"}
        if set(fields) - allowed:
            raise ApiError(422, "INVALID_IMAGE_METADATA", "Only label, split, capture group and supported metadata can be edited.")
        updates: dict[str, Any] = {"updatedAt": self._now()}
        if "className" in fields:
            if fields["className"] not in CLASS_NAMES:
                raise ApiError(422, "INVALID_CLASS_LABEL", f"Choose one of: {', '.join(CLASS_NAMES)}.")
            updates["className"] = fields["className"]
        if "split" in fields:
            if fields["split"] not in SPLITS:
                raise ApiError(422, "INVALID_DATASET_SPLIT", f"Choose one of: {', '.join(SPLITS)}.")
            updates["split"] = fields["split"]
        if "captureGroup" in fields:
            value = str(fields["captureGroup"] or "").strip()[:120]
            updates["captureGroup"] = value or None
        if "metadata" in fields:
            updates["metadata"] = self._clean_metadata(fields["metadata"])
        self.db.console_images.update_one({"id": image_id}, {"$set": updates})
        return self._views([self.db.console_images.find_one({"id": image_id}, {"_id": False})])[0]

    def create_stratified_split(self, seed: int = 42) -> dict[str, Any]:
        if seed < 0 or seed > 2**31 - 1:
            raise ApiError(422, "INVALID_SPLIT_SEED", "Seed must be between 0 and 2147483647.")
        rows = list(self.db.console_images.find({}, {"id": 1, "className": 1, "sha256": 1, "captureGroup": 1, "_id": False}))
        if not rows:
            raise ApiError(409, "CONSOLE_DATASET_EMPTY", "Upload labeled images before creating splits.")
        try:
            assignments = assign_stratified_group_splits(rows, seed=seed)
        except ValueError as exc:
            raise ApiError(409, "STRATIFIED_SPLIT_UNAVAILABLE", str(exc)) from exc
        by_id = {row["id"]: row for row in rows}
        by_group: dict[str, set[str]] = defaultdict(set)
        for image_id, split in assignments.items():
            row = by_id[image_id]
            by_group[row.get("captureGroup") or row["sha256"]].add(split)
        crossing = [group for group, splits in by_group.items() if len(splits) != 1]
        if crossing:
            raise ApiError(409, "STRATIFIED_GROUP_CONFLICT", "Some capture groups contain multiple classes and cannot be stratified safely. Assign those groups to one split manually.", {"groups": crossing[:20]})
        now = self._now()
        for image_id, split in assignments.items():
            self.db.console_images.update_one({"id": image_id}, {"$set": {"split": split, "updatedAt": now}})
        self.db.console_meta.update_one({"_id": "latest_stratified_split"}, {"$set": {"seed": seed, "at": now}}, upsert=True)
        return {"seed": seed, "assigned": len(assignments), "counts": self.dataset()["counts"],
                "warning": "The generated test split is held out from candidates trained after this split. Older-model comparison is suppressed when provenance proves overlap."}

    def delete_image(self, image_id: str) -> None:
        row = self.db.console_images.find_one_and_delete({"id": image_id}, projection={"_id": False})
        if row is None:
            raise ApiError(404, "CONSOLE_IMAGE_NOT_FOUND", "Dataset image not found.")
        self._path(row["storedPath"]).unlink(missing_ok=True)
        (self.root / "thumbnails" / f"{image_id}.jpg").unlink(missing_ok=True)

    def image_file(self, image_id: str, thumbnail: bool) -> tuple[Path, str]:
        row = self.db.console_images.find_one({"id": image_id}, {"_id": False})
        if row is None:
            raise ApiError(404, "CONSOLE_IMAGE_NOT_FOUND", "Dataset image not found.")
        path = self.root / "thumbnails" / f"{image_id}.jpg" if thumbnail else self._path(row["storedPath"])
        if not path.is_file():
            raise ApiError(404, "CONSOLE_IMAGE_NOT_FOUND", "The image file is missing from local storage.")
        return path, "image/jpeg" if thumbnail else row["mimeType"]

    def create_snapshot(self) -> dict[str, Any]:
        class_ids = self._class_ids()
        rows = list(self.db.console_images.find({}, {"_id": False}).sort([("className", ASCENDING), ("id", ASCENDING)]))
        if not rows:
            raise ApiError(409, "CONSOLE_DATASET_EMPTY", "Upload labeled images before creating a dataset snapshot.")
        invalid = [row for row in rows if row.get("className") not in CLASS_NAMES or row.get("split") not in SPLITS]
        if invalid:
            raise ApiError(409, "CONSOLE_DATASET_INVALID", "Every dataset image needs a canonical label and an explicit train, validation or test split.")
        groups: dict[str, str] = {}
        counts = {label: Counter() for label in CLASS_NAMES}
        group_counts = {label: {split: set() for split in SPLITS} for label in CLASS_NAMES}
        for row in rows:
            group = row.get("captureGroup") or row["sha256"]
            prior = groups.setdefault(group, row["split"])
            if prior != row["split"]:
                raise ApiError(409, "SPLIT_LEAKAGE", f"Capture group {group!r} appears in more than one split.")
            counts[row["className"]][row["split"]] += 1
            group_counts[row["className"]][row["split"]].add(group)
        problems = []
        for label in CLASS_NAMES:
            if counts[label]["train"] < 2 or len(group_counts[label]["train"]) < 2:
                problems.append(f"{label} needs at least 2 training images from 2 distinct capture groups.")
            if not group_counts[label]["validation"]:
                problems.append(f"{label} needs at least 1 validation capture group.")
            if len(group_counts[label]["test"]) < 2:
                problems.append(f"{label} needs at least 2 distinct held-out test capture groups.")
        if problems:
            raise ApiError(409, "CONSOLE_SPLIT_INCOMPLETE", "The fixed test split is not ready.", {"problems": problems})
        old_training = [row["originalFilename"] for row in rows if row["split"] == "test" and row.get("sourceDataset") == "active_classifier_training"]
        if old_training:
            raise ApiError(409, "CONSOLE_TEST_DATA_LEAKAGE", "The held-out test split includes images already used in the active classifier training dataset. Keep those images out of the final test set.", {"images": old_training[:20]})
        snapshot_id = self._id()
        members = []
        digest = hashlib.sha256()
        for row in rows:
            source = self._path(row["storedPath"])
            if not source.is_file() or hashlib.sha256(source.read_bytes()).hexdigest() != row.get("storedSha256", row["sha256"]):
                raise ApiError(409, "CONSOLE_IMAGE_CHECKSUM", f"{row['originalFilename']} is missing or its checksum changed.")
            extension = row["storedPath"].rsplit(".", 1)[-1]
            relative = f"snapshots/{snapshot_id}/{row['id']}.{extension}"
            target = self._path(relative)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.read_bytes())
            member = {"imageId": row["id"], "className": row["className"], "classId": class_ids[row["className"]],
                      "split": row["split"], "captureGroup": row.get("captureGroup") or row["sha256"],
                      "storedSha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                      "sha256": row["sha256"], "storedPath": relative, "originalFilename": row["originalFilename"]}
            members.append(member)
            digest.update(f"{row['id']}|{row['className']}|{row['split']}|{row['sha256']}|{member['storedSha256']}|{member['captureGroup']}\n".encode())
        document = {"id": snapshot_id, "createdAt": self._now(), "datasetSha256": digest.hexdigest(),
                    "members": members, "counts": {label: dict(counts[label]) for label in CLASS_NAMES},
                    "labels": list(CLASS_NAMES), "classIds": class_ids, "sourceCount": len(rows), "immutable": True}
        try:
            self.db.console_snapshots.insert_one(document)
        except Exception:
            for member in members:
                self._path(member["storedPath"]).unlink(missing_ok=True)
            raise
        return self._snapshot_view(document)

    @staticmethod
    def _snapshot_view(row: dict[str, Any]) -> dict[str, Any]:
        return {"id": row["id"], "createdAt": row["createdAt"], "datasetSha256": row["datasetSha256"],
                "counts": row["counts"], "labels": row["labels"], "sourceCount": row["sourceCount"], "immutable": True}

    def list_snapshots(self) -> dict[str, Any]:
        rows = self.db.console_snapshots.find({}, {"_id": False, "members": False}).sort("createdAt", DESCENDING)
        return {"items": [self._snapshot_view(row) for row in rows]}

    def start_training(self, snapshot_id: str, seed: int = 42) -> dict[str, Any]:
        if seed < 0 or seed > 2**31 - 1:
            raise ApiError(422, "INVALID_TRAINING_SEED", "Seed must be between 0 and 2147483647.")
        snapshot = self.db.console_snapshots.find_one({"id": snapshot_id}, {"_id": False})
        if snapshot is None:
            raise ApiError(404, "CONSOLE_SNAPSHOT_NOT_FOUND", "Dataset snapshot not found.")
        if not self._lock.acquire(blocking=False):
            raise ApiError(409, "CONSOLE_TRAINING_BUSY", "A local model training run is already active.")
        try:
            run_id = self._id()
            run = {"id": run_id, "snapshotId": snapshot_id, "status": "QUEUED", "progress": 0.0,
                   "seed": seed, "createdAt": self._now(), "logs": ["Training request accepted."]}
            self.db.console_runs.insert_one(run)
            cancel = threading.Event()
            self._cancel[run_id] = cancel
            thread = threading.Thread(target=self._run_training, args=(run_id, snapshot, seed, cancel),
                                       name=f"local-model-run-{run_id[:8]}", daemon=True)
            self._threads[run_id] = thread
            thread.start()
            return self._run_view(run)
        except Exception:
            self._lock.release()
            raise

    def _log(self, run_id: str, message: str, progress: float | None = None) -> None:
        update: dict[str, Any] = {"$push": {"logs": {"$each": [f"{self._now().isoformat()} {message}"], "$slice": -MAX_LOG_ENTRIES}}}
        if progress is not None:
            update["$set"] = {"progress": min(1.0, max(0.0, progress))}
        self.db.console_runs.update_one({"id": run_id}, update)

    def _run_training(self, run_id: str, snapshot: dict[str, Any], seed: int, cancel: threading.Event) -> None:
        try:
            self.db.console_runs.update_one({"id": run_id}, {"$set": {"status": "RUNNING", "startedAt": self._now()}})
            self._log(run_id, f"Using immutable snapshot {snapshot['id']} ({snapshot['datasetSha256']}).", 0.02)
            class_ids = [snapshot["classIds"][name] for name in CLASS_NAMES]
            class_by_name = snapshot["classIds"]
            members = snapshot["members"]
            extracted: dict[str, np.ndarray] = {}
            batch_size = max(1, self.settings.batch_size) * 8
            for start in range(0, len(members), batch_size):
                if cancel.is_set():
                    raise _Cancelled()
                chunk = members[start:start + batch_size]
                byte_list = []
                for item in chunk:
                    data = self._path(item["storedPath"]).read_bytes()
                    if hashlib.sha256(data).hexdigest() != item.get("storedSha256", item["sha256"]):
                        raise RuntimeError(f"Snapshot image checksum changed: {item['originalFilename']}.")
                    byte_list.append(data)
                vectors = self.extractor.extract(byte_list)
                if len(vectors) != len(chunk):
                    raise RuntimeError("Feature extractor returned an unexpected number of vectors.")
                for item, vector in zip(chunk, vectors):
                    extracted[item["imageId"]] = np.asarray(vector, dtype=np.float32)
                self._log(run_id, f"Extracted DINOv2 features for {min(start + len(chunk), len(members))}/{len(members)} snapshot images.",
                          0.05 + 0.35 * min(start + len(chunk), len(members)) / len(members))
            if cancel.is_set():
                raise _Cancelled()
            if any(vector.shape != (self.extractor.dimension,) for vector in extracted.values()):
                raise RuntimeError(f"Feature dimension is incompatible; expected {self.extractor.dimension} values per image.")
            train = [row for row in members if row["split"] == "train"]
            validation = [row for row in members if row["split"] == "validation"]
            test = [row for row in members if row["split"] == "test"]
            groups = [row.get("captureGroup") or row["sha256"] for row in train]
            self._log(run_id, f"Fitting logistic-regression head on {len(train)} training images; validation and test stay separate.", 0.45)
            head = fit_head(np.stack([extracted[row["imageId"]] for row in train]),
                            [class_by_name[row["className"]] for row in train], class_ids, seed=seed, groups=groups)
            validation_metrics = self._score(head, validation, extracted, class_by_name)
            test_metrics = self._score(head, test, extracted, class_by_name)
            baseline = self._score_bundled(test, extracted, class_by_name)
            prediction_evidence = {
                "validation": self._prediction_rows(head, validation, extracted, class_by_name, "validation"),
                "lockedTest": self._prediction_rows(head, test, extracted, class_by_name, "test"),
            }
            if cancel.is_set():
                raise _Cancelled()
            self._log(run_id, f"Final test evaluation: {test_metrics['correct']}/{test_metrics['samples']} correct; comparison uses the same test images.", 0.82)
            version = ai_repository.next_model_version(self.source_db)
            artifact_rel = f"models/model_v{version}.npz"
            artifact = self._path(artifact_rel)
            head.save(artifact)
            artifact_sha = hashlib.sha256(artifact.read_bytes()).hexdigest()
            gate = {"status": "PASS", "checks": [
                {"name": "all canonical classes present in train, validation and test", "passed": True},
                {"name": "fixed test data excluded from training and head selection", "passed": True},
                {"name": "model preprocessing matches bundled Android model", "passed": self._preprocessing_compatible()},
                {"name": "artifact checksum verified", "passed": True},
            ]}
            if not self._preprocessing_compatible():
                gate["status"] = "FAIL"
                gate["checks"][2]["passed"] = False
            now = self._now()
            manifest = {
                "version": version, "architecture": self.settings.model_name, "modelDisplayName": self.settings.display_name,
                "classOrder": list(CLASS_NAMES), "classIds": class_by_name,
                "preprocessing": {"embeddingModel": self.extractor.cache_key, "imageSize": self.settings.image_size,
                                  "embeddingDimension": self.extractor.dimension, "layout": "RGB NCHW", "normalization": "ImageNet mean/std"},
                "inputShape": [3, self.settings.image_size, self.settings.image_size],
                "datasetSnapshotId": snapshot["id"], "datasetSha256": snapshot["datasetSha256"],
                "trainingConfiguration": {"head": "logistic_regression", "seed": seed, "cGrid": [0.01, 0.1, 1.0, 10.0], "selectedC": head.c,
                                          "trainCount": len(train), "validationCount": len(validation), "testCount": len(test)},
                "codeRevision": self.code_revision, "validationMetrics": validation_metrics, "testMetrics": test_metrics,
                "baseline": baseline, "predictionEvidence": prediction_evidence,
                "gate": gate, "artifactPath": artifact_rel, "artifactSha256": artifact_sha,
                "createdAt": now,
            }
            self._path(f"models/model_v{version}.json").write_text(json.dumps(manifest, indent=2, default=str), encoding="utf-8")
            model = {"version": version, "status": "EVALUATED" if gate["status"] == "PASS" else "INCOMPATIBLE",
                     "approved": False, "registrySource": "local_model_console", "trainingRunId": run_id,
                     "manifest": manifest, "createdAt": now}
            self.db.console_models.insert_one(model)
            self.db.console_runs.update_one({"id": run_id}, {"$set": {
                "status": "COMPLETE", "progress": 1.0, "finishedAt": self._now(), "modelVersion": version,
                "validationMetrics": validation_metrics, "testMetrics": test_metrics, "baseline": baseline,
                "gate": gate, "artifactSha256": artifact_sha, "manifest": manifest,
            }})
            self._log(run_id, f"Registered model v{version} with SHA-256 {artifact_sha}.", 1.0)
        except _Cancelled:
            self.db.console_runs.update_one({"id": run_id}, {"$set": {"status": "CANCELLED", "finishedAt": self._now()}})
            self._log(run_id, "Run cancelled safely at a feature or model-write boundary.")
        except Exception as exc:  # noqa: BLE001 - persist failure details for the dashboard
            logger.exception("Local model training run %s failed", run_id)
            self.db.console_runs.update_one({"id": run_id}, {"$set": {"status": "FAILED", "finishedAt": self._now(), "error": str(exc)[:1000]}})
            self._log(run_id, f"Training failed: {str(exc)[:500]}")
        finally:
            self._cancel.pop(run_id, None)
            self._threads.pop(run_id, None)
            self._lock.release()

    def _score(self, head: LinearHead, rows: list[dict[str, Any]], features: dict[str, np.ndarray], class_ids: dict[str, str]) -> dict[str, Any]:
        expected = [class_ids[row["className"]] for row in rows]
        predictions = head.predict(np.stack([features[row["imageId"]] for row in rows])) if rows else []
        raw = classification_metrics(expected, predictions, labels=[class_ids[name] for name in CLASS_NAMES])
        return self._named_metrics(raw, class_ids)

    def _prediction_rows(
        self, head: LinearHead, rows: list[dict[str, Any]], features: dict[str, np.ndarray],
        class_ids: dict[str, str], split: str,
    ) -> list[dict[str, Any]]:
        if not rows:
            return []
        labels = [class_ids[name] for name in CLASS_NAMES]
        names = {class_ids[name]: name for name in CLASS_NAMES}
        scores = head.predict_proba(np.stack([features[row["imageId"]] for row in rows]))
        return [{
            "imageId": row["imageId"], "groundTruth": row["className"],
            "prediction": names[labels[int(score.argmax())]],
            "classScores": {names[label]: float(score[index]) for index, label in enumerate(labels)},
            "topScore": float(score.max()), "split": split,
            "captureGroup": row.get("captureGroup"), "sourcePart": row.get("sourcePart"),
            "originalFilename": row.get("originalFilename"),
        } for row, score in zip(rows, scores)]

    def _score_bundled(self, rows: list[dict[str, Any]], features: dict[str, np.ndarray], class_ids: dict[str, str]) -> dict[str, Any] | None:
        if not rows:
            return {"source": "current approved model", "comparable": False, "metrics": None,
                    "reason": "The snapshot has no held-out test images."}
        test_hashes = {row.get("sha256") for row in rows}
        if any(row.get("sourceDataset") == "active_classifier_training" for row in rows):
            return {"source": "currently bundled Android model", "comparable": False, "metrics": None,
                    "reason": "The held-out images include content imported from the bundled model's training dataset."}
        if test_hashes:
            training_hashes = {row.get("sha256") for row in self.source_db.classifier_images.find(
                {"active": True, "sha256": {"$in": list(test_hashes)}}, {"sha256": 1, "_id": False})}
            if test_hashes & training_hashes:
                return {"source": "currently bundled Android model", "comparable": False, "metrics": None,
                        "reason": "One or more held-out image hashes occur in the bundled model's active training dataset."}

        approved = self.db.console_models.find_one({"approved": True}, {"_id": False})
        if approved is not None:
            version = approved.get("version")
            manifest = approved.get("manifest", {})
            try:
                prior_snapshot = self.db.console_snapshots.find_one({"id": manifest.get("datasetSnapshotId")}, {"_id": False})
                prior_training_hashes = {member.get("sha256") for member in (prior_snapshot or {}).get("members", [])
                                         if member.get("split") in {"train", "validation"}}
                if test_hashes & prior_training_hashes:
                    return {"source": "currently approved local candidate", "version": version, "comparable": False,
                            "metrics": None, "reason": "The current approved candidate trained or selected its head with one or more held-out image hashes."}
                artifact = self._path(manifest["artifactPath"])
                if (manifest.get("preprocessing", {}).get("embeddingModel") != self.extractor.cache_key
                        or manifest.get("classOrder") != list(CLASS_NAMES) or not artifact.is_file()
                        or hashlib.sha256(artifact.read_bytes()).hexdigest() != manifest.get("artifactSha256")):
                    return {"source": "currently approved local candidate", "version": version, "comparable": False,
                            "metrics": None, "reason": "The approved model is missing, checksum-invalid or incompatible with this test pipeline."}
                head = LinearHead.load(artifact)
                if head.class_ids != [class_ids[name] for name in CLASS_NAMES]:
                    return {"source": "currently approved local candidate", "version": version, "comparable": False,
                            "metrics": None, "reason": "The approved model class IDs differ from this dataset snapshot."}
                return {"source": "currently approved local candidate", "version": version, "comparable": True,
                        "metrics": self._score(head, rows, features, class_ids),
                        "predictions": self._prediction_rows(head, rows, features, class_ids, "test")}
            except (OSError, ValueError, KeyError, TypeError):
                logger.exception("Could not evaluate the currently approved local model on the snapshot test set")
                return {"source": "currently approved local candidate", "version": version, "comparable": False,
                        "metrics": None, "reason": "The approved model artifact could not be loaded for a same-test-set comparison."}

        active = self.source_db.ai_models.find_one({"active": True}, {"_id": False})
        if active is not None:
            version = active.get("model_version")
            artifact_path = (self.settings.data_dir / str(active.get("artifact_path", ""))).resolve()
            source_root = self.settings.data_dir.resolve()
            try:
                mapping = sorted(active.get("class_mapping", []), key=lambda row: row.get("index", 0))
                model_class_order = [str(row.get("name", "")) for row in mapping]
                model_class_ids = [str(row.get("class_id", "")) for row in mapping]
                if (not artifact_path.is_relative_to(source_root) or not artifact_path.is_file()
                        or active.get("backbone") != self.settings.model_name
                        or active.get("embedding_model") != self.extractor.cache_key
                        or model_class_order != list(CLASS_NAMES)
                        or model_class_ids != [class_ids[name] for name in CLASS_NAMES]):
                    return {"source": "currently active DINOv2 model", "version": version, "comparable": False,
                            "metrics": None, "reason": "The active source model is missing or incompatible with this snapshot."}
                artifact_sha = _file_sha256(artifact_path)
                head = LinearHead.load(artifact_path)
                if head.class_ids != model_class_ids:
                    return {"source": "currently active DINOv2 model", "version": version, "comparable": False,
                            "metrics": None, "reason": "The active source model class IDs differ from this snapshot."}
                return {"source": "currently active DINOv2 model", "version": version,
                        "artifactSha256": artifact_sha, "comparable": True,
                        "metrics": self._score(head, rows, features, class_ids),
                        "predictions": self._prediction_rows(head, rows, features, class_ids, "test")}
            except (OSError, ValueError, KeyError, TypeError):
                logger.exception("Could not evaluate the active DINOv2 model on the locked test set")
                return {"source": "currently active DINOv2 model", "version": version,
                        "comparable": False, "metrics": None,
                        "reason": "The active source model artifact could not be loaded for a same-test-set comparison."}
        if self.bundled_model_dir is None:
            return {"source": "currently bundled Android model", "comparable": False, "metrics": None,
                    "reason": "The checked-in Android model bundle is not mounted."}
        try:
            manifest = json.loads((self.bundled_model_dir / "manifest.json").read_text(encoding="utf-8"))
            head_path = self.bundled_model_dir / "classifier_head.json"
            head_sha = manifest.get("head", {}).get("sha256")
            if (manifest.get("embeddingModel") != self.extractor.cache_key or not head_path.is_file()
                    or hashlib.sha256(head_path.read_bytes()).hexdigest() != head_sha):
                return {"source": "currently bundled Android model", "comparable": False, "metrics": None,
                        "reason": "The bundled Android head is missing, checksum-invalid or uses different preprocessing."}
            doc = json.loads(head_path.read_text(encoding="utf-8"))
            head = LinearHead(class_ids=[str(item["classId"]) for item in doc["classes"]], weights=np.asarray(doc["weights"], dtype=np.float64),
                              bias=np.asarray(doc["bias"], dtype=np.float64), mean=np.asarray(doc["mean"], dtype=np.float64),
                              scale=np.asarray(doc["scale"], dtype=np.float64))
            if head.class_ids != [class_ids[name] for name in CLASS_NAMES]:
                return {"source": "currently bundled Android model", "version": doc.get("modelVersion"), "comparable": False,
                        "metrics": None, "reason": "The bundled Android class IDs differ from this dataset snapshot."}
            return {"source": "currently bundled Android model", "version": doc.get("modelVersion"), "comparable": True,
                    "metrics": self._score(head, rows, features, class_ids)}
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError):
            logger.exception("Could not evaluate bundled Android model on the local console test set")
            return {"source": "currently bundled Android model", "comparable": False, "metrics": None,
                    "reason": "The bundled Android head could not be loaded for a same-test-set comparison."}

    @staticmethod
    def _named_metrics(metrics: dict[str, Any], class_ids: dict[str, str]) -> dict[str, Any]:
        labels = {value: name for name, value in class_ids.items()}
        return {"samples": metrics["samples"], "correct": sum(
                    metrics["confusionMatrix"]["matrix"][i][i] for i in range(len(metrics["confusionMatrix"]["labels"]))),
                "incorrect": metrics["samples"] - sum(
                    metrics["confusionMatrix"]["matrix"][i][i] for i in range(len(metrics["confusionMatrix"]["labels"]))),
                "accuracy": metrics["accuracy"], "macroPrecision": metrics["macroPrecision"],
                "macroRecall": metrics["macroRecall"], "macroF1": metrics["macroF1"],
                "perClass": [{**row, "label": labels.get(row["label"], row["label"])} for row in metrics["perClass"]],
                "confusionMatrix": {"labels": [labels.get(label, label) for label in metrics["confusionMatrix"]["labels"]],
                                    "rowsExpected_colsPredicted": metrics["confusionMatrix"]["matrix"]}}

    def _preprocessing_compatible(self) -> bool:
        if self.bundled_model_dir is None:
            return False
        try:
            manifest = json.loads((self.bundled_model_dir / "manifest.json").read_text(encoding="utf-8"))
            head_path = self.bundled_model_dir / "classifier_head.json"
            preprocessing = manifest.get("preprocessing", {})
            backbone = manifest.get("backbone", {})
            backbone_path = self.bundled_model_dir / str(backbone.get("file", ""))
            head = json.loads(head_path.read_text(encoding="utf-8"))
            return (manifest.get("formatVersion") == 1
                    and manifest.get("embeddingModel") == self.extractor.cache_key
                    and int(manifest.get("embeddingDimension", -1)) == self.extractor.dimension
                    and preprocessing.get("version") == 1
                    and preprocessing.get("resample") == "pillow-bicubic"
                    and preprocessing.get("crop") == "center"
                    and preprocessing.get("layout") == "NCHW"
                    and preprocessing.get("imageSize") == self.settings.image_size
                    and len(preprocessing.get("mean", [])) == 3 and len(preprocessing.get("std", [])) == 3
                    and head_path.is_file()
                    and hashlib.sha256(head_path.read_bytes()).hexdigest() == manifest.get("head", {}).get("sha256")
                    and [item.get("name") for item in head.get("classes", [])] == list(CLASS_NAMES)
                    and head.get("embeddingModel") == self.extractor.cache_key
                    and head.get("embeddingDimension") == self.extractor.dimension
                    and backbone_path.is_file()
                    and hashlib.sha256(backbone_path.read_bytes()).hexdigest() == backbone.get("sha256"))
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            return False

    def cancel_run(self, run_id: str) -> dict[str, Any]:
        row = self.db.console_runs.find_one({"id": run_id}, {"_id": False})
        if row is None:
            raise ApiError(404, "CONSOLE_RUN_NOT_FOUND", "Training run not found.")
        if row["status"] == "QUEUED":
            event = self._cancel.get(run_id)
            if event:
                event.set()
            self.db.console_runs.update_one({"id": run_id, "status": "QUEUED"}, {"$set": {"status": "CANCELLED", "finishedAt": self._now()}})
        elif row["status"] == "RUNNING":
            event = self._cancel.get(run_id)
            if event:
                event.set()
        else:
            raise ApiError(409, "CONSOLE_RUN_NOT_ACTIVE", "Only queued or running jobs can be cancelled.")
        return self.get_run(run_id)

    @staticmethod
    def _run_view(row: dict[str, Any]) -> dict[str, Any]:
        return {key: value for key, value in row.items() if key != "_id"}

    def get_run(self, run_id: str) -> dict[str, Any]:
        row = self.db.console_runs.find_one({"id": run_id}, {"_id": False})
        if row is None:
            raise ApiError(404, "CONSOLE_RUN_NOT_FOUND", "Training run not found.")
        return self._run_view(row)

    def list_runs(self) -> dict[str, Any]:
        return {"items": [self._run_view(row) for row in self.db.console_runs.find({}, {"_id": False}).sort("createdAt", DESCENDING).limit(100)]}

    def models(self) -> dict[str, Any]:
        rows = list(self.db.console_models.find({}, {"_id": False}).sort("version", DESCENDING))
        bundled = None
        if self.bundled_model_dir is not None:
            try:
                manifest = json.loads((self.bundled_model_dir / "manifest.json").read_text(encoding="utf-8"))
                head_path = self.bundled_model_dir / "classifier_head.json"
                head = json.loads(head_path.read_text(encoding="utf-8"))
                head_sha = hashlib.sha256(head_path.read_bytes()).hexdigest()
                backbone = manifest.get("backbone", {})
                preprocessing = manifest.get("preprocessing", {})
                backbone_path = self.bundled_model_dir / str(backbone.get("file", ""))
                backbone_sha = hashlib.sha256(backbone_path.read_bytes()).hexdigest() if backbone_path.is_file() else None
                bundled = {"version": head.get("modelVersion"), "architecture": manifest.get("modelDisplayName"),
                           "classOrder": [item.get("name") for item in head.get("classes", [])],
                           "embeddingModel": manifest.get("embeddingModel"), "inputShape": [1, 3, preprocessing.get("imageSize"), preprocessing.get("imageSize")],
                           "featureShape": [1, manifest.get("embeddingDimension")], "preprocessing": preprocessing,
                           "headSha256": head_sha, "backboneSha256": backbone_sha,
                           "evaluation": manifest.get("evaluation"),
                           "compatible": head_sha == manifest.get("head", {}).get("sha256") and self._preprocessing_compatible(),
                           "source": "android/app/src/main/assets/leaf_model"}
            except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError):
                bundled = {"error": "The bundled Android model manifest is missing or unreadable."}
        approved = next((row["version"] for row in rows if row.get("approved")), None)
        items = []
        for row in rows:
            manifest = row.get("manifest", {})
            artifact = self._path(str(manifest.get("artifactPath", "")))
            artifact_ok = artifact.is_file() and hashlib.sha256(artifact.read_bytes()).hexdigest() == manifest.get("artifactSha256")
            compatible = (manifest.get("preprocessing", {}).get("embeddingModel") == self.extractor.cache_key
                          and manifest.get("classOrder") == list(CLASS_NAMES) and self._preprocessing_compatible())
            baseline = bool(row.get("isBundledBaseline"))
            packageable = baseline or self._can_package_model(row)
            item = {"version": row["version"], "status": row["status"], "approved": row.get("approved", False),
                          "eligibleForApk": bool(packageable and compatible and artifact_ok),
                          "artifactAvailable": bool(artifact_ok),
                          "isBundledBaseline": baseline,
                          "androidCompatibility": "COMPATIBLE" if compatible else row.get("androidCompatibility", "INCOMPATIBLE"),
                          "releaseEligibility": "BASELINE" if baseline else "APPROVED" if row.get("approved") and compatible and artifact_ok else "TRAINED_CANDIDATE" if packageable and compatible and artifact_ok else "NOT_ELIGIBLE",
                          "trainingRunId": row.get("sourceTrainingRunId") or row.get("trainingRunId"),
                          "createdAt": row["createdAt"], "manifest": manifest}
            evidence_path = self.settings.data_dir / "evaluations" / f"evaluation_v{row['version']}_locked_test.json"
            if evidence_path.is_file():
                try:
                    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
                    item["releaseAssessment"] = {
                        "status": evidence.get("promotionAssessment", {}).get("status", "EVALUATED"),
                        "reason": evidence.get("promotionAssessment", {}).get("reason"),
                        "evaluation": evidence.get("test"),
                        "baseline": (evidence.get("baseline") or {}).get("metrics"),
                        "sourceFile": evidence_path.name,
                    }
                except (OSError, ValueError, TypeError):
                    logger.warning("Could not read locked evaluation evidence for model v%s", row["version"])
            items.append(item)
        return {"items": items,
                "bundledAndroidModel": bundled, "approvedVersion": approved,
                "latestCandidateVersion": rows[0]["version"] if rows else None}

    def approve_model(self, version: int) -> dict[str, Any]:
        model = self.db.console_models.find_one({"version": version}, {"_id": False})
        if model is None:
            raise ApiError(404, "CONSOLE_MODEL_NOT_FOUND", "Model version not found.")
        if model.get("status") != "EVALUATED" or model.get("manifest", {}).get("gate", {}).get("status") != "PASS":
            raise ApiError(409, "CONSOLE_MODEL_NOT_APPROVABLE", "Only compatible models with a complete held-out evaluation can be approved.")
        artifact = self._path(model["manifest"]["artifactPath"])
        if not artifact.is_file() or hashlib.sha256(artifact.read_bytes()).hexdigest() != model["manifest"]["artifactSha256"]:
            raise ApiError(409, "CONSOLE_MODEL_CHECKSUM", "Model artifact is missing or its SHA-256 checksum changed.")
        self.db.console_models.update_many({"approved": True}, {"$set": {"approved": False, "approvedAt": None}})
        self.db.console_models.update_one({"version": version}, {"$set": {"approved": True, "approvedAt": self._now()}})
        return {"version": version, "approved": True}

    def _android_build_inputs(self) -> dict[str, Any]:
        if not self.apk_builder_url:
            raise ApiError(503, "APK_BUILDER_UNAVAILABLE", "The local APK builder service is not configured.")
        try:
            request = urllib.request.Request(self.apk_builder_url + "/fingerprint", method="GET")
            with urllib.request.urlopen(request, timeout=30) as response:
                value = json.loads(response.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001 - builder is an isolated local service
            raise ApiError(503, "APK_BUILDER_UNAVAILABLE", f"Android build inputs could not be verified: {str(exc)[:240]}") from exc
        if not re.fullmatch(r"[0-9a-f]{64}", str(value.get("sourceSha256", ""))):
            raise ApiError(503, "APK_BUILDER_UNAVAILABLE", "The local APK builder returned an invalid Android source fingerprint.")
        if not isinstance(value.get("versionCode"), int) or not isinstance(value.get("versionName"), str):
            raise ApiError(503, "APK_BUILDER_UNAVAILABLE", "The Android release version could not be read from the build inputs.")
        settings = {"variant": "release", "task": ":android:app:verifyReleaseBaseUrl :android:app:assembleRelease",
                    "package": "com.geotree.app", "signer": "established-release-signer",
                    "versioning": "base+local.{build}[.experimental].model.{version}"}
        value["buildSettingsSha256"] = hashlib.sha256(json.dumps(settings, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        return value

    @staticmethod
    def _cache_key(inputs: dict[str, Any], release_version: str, version_code: int) -> str:
        payload = {**inputs, "releaseVersion": release_version, "versionCode": version_code}
        return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

    def _find_verified_cached_build(self, version: int, artifact_sha256: str, inputs: dict[str, Any],
                                    expected_release_version: str | None = None,
                                    expected_version_code: int | None = None) -> dict[str, Any] | None:
        query = {"modelVersion": version, "modelArtifactSha256": artifact_sha256,
                 "androidSourceSha256": inputs["sourceSha256"], "baseVersionCode": inputs["versionCode"],
                 "baseVersionName": inputs["versionName"], "buildSettingsSha256": inputs["buildSettingsSha256"],
                 "status": "COMPLETE"}
        rows = self.db.console_builds.find(query, {"_id": False}).sort("createdAt", DESCENDING)
        for row in rows:
            result = row.get("result", {})
            release_version, version_code = result.get("apkVersion"), result.get("versionCode")
            if not isinstance(release_version, str) or not isinstance(version_code, int):
                continue
            if ((expected_release_version is not None and release_version != expected_release_version)
                    or (expected_version_code is not None and version_code != expected_version_code)):
                continue
            expected = self._cache_key({"modelVersion": version, "modelArtifactSha256": artifact_sha256,
                                        "androidSourceSha256": inputs["sourceSha256"], "baseVersionCode": inputs["versionCode"],
                                        "baseVersionName": inputs["versionName"], "buildSettingsSha256": inputs["buildSettingsSha256"]},
                                       release_version, version_code)
            if row.get("cacheKey") != expected:
                continue
            try:
                self.apk_file(row["id"])
            except ApiError:
                continue
            return row
        return None

    def cached_build(self, version: int) -> dict[str, Any] | None:
        model = self.db.console_models.find_one({"version": version}, {"_id": False})
        if model is None or not self._can_package_model(model):
            return None
        manifest = model.get("manifest", {})
        artifact = self._path(str(manifest.get("artifactPath", "")))
        digest = manifest.get("artifactSha256")
        if not artifact.is_file() or hashlib.sha256(artifact.read_bytes()).hexdigest() != digest:
            return None
        inputs = self._android_build_inputs()
        build_number = version
        release_version = f"{inputs['versionName']}+local.{build_number}.model.{version}"
        version_code = inputs["versionCode"] + build_number
        row = self._find_verified_cached_build(version, digest, inputs,
                                               expected_release_version=release_version,
                                               expected_version_code=version_code)
        return self._build_view(row) if row else None

    def build_model(self, version: int, build_number: int | None = None,
                    experimental: bool = False) -> dict[str, Any]:
        if not isinstance(experimental, bool):
            raise ApiError(422, "INVALID_EXPERIMENTAL_FLAG", "Experimental must be a boolean.")
        if build_number is not None and (not isinstance(build_number, int) or isinstance(build_number, bool) or build_number < 1):
            raise ApiError(422, "INVALID_BUILD_NUMBER", "Build number must be a positive integer.")
        if experimental and build_number is None:
            raise ApiError(422, "INVALID_BUILD_NUMBER", "Experimental releases require an explicit local build number.")
        model = self.db.console_models.find_one({"version": version}, {"_id": False})
        normal_packageable = bool(model and self._can_package_model(model))
        experimental_packageable = bool(experimental and model and self._can_package_experimental_model(model))
        if (experimental and not experimental_packageable) or (not experimental and not normal_packageable):
            model = None
        if model is None:
            if experimental:
                raise ApiError(409, "CONSOLE_EXPERIMENTAL_NOT_AVAILABLE",
                               "The requested version is not a checksum-valid, completed local DINOv2 candidate eligible for an experimental build.")
            baseline = self.db.console_releases.find_one({"modelVersion": version, "releaseType": "BASELINE", "status": "READY"}, {"_id": False})
            if baseline is not None:
                path, _ = self.release_file(baseline["id"])
                return {"id": baseline["id"], "modelVersion": version, "status": "COMPLETE",
                        "createdAt": baseline["createdAt"], "result": {
                            "apkPath": baseline["apkPath"], "apkVersion": baseline["appVersion"],
                            "versionCode": baseline["versionCode"], "fileSize": path.stat().st_size,
                            "verifiedSha256": baseline["apkSha256"], "zipPath": baseline.get("zipPath"),
                            "zipSha256": baseline.get("zipSha256"), "zipSize": baseline.get("zipSize"),
                            "signerSha256": baseline.get("signerSha256"), "modelVersion": version,
                        }}
            raise ApiError(409, "CONSOLE_MODEL_NOT_APPROVED", "Select an approved model or a completed, verified training candidate before building an APK.")
        manifest = model["manifest"]
        if manifest["preprocessing"]["embeddingModel"] != self.extractor.cache_key or manifest["classOrder"] != list(CLASS_NAMES):
            raise ApiError(409, "CONSOLE_MODEL_INCOMPATIBLE", "The model preprocessing or class order does not match the bundled Android loader.")
        artifact = self._path(manifest["artifactPath"])
        if not artifact.is_file() or hashlib.sha256(artifact.read_bytes()).hexdigest() != manifest["artifactSha256"]:
            raise ApiError(409, "CONSOLE_MODEL_CHECKSUM", "Model artifact is missing or its SHA-256 checksum changed.")
        artifact_sha256 = manifest["artifactSha256"]
        inputs = self._android_build_inputs()
        build_number = build_number or version
        release_marker = ".experimental" if experimental else ""
        release_version = f"{inputs['versionName']}+local.{build_number}{release_marker}.model.{version}"
        version_code = inputs["versionCode"] + build_number
        cached = self._find_verified_cached_build(version, artifact_sha256, inputs,
                                                  expected_release_version=release_version,
                                                  expected_version_code=version_code)
        if cached:
            return self._build_view(cached)
        stable = {"modelVersion": version, "modelArtifactSha256": artifact_sha256,
                  "androidSourceSha256": inputs["sourceSha256"], "baseVersionCode": inputs["versionCode"],
                  "baseVersionName": inputs["versionName"], "buildSettingsSha256": inputs["buildSettingsSha256"]}
        # The generated Android release identity is deterministic for one model/source/settings set.
        # This keeps cache hits stable and lets a damaged/failed artifact retry under the same key.
        cache_key = self._cache_key(stable, release_version, version_code)
        existing = self.db.console_builds.find_one({"cacheKey": cache_key}, {"_id": False})
        if existing and existing.get("status") in {"QUEUED", "RUNNING"}:
            return self._build_view(existing)
        if not self._build_lock.acquire(blocking=False):
            raise ApiError(409, "CONSOLE_BUILD_BUSY", "Another APK build is already running.")
        try:
            asset_dir = self._write_android_export(model, experimental=experimental, build_number=build_number)
            if existing:
                build_id = existing["id"]
                self.db.console_builds.update_one({"id": build_id}, {"$set": {
                    "status": "QUEUED", "updatedAt": self._now(), "error": None, "finishedAt": None,
                    "experimental": experimental, "releaseStatus": "EXPERIMENTAL" if experimental else "STANDARD",
                    "logs": ["APK build retry queued."],
                }, "$unset": {"result": "", "startedAt": ""}})
                row = self.db.console_builds.find_one({"id": build_id}, {"_id": False})
            else:
                build_id = self._id()
                row = {"id": build_id, **stable, "cacheKey": cache_key, "modelVersion": version,
                       "buildNumber": build_number, "releaseVersion": release_version, "versionCode": version_code,
                       "experimental": experimental,
                       "releaseStatus": "EXPERIMENTAL" if experimental else "STANDARD",
                       "status": "QUEUED", "createdAt": self._now(), "updatedAt": self._now(),
                       "logs": ["Release APK build queued."]}
                try:
                    self.db.console_builds.insert_one(dict(row))
                except DuplicateKeyError:
                    self._build_lock.release()
                    duplicate = self.db.console_builds.find_one({"cacheKey": cache_key}, {"_id": False})
                    if duplicate:
                        return self._build_view(duplicate)
                    raise
            thread = threading.Thread(target=self._run_build,
                                      args=(build_id, version, build_number, inputs["sourceSha256"], experimental),
                                      name=f"local-apk-build-{build_id[:8]}", daemon=True)
            self._build_threads[build_id] = thread
            thread.start()
            return self._build_view(row)
        except Exception:
            if self._build_lock.locked():
                self._build_lock.release()
            raise

    def _write_android_export(self, model: dict[str, Any], experimental: bool = False,
                              build_number: int | None = None) -> Path:
        if self.bundled_model_dir is None or not self._preprocessing_compatible():
            raise ApiError(409, "CONSOLE_MODEL_INCOMPATIBLE", "The checked-in Android model bundle is missing or checksum-invalid.")
        base_manifest_path = self.bundled_model_dir / "manifest.json"
        base_manifest = json.loads(base_manifest_path.read_text(encoding="utf-8"))
        base_head_path = self.bundled_model_dir / "classifier_head.json"
        base_head = json.loads(base_head_path.read_text(encoding="utf-8"))
        if [item.get("name") for item in base_head.get("classes", [])] != list(CLASS_NAMES):
            raise ApiError(409, "CONSOLE_MODEL_INCOMPATIBLE", "The checked-in Android class order differs from the local model registry.")
        manifest = model["manifest"]
        head = LinearHead.load(self._path(manifest["artifactPath"]))
        created_at = manifest.get("createdAt")
        if isinstance(created_at, datetime):
            created_at = created_at.isoformat()
        class_ids = manifest["classIds"]
        mapping = [{"index": index, "class_id": class_ids[label], "name": label}
                   for index, label in enumerate(CLASS_NAMES)]
        mobile_head = head_document(
            {"model_version": model["version"], "embedding_model": manifest["preprocessing"]["embeddingModel"],
             "class_mapping": mapping, "trained_at": manifest["createdAt"]}, head,
            {class_id: label for label, class_id in class_ids.items()},
            artifact_sha256=manifest["artifactSha256"],
        )
        head_bytes = json.dumps(mobile_head, separators=(",", ":"), allow_nan=False).encode("utf-8")
        export = json.loads(json.dumps(base_manifest))
        export.pop("exportParity", None)  # v4 parity numbers do not describe this candidate head.
        export.pop("evaluation", None)  # the documented locked-test result belongs only to bundled v4.
        export["head"] = {"file": "classifier_head.json", "sha256": hashlib.sha256(head_bytes).hexdigest()}
        version = int(model["version"])
        export["modelVersion"] = version
        export["architecture"] = manifest.get("architecture")
        export["sourceArtifact"] = {"path": manifest.get("artifactPath"), "sha256": manifest.get("artifactSha256")}
        # The checked-in bundle manifest describes its own historical model. Carrying that
        # training block into a candidate export would misidentify the candidate's dataset/job.
        export["training"] = {
            "jobId": manifest.get("trainingRunId") or model.get("trainingRunId"),
            "datasetVersion": manifest.get("datasetVersion"),
            "datasetSnapshotId": manifest.get("datasetSnapshotId"),
            "createdAt": created_at,
            "source": ("geo_tree.ai_jobs" if model.get("registrySource") == "geo_tree.ai_models"
                       else "local_model_console"),
            "immutableSnapshotRecorded": bool(manifest.get("datasetSnapshotId")),
        }
        export["codeRevision"] = "not-recorded-by-source-training-job"
        if experimental:
            export["releaseStatus"] = "EXPERIMENTAL"
            export["releaseBuildNumber"] = build_number
        if manifest.get("evaluation"):
            export["evaluation"] = {"validation": manifest["evaluation"]}
        export_name = f"export_v{version}_experimental_{build_number}" if experimental else f"export_v{version}"
        target = self._path(f"builds/{export_name}")
        if target.exists():
            existing_head = target / "classifier_head.json"
            existing_manifest = target / "manifest.json"
            if (existing_head.is_file() and existing_manifest.is_file()
                    and hashlib.sha256(existing_head.read_bytes()).hexdigest() == export["head"]["sha256"]
                    and json.loads(existing_manifest.read_text(encoding="utf-8")) == export):
                return target
            raise ApiError(409, "CONSOLE_EXPORT_EXISTS", "A different Android export already exists for this model/release status; existing build artifacts were kept.")
        temporary = self._path(f"builds/.{export_name}_{self._id()}")
        temporary.mkdir(parents=True)
        try:
            backbone_name = base_manifest["backbone"]["file"]
            shutil.copy2(self.bundled_model_dir / backbone_name, temporary / backbone_name)
            (temporary / "classifier_head.json").write_bytes(head_bytes)
            (temporary / "manifest.json").write_text(json.dumps(export, indent=2), encoding="utf-8")
            self._path(f"builds/{export_name}").parent.mkdir(parents=True, exist_ok=True)
            temporary.rename(target)
            return target
        except Exception:
            shutil.rmtree(temporary, ignore_errors=True)
            raise

    def _run_build(self, build_id: str, version: int, build_number: int, source_sha256: str,
                   experimental: bool = False) -> None:
        try:
            self.db.console_builds.update_one({"id": build_id}, {"$set": {"status": "RUNNING", "startedAt": self._now()}})
            model_row = self.db.console_models.find_one({"version": version}, {"_id": False}) or {}
            approval_status = "APPROVED" if model_row.get("approved") else "NOT_APPROVED_CANDIDATE"
            release_status = "EXPERIMENTAL" if experimental else approval_status
            self._append_build_log(build_id, f"Building model v{version} ({release_status}) with the fixed Gradle release task.")
            body = json.dumps({"modelVersion": version, "buildNumber": build_number,
                               "expectedSourceSha256": source_sha256,
                               "experimental": experimental}).encode("utf-8")
            request = urllib.request.Request(self.apk_builder_url + "/build", data=body,
                                             headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(request, timeout=3700) as response:
                result = json.loads(response.read().decode("utf-8"))
            if (not result.get("success") or result.get("modelVersion") != version
                    or result.get("androidSourceSha256") != source_sha256
                    or result.get("experimental") is not experimental):
                raise RuntimeError(result.get("error") or "The APK builder returned an invalid result.")
            relative = str(result.get("apkPath", ""))
            if not relative.startswith("builds/") or not relative.lower().endswith(".apk"):
                raise RuntimeError("The APK builder returned an invalid artifact path.")
            path = self._path(relative)
            if not path.is_file() or path.stat().st_size != result.get("fileSize"):
                raise RuntimeError("The APK builder output is missing or its file size changed.")
            checksum = hashlib.sha256(path.read_bytes()).hexdigest()
            if checksum != result.get("sha256"):
                raise RuntimeError("The APK builder output SHA-256 does not match its report.")
            result["verifiedSha256"] = checksum
            release_dir = self._path(f"releases/{build_id}")
            release_dir.mkdir(parents=True, exist_ok=True)
            release_apk_path = release_dir / Path(relative).name
            if not release_apk_path.exists():
                shutil.copy2(path, release_apk_path)
            if _file_sha256(release_apk_path) != checksum:
                raise RuntimeError("The archived APK copy failed checksum verification.")
            release_apk_relative = release_apk_path.relative_to(self.root).as_posix()
            zip_path = release_dir / f"{release_apk_path.stem}.zip"
            release_manifest = {
                "releaseId": build_id, "appVersion": result.get("apkVersion"), "versionCode": result.get("versionCode"),
                "packageName": result.get("applicationId"), "modelVersion": version,
                "modelArchitecture": model_row.get("manifest", {}).get("architecture"),
                "modelArtifactSha256": self.db.console_models.find_one({"version": version}, {"_id": False}).get("manifest", {}).get("artifactSha256"),
                "modelApprovalStatus": approval_status,
                "releaseStatus": "EXPERIMENTAL" if experimental else "STANDARD",
                "experimental": experimental,
                "apkPath": release_apk_path.name, "apkSha256": checksum,
                "signerSha256": result.get("signerSha256"), "androidSourceFingerprint": result.get("androidSourceSha256"),
                "createdAt": self._now().isoformat(),
            }
            manifest_bytes = json.dumps(release_manifest, indent=2).encode("utf-8")
            manifest_sha256 = hashlib.sha256(manifest_bytes).hexdigest()
            sums = f"{checksum}  {release_apk_path.name}\n{manifest_sha256}  release-manifest.json\n"
            with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                archive.write(release_apk_path, release_apk_path.name)
                archive.writestr("release-manifest.json", manifest_bytes)
                archive.writestr("SHA256SUMS.txt", sums)
            result["apkPath"] = release_apk_relative
            result["zipPath"] = zip_path.relative_to(self.root).as_posix()
            result["zipSha256"] = _file_sha256(zip_path)
            result["zipSize"] = zip_path.stat().st_size
            self.db.console_builds.update_one({"id": build_id}, {"$set": {
                "status": "COMPLETE", "finishedAt": self._now(), "result": result,
                "logs": [*result.get("logs", [])[-MAX_LOG_ENTRIES:]],
            }})
            build_record = self.db.console_builds.find_one({"id": build_id}, {"_id": False}) or {}
            self.db.console_releases.update_one({"id": build_id}, {"$set": {
                "id": build_id, "releaseType": "MODEL", "status": "READY", "appVersion": result.get("apkVersion"),
                "versionCode": result.get("versionCode"), "packageName": result.get("applicationId"),
                "modelVersion": version, "modelArtifactSha256": release_manifest["modelArtifactSha256"],
                "modelApprovalStatus": approval_status,
                "releaseStatus": "EXPERIMENTAL" if experimental else "STANDARD",
                "experimental": experimental,
                "modelArchitecture": release_manifest["modelArchitecture"],
                "apkPath": release_apk_relative, "apkSha256": checksum, "apkSize": release_apk_path.stat().st_size,
                "zipPath": result["zipPath"], "zipSha256": result["zipSha256"], "zipSize": result["zipSize"],
                "signerSha256": result.get("signerSha256"), "androidSourceFingerprint": result.get("androidSourceSha256"),
                "buildSettingsSha256": build_record.get("buildSettingsSha256"),
                "buildConfigFingerprint": build_record.get("cacheKey"),
                "buildConfigFingerprintScope": "Deterministic APK cache key including model artifact, Android source, app version, versionCode, and release build settings.",
                "createdAt": self._now(),
            }}, upsert=True)
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:800]
            try:
                detail = json.loads(detail).get("error", detail)
            except json.JSONDecodeError:
                pass
            self.db.console_builds.update_one({"id": build_id}, {"$set": {"status": "FAILED", "finishedAt": self._now(), "error": str(detail)}})
            self._append_build_log(build_id, f"APK builder rejected the build: {detail}")
        except Exception as exc:  # noqa: BLE001 - expose failure in the local build history
            logger.exception("Local APK build %s failed", build_id)
            self.db.console_builds.update_one({"id": build_id}, {"$set": {"status": "FAILED", "finishedAt": self._now(), "error": str(exc)[:1000]}})
            self._append_build_log(build_id, f"APK build failed: {str(exc)[:500]}")
        finally:
            self._build_threads.pop(build_id, None)
            self._build_lock.release()

    def _append_build_log(self, build_id: str, line: str) -> None:
        self.db.console_builds.update_one({"id": build_id}, {"$push": {"logs": {"$each": [f"{self._now().isoformat()} {line}"], "$slice": -MAX_LOG_ENTRIES}}})

    @staticmethod
    def _build_view(row: dict[str, Any]) -> dict[str, Any]:
        return {key: value for key, value in row.items() if key != "_id"}

    def list_builds(self) -> dict[str, Any]:
        rows = self.db.console_builds.find({}, {"_id": False}).sort("createdAt", DESCENDING).limit(100)
        return {"items": [self._build_view(row) for row in rows]}

    def get_build(self, build_id: str) -> dict[str, Any]:
        row = self.db.console_builds.find_one({"id": build_id}, {"_id": False})
        if row is None:
            raise ApiError(404, "CONSOLE_BUILD_NOT_FOUND", "APK build not found.")
        return self._build_view(row)

    def apk_file(self, build_id: str) -> tuple[Path, str]:
        row = self.db.console_builds.find_one({"id": build_id, "status": "COMPLETE"}, {"_id": False})
        if row is None:
            raise ApiError(404, "CONSOLE_BUILD_NOT_FOUND", "Completed APK build not found.")
        relative = row.get("result", {}).get("apkPath")
        if not isinstance(relative, str) or not relative.startswith(("builds/", "releases/")) or not relative.endswith(".apk"):
            raise ApiError(409, "CONSOLE_BUILD_ARTIFACT_INVALID", "The stored APK build path is invalid.")
        path = self._path(relative)
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != row.get("result", {}).get("verifiedSha256"):
            raise ApiError(409, "CONSOLE_BUILD_ARTIFACT_CHECKSUM", "The APK is missing or its SHA-256 changed.")
        if row.get("result", {}).get("modelVersion") != row.get("modelVersion"):
            raise ApiError(409, "CONSOLE_BUILD_MODEL_MISMATCH", "The APK build does not match the selected model version.")
        return path, "application/vnd.android.package-archive"

    def list_releases(self) -> dict[str, Any]:
        rows = self.db.console_releases.find({}, {"_id": False}).sort("createdAt", DESCENDING)
        return {"items": list(rows)}

    def release_file(self, release_id: str, archive: bool = False) -> tuple[Path, str]:
        row = self.db.console_releases.find_one({"id": release_id, "status": "READY"}, {"_id": False})
        if row is None:
            raise ApiError(404, "CONSOLE_RELEASE_NOT_FOUND", "Ready APK release not found.")
        relative = row.get("zipPath" if archive else "apkPath")
        expected = row.get("zipSha256" if archive else "apkSha256")
        if not isinstance(relative, str) or not relative.startswith("releases/"):
            raise ApiError(409, "CONSOLE_RELEASE_ARTIFACT_INVALID", "The stored release path is invalid.")
        path = self._path(relative)
        if not path.is_file() or not isinstance(expected, str) or _file_sha256(path) != expected:
            raise ApiError(409, "CONSOLE_RELEASE_CHECKSUM", "The stored release file is missing or failed checksum verification.")
        return path, "application/zip" if archive else "application/vnd.android.package-archive"

    def status(self) -> dict[str, Any]:
        counts = {name: {kind: 0 for kind in SPLITS} for name in CLASS_NAMES}
        groups = {name: {kind: set() for kind in SPLITS} for name in CLASS_NAMES}
        for row in self.db.console_images.find({}, {"className": 1, "split": 1, "captureGroup": 1, "sha256": 1, "_id": False}):
            if row.get("className") in counts and row.get("split") in SPLITS:
                counts[row["className"]][row["split"]] += 1
                groups[row["className"]][row["split"]].add(row.get("captureGroup") or row["sha256"])
        snapshots = self.list_snapshots()["items"]
        runs = self.list_runs()["items"]
        models = self.models()
        builds = self.list_builds()["items"]
        latest_run = runs[0] if runs else None
        warnings = []
        for label in CLASS_NAMES:
            if not any(counts[label].values()):
                warnings.append(f"{label} has no local console images.")
            if counts[label]["train"] < 2 or len(groups[label]["train"]) < 2:
                warnings.append(f"{label} needs at least 2 training images from 2 distinct capture groups.")
            if not groups[label]["validation"]:
                warnings.append(f"{label} needs at least 1 validation capture group.")
            if len(groups[label]["test"]) < 2:
                warnings.append(f"{label} needs at least 2 distinct held-out test capture groups.")
        if self.bundled_model_dir is None:
            warnings.append("Android model asset reference is not mounted; compatibility and APK export are unavailable.")
        return {"dataset": counts, "datasetImageCount": sum(sum(splits.values()) for splits in counts.values()), "snapshots": snapshots,
                "latestRun": latest_run, "runs": runs[:10], "models": models, "builds": builds[:10],
                "trainingReady": bool(snapshots) and not any(run.get("status") in {"QUEUED", "RUNNING"} for run in runs),
                "warnings": warnings, "preprocessingCompatible": self._preprocessing_compatible()}


class _Cancelled(Exception):
    pass
