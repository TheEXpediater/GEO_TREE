import csv, hashlib, json, shutil, zipfile
from pathlib import Path, PurePosixPath

EXP = Path(__file__).resolve().parents[1]
BASE_ZIP = Path(r"C:\CAPSTONE.2\data-sets.zip")
SPOT_ZIP = Path(r"C:\CAPSTONE.2\data-sets-spotting.zip")
BASE_MANIFEST = Path(r"C:\GEO_TREE_RECOVERY\dataset-replacement-2026-10-20\manifests\dataset_manifest_final.csv")
SPOT_MANIFEST = Path(r"C:\GEO_TREE_RECOVERY\spotting-retrain-2026-10-30\manifests\spotting_import_manifest.csv")
COMBINED_MANIFEST = Path(r"C:\GEO_TREE_RECOVERY\spotting-retrain-2026-10-30\manifests\combined_eval_manifest.csv")
OUT = EXP / "data"
IMAGES = OUT / "images"
IMAGES.mkdir(parents=True, exist_ok=True)

with BASE_MANIFEST.open(encoding="utf-8-sig", newline="") as f:
    base_rows = list(csv.DictReader(f))
with SPOT_MANIFEST.open(encoding="utf-8-sig", newline="") as f:
    spot_rows = list(csv.DictReader(f))
with COMBINED_MANIFEST.open(encoding="utf-8-sig", newline="") as f:
    prior_rows = list(csv.DictReader(f))

rows = []
for r in base_rows:
    split = r.get("final_split")
    if split not in {"train", "validation", "test"}:
        continue
    rows.append({"zip_entry": r["zip_entry"], "canonical_label": r["canonical_label"], "split": split,
                 "group_id": r["group_id"], "source_part": r["source_part"], "source_archive": BASE_ZIP.name,
                 "expected_sha256": r["sha256"], "label_source": r.get("mapping_rule", "dataset_manifest_final")})
for r in spot_rows:
    if r["split"] not in {"train_val", "test"}:
        continue
    # The 13 existing train_val spotting rows are training-only; keeping these capture groups
    # together avoids using any holdout row for fitting or validation.
    split = "train" if r["split"] == "train_val" else "test"
    rows.append({"zip_entry": r["zip_entry"], "canonical_label": r["canonical_label"], "split": split,
                 "group_id": r["group_id"], "source_part": r["source_part"], "source_archive": SPOT_ZIP.name,
                 "expected_sha256": r["sha256"], "label_source": r["label_source"]})

classes = ["Healthy", "Spotting", "Powdery Mildew"]
assert len(rows) == 204, f"Expected 204 non-excluded samples, got {len(rows)}"
assert [r["canonical_label"] for r in rows if r["split"] == "test"].count("Spotting") == 18
assert sum(r["split"] == "test" for r in rows) == 47
assert not ({r["group_id"] for r in rows if r["split"] == "train"} & {r["group_id"] for r in rows if r["split"] == "validation"})
assert not ({r["group_id"] for r in rows if r["split"] in {"train", "validation"}} & {r["group_id"] for r in rows if r["split"] == "test"})

zips = {BASE_ZIP.name: zipfile.ZipFile(BASE_ZIP), SPOT_ZIP.name: zipfile.ZipFile(SPOT_ZIP)}
out_rows = []
for i, r in enumerate(rows, 1):
    zf = zips[r["source_archive"]]
    raw = zf.read(r["zip_entry"])
    sha = hashlib.sha256(raw).hexdigest()
    if sha.lower() != r["expected_sha256"].lower():
        raise RuntimeError(f"Image checksum mismatch for {r['zip_entry']}: {sha} != {r['expected_sha256']}")
    suffix = PurePosixPath(r["zip_entry"]).suffix.lower()
    name = f"{i:04d}_{PurePosixPath(r['zip_entry']).name}"
    dest = IMAGES / name
    dest.write_bytes(raw)
    out_rows.append({**r, "image_path": f"images/{name}", "sha256": sha, "bytes": len(raw)})

fields = ["image_path", "canonical_label", "split", "group_id", "source_part", "zip_entry", "source_archive", "expected_sha256", "sha256", "bytes", "label_source"]
with (OUT / "dataset_manifest.csv").open("w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(out_rows)
# The canonical holdout membership must exactly match the previously scored 47-row baseline set.
actual = {(r["zip_entry"], r["canonical_label"], r["group_id"]) for r in out_rows if r["split"] == "test"}
expected = {(r["zip_entry"], r["canonical_label"], r["group_id"]) for r in prior_rows if r["split"] == "test"}
assert actual == expected, f"Holdout membership differs: missing={len(expected-actual)} extra={len(actual-expected)}"
for zf in zips.values(): zf.close()
print(json.dumps({"images": len(out_rows), "splits": {s: sum(r["split"] == s for r in out_rows) for s in ("train", "validation", "test")},
                  "classCounts": {s: {c: sum(r["split"] == s and r["canonical_label"] == c for r in out_rows) for c in classes} for s in ("train", "validation", "test")},
                  "groups": {s: len({r["group_id"] for r in out_rows if r["split"] == s}) for s in ("train", "validation", "test")}}, indent=2))
