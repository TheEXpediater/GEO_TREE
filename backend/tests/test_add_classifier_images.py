"""scripts/add_classifier_images.py: adds training images to an existing class without removing or
relabelling anything, keeps locked test rows out, records provenance and keeps leaf groups together."""

import hashlib
import importlib.util
from pathlib import Path

import pytest

from tests.conftest import CLASS_COLORS, leaf_image, tree_payload
from tests.test_ai_admin import API, classes_by_name, fill_dataset, run_jobs

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "add_classifier_images.py"
spec = importlib.util.spec_from_file_location("add_classifier_images", SCRIPT)
add = importlib.util.module_from_spec(spec)
spec.loader.exec_module(add)


def write_spotting_batch(root: Path, duplicate_of: bytes | None = None) -> list[dict[str, str]]:
    """Seven new Spotting photos (two per leaf group): 4 train_val, 2 test, 1 excluded."""
    rows = []
    for i in range(7):
        data = leaf_image(CLASS_COLORS["Spotting"], 50_000 + i)
        name = f"s{i:02d}.jpg"
        (root / name).write_bytes(data)
        split = "test" if i in (4, 5) else "excluded" if i == 6 else "train_val"
        rows.append({"file": name, "zip_entry": f"photo_{i}_y.jpg", "canonical_label": "Spotting", "split": split,
                     "sha256": hashlib.sha256(data).hexdigest(), "group_id": f"leaf-{i // 2}", "source_part": "spotting-white",
                     "original_label": "(archive-level) Spotting", "archive": "data-sets-spotting.zip", "archive_sha256": "ab" * 32})
    if duplicate_of is not None:  # a file already in the dataset under another class
        (root / "dup.jpg").write_bytes(duplicate_of)
        rows.append({**rows[0], "file": "dup.jpg", "zip_entry": "photo_dup_y.jpg", "sha256": hashlib.sha256(duplicate_of).hexdigest(), "group_id": "leaf-dup"})
    return rows


@pytest.fixture
def trained(ai_client, admin_headers):
    classes = fill_dataset(ai_client, admin_headers)
    ai_client.post("/api/v1/admin/ai/retrain", headers=admin_headers)
    assert run_jobs(ai_client) == 1
    tree = tree_payload()
    assert ai_client.post("/api/v1/trees/sync", json=tree, headers=admin_headers).status_code == 200
    return classes, tree


def snapshot(db, class_id=None):
    query = {} if class_id is None else {"class_id": class_id}
    return {d["id"]: (d["class_id"], d["sha256"], d["stored_path"]) for d in db.classifier_images.find(query)}


def test_adds_train_rows_only_and_preserves_everything_else(ai_client, admin_headers, trained, tmp_path):
    classes, tree = trained
    service = ai_client.app.state.ai
    db = service.db
    healthy_before = snapshot(db, classes["Healthy"]["id"])
    mildew_before = snapshot(db, classes["Powdery Mildew"]["id"])
    spotting_before = snapshot(db, classes["Spotting"]["id"])
    existing = db.classifier_images.find_one({"class_id": classes["Healthy"]["id"]})
    rows = write_spotting_batch(tmp_path, duplicate_of=service.storage.resolve(existing["stored_path"]).read_bytes())

    report = add.add_images(service, rows, tmp_path, "test")

    assert report["ok"], report["problems"]
    assert report["imported"] == {"Spotting": 4}
    assert [d["code"] for d in report["skippedDuplicates"]] == ["DUPLICATE_IMAGE"]
    assert snapshot(db, classes["Healthy"]["id"]) == healthy_before  # the duplicate was not relabelled
    assert snapshot(db, classes["Powdery Mildew"]["id"]) == mildew_before
    spotting_after = snapshot(db, classes["Spotting"]["id"])
    assert set(spotting_before) < set(spotting_after) and len(spotting_after) == len(spotting_before) + 4
    assert {c["name"]: c["id"] for c in classes_by_name(ai_client, admin_headers).values()} == {n: c["id"] for n, c in classes.items()}
    held_out = {r["sha256"] for r in rows if r["split"] != "train_val"}
    assert not held_out & {d["sha256"] for d in db.classifier_images.find()}
    record = db.classifier_images.find_one({"source_entry": "photo_0_y.jpg"})
    assert record["split_group"] == "leaf-0" and record["source_archive"] == "data-sets-spotting.zip"
    assert record["embedding_status"] == "READY"
    assert db.trees.count_documents({"id": tree["id"]}) == 1  # field data untouched
    assert db.audit_log.find_one({"action": "dataset.images_added"}) is not None

    # One coalesced job trains the next version; a leaf group never straddles training/validation.
    service.retrain()
    assert run_jobs(ai_client) == 1
    model = db.ai_models.find_one({"active": True})
    assert model["model_version"] == 2 and model["split"]["grouped_by"].startswith("split_group")
    validation = set(model["split"]["validation_image_ids"])
    sides = {}
    for image in db.classifier_images.find({"split_group": {"$exists": True}}):
        sides.setdefault(image["split_group"], set()).add(image["id"] in validation)
    assert all(len(s) == 1 for s in sides.values())
    assert [c["name"] for c in ai_client.get(f"{API}/ai/model", headers=admin_headers).json()["activeModel"]["classes"]] == [
        "Healthy", "Spotting", "Powdery Mildew"]


def test_refuses_unknown_classes_duplicate_rows_and_checksum_mismatch(ai_client, admin_headers, trained, tmp_path):
    service = ai_client.app.state.ai
    before = snapshot(service.db)
    rows = write_spotting_batch(tmp_path)
    with pytest.raises(add.AdditionError, match="Rust"):
        add.add_images(service, [{**rows[0], "canonical_label": "Rust"}], tmp_path, "test")
    with pytest.raises(add.AdditionError, match="twice"):
        add.plan(rows + [rows[0]], {"Spotting"})
    (tmp_path / rows[0]["file"]).write_bytes(b"changed")
    with pytest.raises(add.AdditionError, match="checksum"):
        add.add_images(service, rows, tmp_path, "test")
    assert snapshot(service.db) == before  # nothing was added or removed
