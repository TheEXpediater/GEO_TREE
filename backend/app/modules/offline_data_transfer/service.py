from __future__ import annotations

import csv
import hashlib
import io
import json
import secrets
import math
import zipfile
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import UploadFile
from gridfs import GridFS
from pymongo.database import Database

from app.core.errors import ApiError
from app.database.mongo import AUDIT_LOG, LEAF_ASSESSMENTS, TAGS, TREES
from app.modules.activity_logs import audit
from app.repositories import tree_repository, leaf_assessment_repository
from app.schemas.tree import TreeSyncRequest
from app.schemas.leaf_assessment import LeafAssessmentSyncRequest

MAX_UPLOAD = 20 * 1024 * 1024
MAX_UNCOMPRESSED = 100 * 1024 * 1024
MAX_ROWS = 10_000
STAGES = "data_transfer_stages"
IMPORT_OPERATIONS = "data_transfer_import_operations"
_TREE_FIELDS = ("id", "tree_code", "tree_code_normalized", "latitude", "longitude", "accuracy_meters",
                "altitude_meters", "location_captured_at", "age", "taste_category", "yearly_yield",
                "fruit_quality", "notes", "tag_ids", "created_at", "updated_at", "archived", "archived_at")


def _json_value(v: Any) -> Any:
    return v.isoformat() if isinstance(v, datetime) else v


def _safe_details(value: Any) -> Any:
    blocked = {"password", "password_hash", "token", "access_token", "secret", "path", "image_path", "file_path"}
    if isinstance(value, dict): return {k: _safe_details(v) for k, v in value.items() if k.lower() not in blocked}
    if isinstance(value, list): return [_safe_details(v) for v in value]
    if isinstance(value, str) and ("/app/" in value or "C:\\" in value or value.startswith("/")): return "[redacted path]"
    return value


def _formula_like(value: str) -> bool:
    return value.lstrip(" \t\r\n'").startswith(("=", "+", "-", "@", "\t", "\r"))


def _csv_bytes(rows: list[dict], columns: list[str]) -> bytes:
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        values = {}
        for key in columns:
            value = row.get(key)
            if isinstance(value, datetime): value = _json_value(value)
            elif isinstance(value, (dict, list)): value = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
            # Text cells are neutralized for spreadsheet import; genuine numeric negatives stay numeric.
            if isinstance(value, str) and _formula_like(value): value = "'" + value
            values[key] = value
        writer.writerow(values)
    return output.getvalue().encode("utf-8-sig")


def _csv_row_count(data: bytes) -> int:
    return max(0, sum(1 for _ in csv.reader(io.StringIO(data.decode("utf-8-sig")))) - 1)


def export_package(db: Database, ids: list[str], actor: dict) -> bytes:
    if len(set(ids)) != len(ids):
        raise ApiError(422, "DUPLICATE_TREE_ID", "Tree IDs must be unique.")
    trees = list(db[TREES].find({"id": {"$in": ids}}, {"_id": False}))
    by_id = {t["id"]: t for t in trees}
    missing = sorted(set(ids) - set(by_id))
    if missing:
        raise ApiError(404, "TREE_NOT_FOUND", "One or more selected trees no longer exist.", {"treeIds": missing})
    trees.sort(key=lambda x: ids.index(x["id"]))
    assessments = list(db[LEAF_ASSESSMENTS].find({"tree_id": {"$in": ids}}, {"_id": False}).sort("created_at", 1))
    events = list(db[AUDIT_LOG].find({"target_type": "tree", "target_id": {"$in": ids}}, {"_id": False}).sort("at", 1))
    # Actor email/role and audit details can contain private content; only operational tree events are included.
    events = [{"id": e.get("id"), "at": e.get("at"), "actor_email": e.get("actor_email"),
               "actor_role": e.get("actor_role"), "action": e.get("action"), "summary": e.get("summary"),
               "target_type": e.get("target_type"), "target_id": e.get("target_id"),
               "details": _safe_details(e.get("details") or {})} for e in events]
    tags = list(db[TAGS].find({"id": {"$in": list({x for t in trees for x in t.get("tag_ids", [])})}}, {"_id": False}))
    now = datetime.now(timezone.utc).isoformat()
    safe_assessments = [{k: v for k, v in row.items() if k not in {"_id", "image_path", "created_by", "updated_by", "server_version", "server_updated_at"}} for row in assessments]
    safe_trees = [{**row, "image_ref": row.get("id") if row.get("image_path") else None, "image_available_at_source": bool(row.get("image_path"))} for row in trees]
    for row in safe_trees: row.pop("image_path", None)
    safe_assessments = [{**row, "image_ref": row.get("assessment_id") if source.get("image_path") else None,
                         "image_available_at_source": bool(source.get("image_path"))} for row, source in zip(safe_assessments, assessments)]
    files = {
        "trees.csv": _csv_bytes(safe_trees, [*list(_TREE_FIELDS), "image_ref", "image_available_at_source"]),
        "assessments.csv": _csv_bytes(safe_assessments, sorted(ASSESSMENT_FIELDS | {"image_ref", "image_available_at_source"})),
        "activity_logs.csv": _csv_bytes(events, ["id", "at", "actor_email", "actor_role", "action", "summary", "target_type", "target_id", "details"]),
        "tags.csv": _csv_bytes(tags, ["id", "name", "slug", "color", "description"]) if tags else None,
    }
    files = {k: v for k, v in files.items() if v is not None}
    manifest = {"packageType": "vane-selected-tree-data", "packageId": str(uuid.uuid4()), "schemaVersion": 1,
                "generatedAt": now, "sourceApplication": "VANE", "scope": "selected_trees", "treeCount": len(trees),
                "assessmentCount": len(assessments), "activityLogCount": len(events), "treeIds": ids,
                "tables": {k: {"rows": _csv_row_count(v), "sha256": hashlib.sha256(v).hexdigest()} for k, v in files.items()}}
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("manifest.json", json.dumps(manifest, indent=2).encode())
        for name, data in files.items(): archive.writestr(name, data)
    audit.record(db, actor, "data_transfer.export", f"Exported data for {len(trees)} tree(s)", "tree", None, {"treeCount": len(trees), "assessmentCount": len(assessments), "result": "success"})
    return out.getvalue()


TREE_FIELD_TYPES = {"latitude": float, "longitude": float, "accuracy_meters": float, "altitude_meters": float,
                    "age": int, "yearly_yield": float}
TREE_DATE_FIELDS = {"location_captured_at", "created_at", "updated_at", "archived_at"}
TREE_BOOL_FIELDS = {"archived"}
TREE_LIST_FIELDS = {"tag_ids"}
ASSESSMENT_FIELD_TYPES = {"confidence": float, "model_version": int}
ASSESSMENT_DATE_FIELDS = {"created_at", "completed_at", "updated_at"}
ASSESSMENT_FIELDS = {"assessment_id", "tree_id", "status", "class_id", "class_name", "confidence", "model_name",
                     "model_display_name", "model_version", "error_code", "created_at", "completed_at", "updated_at"}


def read_header(archive: zipfile.ZipFile, name: str) -> list[str]:
    return next(csv.reader(io.StringIO(archive.read(name).decode("utf-8-sig"))), [])


def validate_parsed_package(data: bytes, db: Database) -> None:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        infos = archive.infolist()
        if len(infos) > 10 or sum(x.file_size for x in infos) > MAX_UNCOMPRESSED:
            raise ValueError("Archive size limit exceeded.")
        allowed_files = {"manifest.json", "trees.csv", "assessments.csv", "activity_logs.csv", "tags.csv"}
        if len({x.filename for x in infos}) != len(infos) or any(
            x.filename not in allowed_files or x.is_dir() or x.file_size > MAX_UNCOMPRESSED
            or (x.external_attr >> 16) & 0o170000 == 0o120000
            or (x.compress_size and x.file_size / x.compress_size > 100) for x in infos
        ):
            raise ValueError("Unexpected or unsafe archive entry.")
        if archive.testzip() is not None: raise ValueError("ZIP integrity check failed.")
        manifest = json.loads(archive.read("manifest.json"))
        if manifest.get("packageType") != "vane-selected-tree-data" or manifest.get("schemaVersion") != 1:
            raise ValueError("Unsupported package type or schema version.")
        names = set(archive.namelist()) - {"manifest.json"}
        if not {"trees.csv", "assessments.csv", "activity_logs.csv"}.issubset(names) or set(manifest.get("tables", {})) != names:
            raise ValueError("Manifest files changed or required files are missing.")
        for name, info in manifest["tables"].items():
            if hashlib.sha256(archive.read(name)).hexdigest() != info.get("sha256"): raise ValueError(f"Checksum mismatch in {name}.")
            if info.get("rows", -1) > MAX_ROWS: raise ValueError(f"Too many rows in {name}.")
        if archive.read("manifest.json") and len(archive.read("manifest.json")) > 1024 * 1024:
            raise ValueError("Manifest exceeds its size limit.")
        tree_header, assessment_header = read_header(archive, "trees.csv"), read_header(archive, "assessments.csv")
        log_header = read_header(archive, "activity_logs.csv")
        if len(set(tree_header)) != len(tree_header) or len(set(assessment_header)) != len(assessment_header) or len(set(log_header)) != len(log_header):
            raise ValueError("CSV headers must not contain duplicate columns.")
        if not {"id", "tree_code", "latitude", "longitude", "accuracy_meters", "location_captured_at", "created_at", "updated_at"}.issubset(tree_header):
            raise ValueError("Tree CSV is missing required columns.")
        if not {"assessment_id", "tree_id", "status", "created_at", "updated_at"}.issubset(assessment_header):
            raise ValueError("Assessment CSV is missing required columns.")
        if set(tree_header) - (set(_TREE_FIELDS) | {"image_ref", "image_available_at_source"}):
            raise ValueError("Tree CSV contains unsupported columns.")
        if set(assessment_header) - (ASSESSMENT_FIELDS | {"image_ref", "image_available_at_source"}):
            raise ValueError("Assessment CSV contains unsupported columns.")
        allowed_log_fields = {"id", "at", "actor_email", "actor_role", "action", "summary", "target_type", "target_id", "details"}
        if not allowed_log_fields.issubset(log_header) or set(log_header) - allowed_log_fields:
            raise ValueError("Activity CSV has missing or unsupported columns.")
        trees = list(csv.DictReader(io.StringIO(archive.read("trees.csv").decode("utf-8-sig"))))
        assessments = list(csv.DictReader(io.StringIO(archive.read("assessments.csv").decode("utf-8-sig"))))
        logs = list(csv.DictReader(io.StringIO(archive.read("activity_logs.csv").decode("utf-8-sig"))))
        if any(manifest["tables"][name].get("rows") != len(rows) for name, rows in (("trees.csv", trees), ("assessments.csv", assessments), ("activity_logs.csv", logs))):
            raise ValueError("Manifest row counts do not match the CSV contents.")
        if manifest.get("treeIds") != [row.get("id") for row in trees] or manifest.get("treeCount") != len(trees):
            raise ValueError("Manifest tree identities or count do not match the data.")
        if manifest.get("assessmentCount") != len(assessments) or manifest.get("activityLogCount") != len(logs):
            raise ValueError("Manifest related-record counts do not match the data.")
    if not trees or len(trees) > MAX_ROWS or len(assessments) > MAX_ROWS or len(logs) > MAX_ROWS:
        raise ValueError("Package row limit exceeded or tree table is empty.")
    if len({r.get("id") for r in trees}) != len(trees) or any(not r.get("id") or not r.get("tree_code") for r in trees):
        raise ValueError("Tree IDs are missing or duplicated.")
    for row in trees:
        uuid.UUID(row["id"])
    tree_ids = {row.get("id") for row in trees}
    for tree in trees:
        typed = _typed_row(tree, TREE_FIELD_TYPES, TREE_DATE_FIELDS, TREE_LIST_FIELDS, TREE_BOOL_FIELDS)
        if not typed.get("location_captured_at") or not typed.get("created_at") or not typed.get("updated_at"):
            raise ValueError("Tree timestamps are missing.")
        TreeSyncRequest.model_validate(typed)
    for row in assessments:
        if row.get("tree_id") not in tree_ids: raise ValueError("Assessment parent reference is invalid.")
        uuid.UUID(row["assessment_id"]); uuid.UUID(row["tree_id"])
        typed = _typed_row(row, ASSESSMENT_FIELD_TYPES, ASSESSMENT_DATE_FIELDS, allowed=ASSESSMENT_FIELDS)
        LeafAssessmentSyncRequest.model_validate(typed)
        if typed.get("confidence") is not None and not 0 <= typed["confidence"] <= 1: raise ValueError("Assessment confidence is invalid.")
        if not typed.get("created_at") or not typed.get("updated_at"): raise ValueError("Assessment timestamps are missing.")
    assessment_ids = [row.get("assessment_id") for row in assessments]
    if any(not value for value in assessment_ids) or len(set(assessment_ids)) != len(assessment_ids):
        raise ValueError("Assessment IDs are missing or duplicated.")
    if any(row.get("target_type") != "tree" or row.get("target_id") not in tree_ids for row in logs):
        raise ValueError("Activity log references a missing tree.")
    for row in logs:
        uuid.UUID(row["id"])
        at = datetime.fromisoformat(row["at"].replace("Z", "+00:00"))
        if at.tzinfo is None: raise ValueError("Activity log timestamps must include a timezone.")
        details = json.loads(row["details"] or "{}")
        if not isinstance(details, dict) or len(row.get("details", "")) > 32_000: raise ValueError("Activity log details are invalid or too large.")
    tags = {tag for row in trees for tag in (json.loads(row["tag_ids"]) if row.get("tag_ids") else [])}
    found = {row["id"] for row in db[TAGS].find({"id": {"$in": list(tags)}}, {"_id": False, "id": True})}
    if tags - found: raise ValueError("A referenced tag no longer exists.")


def _typed_row(row: dict[str, str], types: dict[str, type], dates: set[str], lists: set[str] | None = None,
               booleans: set[str] | None = None, allowed: set[str] | None = None) -> dict[str, Any]:
    lists, booleans = lists or set(), booleans or set()
    allowed = allowed or set(_TREE_FIELDS)
    out: dict[str, Any] = {}
    for key, raw in row.items():
        if key not in allowed: continue
        if isinstance(raw, str) and raw.startswith("'") and _formula_like(raw[1:]): raw = raw[1:]
        if raw == "": out[key] = None
        elif key in dates:
            value = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if value.tzinfo is None: raise ValueError(f"{key} must include a timezone.")
            out[key] = value.astimezone(timezone.utc)
        elif key in types:
            value = types[key](raw)
            if isinstance(value, float) and not math.isfinite(value): raise ValueError(f"{key} must be finite.")
            out[key] = value
        elif key in booleans:
            if raw.lower() not in {"true", "false"}: raise ValueError(f"{key} must be true or false.")
            out[key] = raw.lower() == "true"
        elif key in lists:
            value = json.loads(raw)
            if not isinstance(value, list): raise ValueError(f"{key} must be a JSON list.")
            out[key] = value
    # Only explicit supported fields enter documents.
    for key in allowed:
        if key not in out and key in row and key not in types and key not in dates and key not in lists and key not in booleans:
            raw = row[key]
            if isinstance(raw, str) and raw.startswith("'") and _formula_like(raw[1:]): raw = raw[1:]
            out[key] = raw or None
    if "tree_code" in row: out["tree_code"] = row["tree_code"].strip().upper()
    if "id" in row: out["id"] = row["id"]
    return out


async def validate_upload(upload: UploadFile, db: Database, actor: dict[str, Any]) -> dict:
    data = await upload.read(MAX_UPLOAD + 1)
    try:
        if len(data) > MAX_UPLOAD: raise ApiError(413, "IMPORT_TOO_LARGE", "The package exceeds the 20 MB upload limit.")
        validate_parsed_package(data, db)
        archive = zipfile.ZipFile(io.BytesIO(data))
        infos = archive.infolist()
        if len(infos) > 10 or sum(x.file_size for x in infos) > MAX_UNCOMPRESSED: raise ValueError("Archive size limit exceeded.")
        if len({x.filename for x in infos}) != len(infos) or any(x.compress_size and x.file_size / x.compress_size > 100 for x in infos): raise ValueError("Duplicate archive paths or unsafe compression ratio.")
        if archive.testzip() is not None: raise ValueError("ZIP integrity check failed.")
        allowed = {"manifest.json", "trees.csv", "assessments.csv", "activity_logs.csv", "tags.csv"}
        if any(x.filename not in allowed or x.is_dir() or x.file_size > MAX_UNCOMPRESSED or (x.external_attr >> 16) & 0o170000 == 0o120000 for x in infos): raise ValueError("Unexpected archive entry.")
        if "manifest.json" not in archive.namelist() or "trees.csv" not in archive.namelist(): raise ValueError("Required files are missing.")
        manifest = json.loads(archive.read("manifest.json"))
        if len(archive.read("manifest.json")) > 1024 * 1024: raise ValueError("Manifest exceeds its size limit.")
        if manifest.get("packageType") != "vane-selected-tree-data" or manifest.get("schemaVersion") != 1: raise ValueError("Unsupported package type or schema version.")
        package_names = set(archive.namelist()) - {"manifest.json"}
        if set(manifest.get("tables", {})) != package_names: raise ValueError("Manifest file list does not match the package contents.")
        for name, meta in manifest.get("tables", {}).items():
            if name not in allowed or hashlib.sha256(archive.read(name)).hexdigest() != meta.get("sha256"): raise ValueError(f"Package checksum mismatch: {name}.")
            if not isinstance(meta.get("rows"), int) or meta["rows"] < 0 or meta["rows"] > MAX_ROWS: raise ValueError(f"Invalid row count for {name}.")
        def read(name):
            if name not in archive.namelist(): return []
            return list(csv.DictReader(io.StringIO(archive.read(name).decode("utf-8-sig"))))
        trees, assessments, logs = read("trees.csv"), read("assessments.csv"), read("activity_logs.csv")
        if not trees or len(trees) > MAX_ROWS or len(assessments) > MAX_ROWS or len(logs) > MAX_ROWS or any(not r.get("id") or not r.get("tree_code") for r in trees): raise ValueError("Tree ID and Tree Code are required, and each table is limited to 10,000 rows.")
        if "activity_logs.csv" not in archive.namelist(): raise ValueError("Activity CSV is required, even when empty.")
        required_tree = {"id", "tree_code", "latitude", "longitude", "accuracy_meters", "location_captured_at", "created_at", "updated_at"}
        if not required_tree.issubset(set(read_header(archive, "trees.csv"))): raise ValueError("Tree CSV is missing required columns.")
        required_assessment = {"assessment_id", "tree_id", "status", "created_at", "updated_at"}
        if not required_assessment.issubset(set(read_header(archive, "assessments.csv"))): raise ValueError("Assessment CSV is missing required columns.")
        if set(read_header(archive, "trees.csv")) - (set(_TREE_FIELDS) | {"image_ref", "image_available_at_source"}): raise ValueError("Tree CSV contains unsupported columns.")
        if set(read_header(archive, "assessments.csv")) - (ASSESSMENT_FIELDS | {"image_ref", "image_available_at_source"}): raise ValueError("Assessment CSV contains unsupported columns.")
        ids = [r["id"] for r in trees]
        if len(set(ids)) != len(ids): raise ValueError("Duplicate tree IDs in package.")
        for value in ids: uuid.UUID(value)
        for row in trees:
            typed = _typed_row(row, TREE_FIELD_TYPES, TREE_DATE_FIELDS, TREE_LIST_FIELDS, TREE_BOOL_FIELDS)
            if not typed.get("location_captured_at") or not typed.get("created_at") or not typed.get("updated_at"): raise ValueError(f"Tree {row['id']} is missing required timestamps.")
            TreeSyncRequest.model_validate(typed)
            for key, low, high in (("latitude", -90, 90), ("longitude", -180, 180)):
                if row.get(key):
                    n = float(row[key])
                    if not math.isfinite(n) or not low <= n <= high: raise ValueError("Invalid coordinates.")
        known = set(ids)
        assessment_ids = [r.get("assessment_id") for r in assessments]
        if any(not x for x in assessment_ids) or len(set(assessment_ids)) != len(assessment_ids): raise ValueError("Missing or duplicate assessment IDs.")
        if any(r.get("tree_id") not in known for r in assessments): raise ValueError("Assessment references a missing tree.")
        for row in assessments:
            uuid.UUID(row["assessment_id"]); uuid.UUID(row["tree_id"])
            typed = _typed_row(row, ASSESSMENT_FIELD_TYPES, ASSESSMENT_DATE_FIELDS, allowed=ASSESSMENT_FIELDS)
            LeafAssessmentSyncRequest.model_validate(typed)
            if typed.get("confidence") is not None and not 0 <= typed["confidence"] <= 1: raise ValueError("Assessment confidence must be between 0 and 1.")
            if not typed.get("created_at") or not typed.get("updated_at"): raise ValueError("Assessment timestamps are required.")
        if any(r.get("target_type") != "tree" or r.get("target_id") not in known for r in logs): raise ValueError("Activity log references an unrelated tree.")
        for name, records in (("trees.csv", trees), ("assessments.csv", assessments), ("activity_logs.csv", logs)):
            if manifest["tables"][name].get("rows") != len(records): raise ValueError(f"Manifest row count does not match {name}.")
        tag_ids = {tag for row in trees for tag in (json.loads(row["tag_ids"]) if row.get("tag_ids") else [])}
        existing_tags = {x["id"] for x in db[TAGS].find({"id": {"$in": list(tag_ids)}}, {"_id": False, "id": True})}
        if tag_ids - existing_tags: raise ValueError("Package references tags that do not exist in this VANE installation.")
        token = secrets.token_urlsafe(32)
        bucket = GridFS(db, collection="data_transfer_stages")
        # GridFS stores large staged packages in chunks and survives worker restarts.
        db[STAGES].create_index("expires_at", name="data_transfer_stage_expiry")
        db[STAGES].create_index("token_hash", unique=True, name="data_transfer_stage_token")
        cleanup_expired_stages(db)
        file_id = bucket.put(data, filename=f"stage-{token}.zip", metadata={"sha256": hashlib.sha256(data).hexdigest()})
        now = datetime.now(timezone.utc)
        db[STAGES].insert_one({"token_hash": hashlib.sha256(token.encode()).hexdigest(), "file_id": file_id,
                               "sha256": hashlib.sha256(data).hexdigest(), "created_by": actor["email"],
                               "created_at": now, "expires_at": now + timedelta(minutes=30)})
        existing = {x["id"]: x for x in db[TREES].find({"id": {"$in": ids}}, {"_id": False})}
        code_rows = {x["tree_code_normalized"] for x in db[TREES].find({"tree_code_normalized": {"$in": [r["tree_code"].strip().upper() for r in trees]}}, {"_id": False, "tree_code_normalized": True})}
        rows = [{"id": r["id"], "tree_code": r["tree_code"], "outcome": "duplicate" if r["id"] in existing and existing[r["id"]].get("tree_code_normalized") == r["tree_code"].strip().upper() else "conflict" if r["id"] in existing or r["tree_code"].strip().upper() in code_rows else "create"} for r in trees]
        counts = {"trees": len(trees), "assessments": len(assessments), "activityLogs": len(logs), "create": sum(x["outcome"] == "create" for x in rows), "duplicate": sum(x["outcome"] == "duplicate" for x in rows), "conflict": sum(x["outcome"] == "conflict" for x in rows)}
        audit.record(db, actor, "data_transfer.import.validate", "Validated selected tree data package", "import", None, {**counts, "result": "success"})
        return {"stageToken": token, "counts": counts, "rows": rows}
    except ApiError as exc:
        audit.record(db, actor, "data_transfer.import.validation_failed", "Selected tree data package validation failed", "import", None, {"errorCode": exc.code, "result": "failed"})
        raise
    except Exception as exc:
        audit.record(db, actor, "data_transfer.import.validation_failed", "Selected tree data package validation failed", "import", None, {"errorCode": "IMPORT_INVALID", "result": "failed"})
        raise ApiError(422, "IMPORT_INVALID", f"The package could not be validated: {str(exc)[:180]}") from None


def _recover_operation(db: Database, op_id: str) -> None:
    db[TREES].delete_many({"_data_transfer_import_id": op_id})
    db[LEAF_ASSESSMENTS].delete_many({"_data_transfer_import_id": op_id})
    db[IMPORT_OPERATIONS].update_one({"id": op_id}, {"$set": {"status": "ROLLED_BACK", "finished_at": datetime.now(timezone.utc)}})


def cleanup_expired_stages(db: Database) -> None:
    bucket = GridFS(db, collection="data_transfer_stages")
    expired = list(db[STAGES].find({"expires_at": {"$lte": datetime.now(timezone.utc)}}))
    for stage in expired:
        try: bucket.delete(stage["file_id"])
        except Exception: pass
        db[STAGES].delete_one({"_id": stage["_id"]})


def recover_interrupted_imports(db: Database) -> None:
    for operation in db[IMPORT_OPERATIONS].find({"status": "RUNNING"}, {"id": True}):
        _recover_operation(db, operation["id"])


def commit_import(db: Database, token: str, actor: dict) -> dict:
    stage = db[STAGES].find_one({"token_hash": hashlib.sha256(token.encode()).hexdigest()})
    now = datetime.now(timezone.utc)
    if stage is None or stage["expires_at"] <= now:
        if stage is not None:
            try: GridFS(db, collection="data_transfer_stages").delete(stage["file_id"])
            except Exception: pass
            db[STAGES].delete_one({"_id": stage["_id"]})
        raise ApiError(410, "IMPORT_STAGE_EXPIRED", "The validated import stage expired. Upload and validate the package again.")
    if stage["created_by"] != actor.get("email"):
        raise ApiError(403, "IMPORT_STAGE_OWNER_REQUIRED", "Validate the package under your Super Admin account before committing it.")
    bucket = GridFS(db, collection="data_transfer_stages")
    data = bucket.get(stage["file_id"]).read()
    if hashlib.sha256(data).hexdigest() != stage["sha256"]:
        raise ApiError(422, "IMPORT_STAGE_CORRUPT", "Staged package integrity check failed.")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            trees = list(csv.DictReader(io.StringIO(archive.read("trees.csv").decode("utf-8-sig"))))
            assessments = list(csv.DictReader(io.StringIO(archive.read("assessments.csv").decode("utf-8-sig"))))
            logs = list(csv.DictReader(io.StringIO(archive.read("activity_logs.csv").decode("utf-8-sig"))))
        # Re-run all package checks, including current tag references, before writes.
        validate_parsed_package(data, db)
    except Exception as exc:
        raise ApiError(422, "IMPORT_INVALID", f"Staged package revalidation failed: {str(exc)[:160]}") from None
    op_id = str(uuid.uuid4())
    db[IMPORT_OPERATIONS].insert_one({"id": op_id, "status": "RUNNING", "actor": actor["email"], "created_at": now})
    created = skipped = assessment_count = 0
    conflicts: list[dict[str, str]] = []
    try:
        existing = {x["id"]: x for x in db[TREES].find({"id": {"$in": [r["id"] for r in trees]}}, {"_id": False})}
        codes = {x["tree_code_normalized"]: x for x in db[TREES].find({"tree_code_normalized": {"$in": [r["tree_code"].strip().upper() for r in trees]}}, {"_id": False})}
        imported_ids = set()
        for row in trees:
            tree_id = row["id"]
            code = row["tree_code"].strip().upper()
            if tree_id in existing:
                if existing[tree_id].get("tree_code_normalized") == code: skipped += 1
                else: conflicts.append({"id": tree_id, "reason": "TREE_ID_CONFLICT"})
                continue
            if code in codes:
                conflicts.append({"id": tree_id, "reason": "TREE_CODE_CONFLICT"}); continue
            doc = _typed_row(row, TREE_FIELD_TYPES, TREE_DATE_FIELDS, TREE_LIST_FIELDS, TREE_BOOL_FIELDS)
            doc.update({"tree_code": code, "tree_code_normalized": code, "server_version": tree_repository.next_server_version(db),
                        "server_updated_at": datetime.now(timezone.utc), "created_by": actor["email"], "updated_by": actor["email"],
                        "_data_transfer_import_id": op_id})
            tree_repository.insert(db, doc)
            imported_ids.add(tree_id); created += 1
        valid_tree_ids = imported_ids | set(existing)
        for row in assessments:
            aid = row.get("assessment_id")
            if leaf_assessment_repository.find_by_id(db, aid): continue
            if row.get("tree_id") not in valid_tree_ids: continue
            doc = _typed_row(row, ASSESSMENT_FIELD_TYPES, ASSESSMENT_DATE_FIELDS, allowed=ASSESSMENT_FIELDS)
            doc.update({"image_path": None, "server_version": leaf_assessment_repository.next_server_version(db),
                        "server_updated_at": datetime.now(timezone.utc), "_data_transfer_import_id": op_id})
            leaf_assessment_repository.insert(db, doc); assessment_count += 1
        result = {"created": created, "skipped": skipped, "conflicts": conflicts, "assessments": assessment_count,
                  "activityLogsReviewed": len(logs)}
        db[IMPORT_OPERATIONS].update_one({"id": op_id}, {"$set": {"status": "COMPLETE", "finished_at": datetime.now(timezone.utc), "result": result}})
        try:
            db[TREES].update_many({"_data_transfer_import_id": op_id}, {"$unset": {"_data_transfer_import_id": ""}})
            db[LEAF_ASSESSMENTS].update_many({"_data_transfer_import_id": op_id}, {"$unset": {"_data_transfer_import_id": ""}})
        except Exception: pass  # COMPLETE journal is authoritative; cleanup can be reconciled later.
        audit.record(db, actor, "data_transfer.import", f"Imported {created} tree(s)", "import", op_id, {**result, "result": "partial" if conflicts else "success"})
        try:
            db[STAGES].delete_one({"_id": stage["_id"]}); bucket.delete(stage["file_id"])
        except Exception: pass
        return result
    except Exception:
        _recover_operation(db, op_id)
        audit.record(db, actor, "data_transfer.import.failed", "Import failed and operation-owned inserts were rolled back", "import", op_id,
                     {"createdBeforeFailure": created, "assessmentsBeforeFailure": assessment_count, "result": "rolled_back"})
        raise ApiError(500, "IMPORT_ROLLED_BACK", "Import failed. New records from this operation were rolled back; existing records were not changed.") from None


def cancel_stage(db: Database, token: str, actor: dict) -> None:
    stage = db[STAGES].find_one({"token_hash": hashlib.sha256(token.encode()).hexdigest()})
    if not stage:
        return
    if stage.get("created_by") != actor.get("email"):
        raise ApiError(403, "IMPORT_STAGE_OWNER_REQUIRED", "Only the administrator who validated this package can discard it.")
    try: GridFS(db, collection="data_transfer_stages").delete(stage["file_id"])
    finally: db[STAGES].delete_one({"_id": stage["_id"]})
    audit.record(db, actor, "data_transfer.import.cancel", "Discarded staged tree data package", "import", None, {"result": "cancelled"})
