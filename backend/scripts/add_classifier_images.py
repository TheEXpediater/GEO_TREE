"""Adds classifier TRAINING images to existing classes from a provenance manifest; removes nothing.

The additive counterpart of ``replace_classifier_dataset.py`` (e.g. a batch of extra Spotting photos):
only rows with ``split == train_val`` are imported, into the EXISTING class named by ``canonical_label``
(classes are never created or renamed); ``test`` rows stay out as the locked held-out set and ``excluded``
rows are skipped. Images go through ``AiService.add_images`` (content validation, HEIC normalization,
exact-duplicate check, DINOv2 feature caching). An exact duplicate of an image already in the dataset is
skipped and reported, never re-labelled. Each new record gets ``split_group`` (a leaf group stays on one
side of the validation split) and provenance fields. Every other record is verified unchanged.

Manifest (CSV): file (path under --root), zip_entry, canonical_label, split, sha256, group_id, source_part,
original_label, and optionally archive, archive_sha256.

Run inside the AI backend image, next to MongoDB, with the AI volume mounted read-write, after a backup
(README "Adding classifier images"). Without --confirm nothing is written. --retrain queues one manual
training job and runs it in this process (stop the backend first so this is the only worker).

    python scripts/add_classifier_images.py --manifest /manifests/import.csv --root /stage --confirm \
        [--retrain] [--report /out/report.json]
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import logging
import os
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.ai.service import AiService  # noqa: E402
from app.core.errors import ApiError  # noqa: E402
from app.repositories import ai_repository, classifier_repository  # noqa: E402
from app.modules.activity_logs import audit  # noqa: E402

logger = logging.getLogger("add_classifier_images")
BATCH = 50  # AiSettings.max_files_per_upload
REQUIRED = {"file", "zip_entry", "canonical_label", "split", "sha256", "group_id", "source_part", "original_label"}


class AdditionError(RuntimeError):
    pass


def load_manifest(path: Path) -> list[dict[str, str]]:
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    missing = REQUIRED - set(rows[0] if rows else {})
    if missing:
        raise AdditionError(f"Manifest lacks columns: {sorted(missing)}")
    return rows


def plan(rows: list[dict[str, str]], class_names: set[str]) -> dict[str, list[dict[str, str]]]:
    """Existing class name -> manifest rows to import (train_val only)."""
    by_class: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        if row["split"] == "train_val":
            by_class[row["canonical_label"]].append(row)
    unknown = sorted(set(by_class) - class_names)
    if unknown:
        raise AdditionError(f"No existing class for {unknown}; this script never creates classes.")
    shas = [r["sha256"] for items in by_class.values() for r in items]
    if len(shas) != len(set(shas)):
        raise AdditionError("The manifest imports the same file twice; resolve duplicates first.")
    return dict(by_class)


def _snapshot(db) -> dict[str, tuple[str, str]]:
    return {d["id"]: (d["class_id"], d["sha256"]) for d in db[classifier_repository.CLASSIFIER_IMAGES].find({}, {"_id": False, "id": 1, "class_id": 1, "sha256": 1})}


def add_images(service: AiService, rows: list[dict[str, str]], root: Path, note: str) -> dict[str, Any]:
    db = service.db
    classes = {c["name"]: c for c in classifier_repository.list_classes(db)}
    to_import = plan(rows, set(classes))
    if ai_repository.find_job_with_status(db, "TRAINING"):
        raise AdditionError("A training job is running; wait for it to finish.")
    before = _snapshot(db)

    imported: dict[str, list[dict[str, str]]] = defaultdict(list)
    duplicates: list[dict[str, str]] = []
    rejected: list[dict[str, Any]] = []
    for name, items in sorted(to_import.items()):
        class_id = classes[name]["id"]
        for start in range(0, len(items), BATCH):
            chunk = items[start:start + BATCH]
            files = []
            for row in chunk:
                data = (root / row["file"]).read_bytes()
                if hashlib.sha256(data).hexdigest() != row["sha256"]:
                    raise AdditionError(f"{row['file']}: content does not match the manifest checksum")
                files.append((Path(row["zip_entry"]).name, data))
            try:
                result = service.add_images(class_id, files)
                problems = result["rejected"]
            except ApiError as exc:  # every file of the batch was rejected
                problems = (exc.details or {}).get("rejected", [{"filename": "?", "code": exc.code, "message": exc.message}])
            for problem in problems:
                (duplicates if problem["code"] == "DUPLICATE_IMAGE" else rejected).append(problem)
            for row in chunk:
                record = classifier_repository.find_image_by_hash(db, row["sha256"])
                if record is None or record["id"] in before:  # rejected, or an older duplicate: never relabel it
                    continue
                classifier_repository.update_image(db, record["id"], {
                    "split_group": row["group_id"],
                    "source_part": row["source_part"],
                    "source_label": row["original_label"],
                    "source_entry": row["zip_entry"],
                    "source_archive": row.get("archive") or None,
                    "source_archive_sha256": row.get("archive_sha256") or None,
                })
                imported[name].append(row)

    # Offline dataset imports keep their established precomputed-feature guarantee. Web image
    # uploads remain storage-only; feature work is done here as part of this explicit import tool.
    new_images = [image for image in classifier_repository.all_active_images(db) if image["id"] not in before]
    service._ensure_embeddings(new_images)  # noqa: SLF001
    report = verify(service, before, imported, classes, [r for r in rows if r["split"] == "test"])
    report.update(imported={k: len(v) for k, v in imported.items()}, skippedDuplicates=duplicates, rejected=rejected)
    if rejected:
        report["problems"].append(f"{len(rejected)} image(s) were rejected: {rejected[:5]}")
        report["ok"] = False
    audit.record(db, None, "dataset.images_added", f"{sum(report['imported'].values())} classifier training image(s) added",
                 "classifier_dataset", "active", {"imported": report["imported"], "skippedDuplicates": len(duplicates), "note": note})
    return report


def verify(service: AiService, before: dict[str, tuple[str, str]], imported: dict[str, list[dict[str, str]]],
           classes: dict[str, dict[str, Any]], test_rows: list[dict[str, str]]) -> dict[str, Any]:
    """Old records untouched, every new record complete, no locked test image in the dataset."""
    db, storage = service.db, service.storage
    problems: list[str] = []
    after = _snapshot(db)
    changed = [image_id for image_id, value in before.items() if after.get(image_id) != value]
    if changed:
        problems.append(f"{len(changed)} existing record(s) were removed or changed: {changed[:5]}")
    if {c["name"]: c["id"] for c in classifier_repository.list_classes(db)} != {n: c["id"] for n, c in classes.items()}:
        problems.append("The class set or class ids changed.")
    expected = {r["sha256"]: name for name, rows in imported.items() for r in rows}
    new_ids = set(after) - set(before)
    for image_id in sorted(new_ids):
        record = db[classifier_repository.CLASSIFIER_IMAGES].find_one({"id": image_id}, {"_id": False})
        name = expected.get(record["sha256"])
        if name is None or record["class_id"] != classes[name]["id"]:
            problems.append(f"{image_id}: not an expected import for its class")
            continue
        if not storage.resolve(record["stored_path"]).is_file():
            problems.append(f"{image_id}: stored file missing")
        if not service._embedding_usable(record):  # noqa: SLF001
            problems.append(f"{image_id}: no usable cached feature for {service.extractor.cache_key}")
        if not storage.thumbnail_path(image_id).is_file():
            problems.append(f"{image_id}: thumbnail missing")
        if not record.get("split_group"):
            problems.append(f"{image_id}: split_group not recorded")
    if len(new_ids) != len(expected):
        problems.append(f"{len(new_ids)} new record(s), {len(expected)} expected")
    leaked = {r["sha256"] for r in test_rows} & {sha for _, sha in after.values()}
    if leaked:
        problems.append(f"{len(leaked)} locked test image(s) are in the training dataset")
    names = {c["id"]: n for n, c in classes.items()}
    per_class = defaultdict(int)
    for class_id, _ in after.values():
        per_class[names.get(class_id, class_id)] += 1
    return {"recordsBefore": len(before), "recordsAfter": len(after), "perClass": dict(per_class),
            "cacheKey": service.extractor.cache_key, "problems": problems, "ok": not problems}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True, help="folder the manifest's file paths are relative to")
    parser.add_argument("--confirm", action="store_true", help="actually add the images")
    parser.add_argument("--retrain", action="store_true", help="queue one manual training job and run it here")
    parser.add_argument("--report", type=Path, help="write the JSON report here")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    rows = load_manifest(args.manifest)
    print("train_val rows:", sum(1 for r in rows if r["split"] == "train_val"), "| held out (test):",
          sum(1 for r in rows if r["split"] == "test"), "| excluded:", sum(1 for r in rows if r["split"] == "excluded"))
    if not args.confirm:
        print("Dry run: pass --confirm to add the images.")
        return 0

    from pymongo import MongoClient

    from app.ai.config import load_ai_settings
    from app.ai.features import Dinov2FeatureExtractor

    settings = load_ai_settings()
    db = MongoClient(os.environ.get("MONGO_URI", "mongodb://localhost:27018"))[os.environ.get("MONGO_DATABASE", "geo_tree")]
    service = AiService(db, settings, Dinov2FeatureExtractor(settings), 10 * 1024 * 1024)  # not started: no worker here
    service.storage.prepare()
    report = add_images(service, rows, args.root, f"manifest {args.manifest.name}")
    if args.retrain and report["ok"]:
        report["job"] = service.retrain()
        service.run_due_jobs()  # the queued job (coalesced with the uploads' automatic one) runs once, here
        job = ai_repository.find_job(db, report["job"]["jobId"])
        report["job"] = AiService._job_view(job)  # noqa: SLF001
        report["ok"] = job["status"] == "COMPLETE"
    text = json.dumps(report, indent=2, default=str)
    print(text)
    if args.report:
        args.report.write_text(text, encoding="utf-8")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
