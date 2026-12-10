"""Create a content-checked snapshot from the current local classifier data.

The optional locked-test manifest is read only; its test rows are never imported into the
active classifier collection. Run only against the local Compose MongoDB and AI data volume.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import shutil
import sys
import uuid
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile

from PIL import Image
from pymongo import MongoClient

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.ai.config import load_ai_settings
from app.ai.dataset import SplitItem, split_train_validation
from app.ai.images import load_rgb
from app.ai.storage import AiStorage
from app.core.config import load_settings, local_mongo_uri
from app.local_model_console import CLASS_NAMES


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def d_hash(data: bytes) -> int:
    image = load_rgb(data).convert("L").resize((9, 8), Image.Resampling.LANCZOS)
    pixels = list(image.getdata())
    value = 0
    for y in range(8):
        for x in range(8):
            value = (value << 1) | int(pixels[y * 9 + x] > pixels[y * 9 + x + 1])
    return value


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--locked-test-manifest", type=Path, required=True)
    parser.add_argument("--archive-root", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    settings = load_settings()
    if not local_mongo_uri(settings.mongo_uri):
        raise SystemExit("Refusing to snapshot a non-local MongoDB source.")
    if settings.ai.model_name != "dinov2_vits14":
        raise SystemExit(f"Refusing unsupported training architecture {settings.ai.model_name!r}.")
    archive_root = args.archive_root.resolve(strict=True)
    manifest_path = args.locked_test_manifest.resolve(strict=True)
    test_rows = [row for row in csv.DictReader(manifest_path.open(encoding="utf-8")) if row.get("split") == "test"]
    if not test_rows:
        raise SystemExit("The locked-test manifest has no test rows.")
    if any(row.get("canonical_label") not in CLASS_NAMES for row in test_rows):
        raise SystemExit("The locked-test manifest includes a non-canonical class.")

    client = MongoClient(settings.mongo_uri, serverSelectionTimeoutMS=3000, tz_aware=True)
    source_db = client[settings.mongo_database]
    console_db = client[settings.local_model_console_database]
    classes = {row["id"]: row["name"] for row in source_db.classifier_classes.find({"active": True}, {"_id": False})}
    if [name for name in CLASS_NAMES if name not in set(classes.values())] or set(classes.values()) != set(CLASS_NAMES):
        raise SystemExit("The active source classes do not match the canonical three-class order.")
    class_ids = {name: next(cid for cid, value in classes.items() if value == name) for name in CLASS_NAMES}
    storage = AiStorage(settings.ai.data_dir)
    source_rows = list(source_db.classifier_images.find({"active": True}, {"_id": False}).sort("id", 1))
    if not source_rows:
        raise SystemExit("The active classifier dataset is empty.")

    records: list[dict] = []
    source_raw_hashes: set[str] = set()
    content_hashes: set[str] = set()
    group_split_items: list[SplitItem] = []
    phashes: list[tuple[str, str, str, int]] = []
    total_bytes = 0
    for row in source_rows:
        label = classes.get(row.get("class_id"))
        if label not in CLASS_NAMES or not row.get("id") or not row.get("sha256"):
            raise SystemExit(f"Active image {row.get('id', '<missing>')} has an invalid ID, label or source checksum.")
        path = storage.resolve(row["stored_path"])
        if not path.is_file():
            raise SystemExit(f"Active image {row['id']} is missing its stored file.")
        data = path.read_bytes()
        image = load_rgb(data)
        content_sha = sha256(data)
        if row.get("file_size") != len(data) or [row.get("width"), row.get("height")] != [image.width, image.height]:
            raise SystemExit(f"Active image {row['id']} does not match its stored file-size/dimension record.")
        if content_sha in content_hashes:
            raise SystemExit(f"Exact duplicate stored image content detected at active image {row['id']}.")
        content_hashes.add(content_sha)
        source_raw_hashes.add(row["sha256"])
        group = row.get("split_group") or content_sha
        group_split_items.append(SplitItem(row["id"], row["class_id"], content_sha, group))
        phashes.append((row["id"], label, "active", d_hash(data)))
        total_bytes += len(data)
        records.append({
            "imageId": row["id"], "className": label, "classId": row["class_id"],
            "sourceDataset": "active_classifier_training", "originalLabel": row.get("source_label") or label,
            "labelProvenance": "current active class assignment; source_label preserved when present",
            "reviewState": row.get("review_status", "not-recorded"),
            "sourceSha256": row["sha256"], "sha256": content_sha, "storedSha256": content_sha,
            "sourcePart": row.get("source_part"), "sourceArchive": row.get("source_archive"),
            "sourceArchiveSha256": row.get("source_archive_sha256"), "sourceEntry": row.get("source_entry"),
            "captureGroup": group, "groupingSource": "split_group" if row.get("split_group") else "stored_content_sha256",
            "metadata": {"width": image.width, "height": image.height,
                "fileSize": len(data), "mimeType": row.get("mime_type"), "createdAt": row.get("created_at")},
            "originalFilename": row.get("original_filename", "image"), "storedBytes": data,
        })

    test_members: list[dict] = []
    test_counts: Counter[str] = Counter()
    test_hashes: set[str] = set()
    test_groups: set[str] = set()
    archive_hashes: dict[str, str] = {}
    for row in test_rows:
        archive_relative = Path(row["source_archive"])
        if archive_relative.is_absolute() or ".." in archive_relative.parts:
            raise SystemExit("Locked-test manifest archive path escapes the supplied archive root.")
        archive_path = (archive_root / archive_relative).resolve(strict=True)
        if not archive_path.is_relative_to(archive_root):
            raise SystemExit("Locked-test manifest archive path escapes the supplied archive root.")
        if str(archive_relative) not in archive_hashes:
            archive_hashes[str(archive_relative)] = file_sha256(archive_path)
        with ZipFile(archive_path) as archive:
            data = archive.read(row["zip_entry"])
        raw_sha = sha256(data)
        if raw_sha != row["sha256"] or len(data) != int(row["bytes"]):
            raise SystemExit(f"Locked-test member failed its manifest checksum/size: {row['zip_entry']}.")
        image = load_rgb(data)
        if min(image.size) < 32:
            raise SystemExit(f"Locked-test member has invalid dimensions: {row['zip_entry']}.")
        if raw_sha in source_raw_hashes or raw_sha in content_hashes or raw_sha in test_hashes:
            raise SystemExit(f"Locked-test image overlaps current training content or another test image: {row['zip_entry']}.")
        test_hashes.add(raw_sha)
        group = str(row["group_id"])
        test_groups.add(group)
        label = row["canonical_label"]
        image_id = hashlib.sha256(f"locked-test:{archive_relative}:{row['zip_entry']}".encode()).hexdigest()[:32]
        phashes.append((image_id, label, "test", d_hash(data)))
        test_counts[label] += 1
        extension = Path(row["zip_entry"]).suffix.lower().lstrip(".") or "img"
        test_members.append({
            "imageId": image_id, "className": label, "classId": class_ids[label],
            "sourceDataset": "locked_test_manifest", "originalLabel": row.get("label_source") or label,
            "labelProvenance": row.get("label_source", "locked manifest"), "reviewState": "not-recorded",
            "sourceSha256": raw_sha, "sha256": raw_sha, "storedSha256": raw_sha,
            "sourcePart": row.get("source_part"), "sourceArchive": str(archive_relative),
            "sourceArchiveSha256": archive_hashes[str(archive_relative)], "sourceEntry": row["zip_entry"],
            "captureGroup": group, "metadata": {"width": image.width, "height": image.height,
                "fileSize": len(data), "format": Path(row["zip_entry"]).suffix.lower().lstrip(".")},
            "originalFilename": Path(row["zip_entry"]).name, "storedBytes": data, "split": "test",
        })
    if test_hashes & source_raw_hashes:
        raise SystemExit("Locked-test content overlaps active source hashes.")
    if any(group in {item.group_key for item in group_split_items} for group in test_groups):
        raise SystemExit("A locked-test capture group overlaps a current training capture group.")

    # Fold only visually near-identical same-label samples together; flag cross-label pairs for review.
    near_pairs = []
    by_id = {row["imageId"]: row for row in records + test_members}
    group_parent = {row["captureGroup"]: row["captureGroup"] for row in records + test_members}
    locked_test_excluded_groups: set[str] = set()

    def find_group(key: str) -> str:
        while group_parent[key] != key:
            group_parent[key] = group_parent[group_parent[key]]
            key = group_parent[key]
        return key

    for index, (left_id, left_label, left_split, left_hash) in enumerate(phashes):
        for right_id, right_label, right_split, right_hash in phashes[index + 1:]:
            distance = (left_hash ^ right_hash).bit_count()
            if distance <= 4:
                near_pairs.append({"leftImageId": left_id, "rightImageId": right_id,
                                   "hammingDistance": distance, "sameLabel": left_label == right_label,
                                   "leftSplitSource": left_split, "rightSplitSource": right_split})
            if distance <= 2:
                if left_label != right_label:
                    raise SystemExit(f"Near-identical cross-label images need human review: {left_id}, {right_id}.")
                a = find_group(by_id[left_id]["captureGroup"])
                b = find_group(by_id[right_id]["captureGroup"])
                if {left_split, right_split} == {"active", "test"}:
                    active_group = a if left_split == "active" else b
                    locked_test_excluded_groups.add(active_group)
                    continue
                if a != b:
                    group_parent[b] = a

    locked_test_excluded_groups = {find_group(group) for group in locked_test_excluded_groups}
    for row in records:
        row["captureGroup"] = find_group(row["captureGroup"])
        row["split"] = "excluded" if row["captureGroup"] in locked_test_excluded_groups else "pending"
        if row["split"] == "excluded":
            row["exclusionReason"] = "near-duplicate capture group overlaps the locked test set"
        item = next(item for item in group_split_items if item.image_id == row["imageId"])
        row["_splitItem"] = SplitItem(item.image_id, item.class_id, item.sha256, row["captureGroup"])
    for row in test_members:
        row["captureGroup"] = find_group(row["captureGroup"])
    eligible_records = [row for row in records if row["split"] != "excluded"]
    train, validation = split_train_validation([row["_splitItem"] for row in eligible_records], settings.ai.validation_fraction, args.seed)
    train_ids, validation_ids = {item.image_id for item in train}, {item.image_id for item in validation}
    for row in records:
        if row["split"] != "excluded":
            row["split"] = "train" if row["imageId"] in train_ids else "validation" if row["imageId"] in validation_ids else "excluded"
        del row["_splitItem"]
    if train_ids | validation_ids != {row["imageId"] for row in eligible_records} or train_ids & validation_ids:
        raise SystemExit("The deterministic train/validation split left an eligible active row unassigned or overlapping.")
    members = sorted(records + test_members, key=lambda row: (CLASS_NAMES.index(row["className"]), row["split"], row["imageId"]))
    for row in members:
        row["splitGroup"] = row["captureGroup"]
        row.setdefault("exclusionReason", None)
    groups_by_split: dict[str, set[str]] = defaultdict(set)
    for row in members:
        if row["split"] != "excluded":
            groups_by_split[row["split"]].add(row["splitGroup"])
    for left, right in (("train", "validation"), ("train", "test"), ("validation", "test")):
        if groups_by_split[left] & groups_by_split[right]:
            raise SystemExit(f"Capture-group leakage detected between {left} and {right}.")

    rows_for_hash = [{key: value for key, value in row.items() if key not in {"storedBytes"}} for row in members]
    digest = hashlib.sha256(json.dumps(rows_for_hash, sort_keys=True, default=str, separators=(",", ":")).encode()).hexdigest()
    snapshot_id = uuid.uuid4().hex
    data_dir = settings.local_model_console_data_dir or (settings.ai.data_dir / "local_console")
    root = data_dir.resolve()
    snapshot_dir = root / "snapshots" / snapshot_id
    if snapshot_dir.exists() or console_db.console_snapshots.find_one({"id": snapshot_id}):
        raise SystemExit("Generated snapshot ID unexpectedly already exists.")
    required_bytes = sum(len(row["storedBytes"]) for row in members)
    disk = shutil.disk_usage(root if root.exists() else root.parent)
    if required_bytes + 512 * 1024 * 1024 > disk.free:
        raise SystemExit("Insufficient local snapshot storage headroom.")

    snapshot_dir.mkdir(parents=True)
    committed_members = []
    try:
        for row in members:
            extension = Path(row["originalFilename"]).suffix.lower().lstrip(".") or "img"
            relative = f"snapshots/{snapshot_id}/{row['imageId']}.{extension}"
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_name(target.name + ".tmp")
            temporary.write_bytes(row["storedBytes"])
            os.replace(temporary, target)
            item = {key: value for key, value in row.items() if key != "storedBytes"}
            item.update(storedPath=relative, storedSha256=row["storedSha256"], originalFilename=row["originalFilename"])
            committed_members.append(item)
        counts = {name: {split: sum(1 for row in committed_members if row["className"] == name and row["split"] == split)
                         for split in ("train", "validation", "test", "excluded")} for name in CLASS_NAMES}
        snapshot = {
            "id": snapshot_id, "createdAt": __import__("datetime").datetime.now(__import__("datetime").timezone.utc),
            "datasetSha256": digest, "imageCount": len(committed_members), "classIds": class_ids,
            "classCounts": counts, "members": committed_members, "seed": args.seed,
            "splitMethod": "stratified deterministic 80/20 train-validation by split_group, otherwise content hash; locked external test unchanged",
            "source": {"database": settings.mongo_database, "collection": "classifier_images",
                       "activeRecordCount": len(source_rows), "lockedTestManifest": str(manifest_path),
                       "lockedTestArchives": archive_hashes},
            "inclusionExclusion": {"activeRowsIncluded": sum(row["split"] != "excluded" for row in records),
                                   "activeRowsExcluded": sum(row["split"] == "excluded" for row in records),
                                   "lockedTestRows": len(test_members), "nearDuplicateCandidates": near_pairs},
        }
        snapshot["members"] = committed_members
        console_db.console_snapshots.insert_one(snapshot)
        (root / "snapshots" / f"{snapshot_id}.json").write_text(json.dumps(snapshot, indent=2, default=str), encoding="utf-8")
    except Exception:
        # Keep any partial snapshot directory for diagnosis; never modify source dataset files.
        raise

    print(json.dumps({"status": "snapshot-created", "snapshotId": snapshot_id, "datasetSha256": digest,
                      "architecture": settings.ai.model_name, "counts": counts,
                      "activeSourceCount": len(records),
                      "eligibleActiveCount": sum(row["split"] != "excluded" for row in records),
                      "activeExcludedCount": sum(row["split"] == "excluded" for row in records),
                      "lockedTestCount": len(test_members),
                      "exactStoredDuplicateCount": 0, "nearDuplicateCandidates": len(near_pairs),
                      "groupsWithoutMetadata": sum(1 for row in records if not row.get("sourcePart") and row.get("captureGroup") == row["sha256"]),
                      "snapshotPath": str(snapshot_dir)}, indent=2, default=str))
    client.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
