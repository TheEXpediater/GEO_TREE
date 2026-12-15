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


TREE_FIELD_TYPES = {"latitude": float, "longitude": float, "accuracy_meters": float, "altitude_meters": float,
                    "age": int, "yearly_yield": float}
TREE_DATE_FIELDS = {"location_captured_at", "created_at", "updated_at", "archived_at"}
TREE_BOOL_FIELDS = {"archived"}
TREE_LIST_FIELDS = {"tag_ids"}
ASSESSMENT_FIELD_TYPES = {"confidence": float, "model_version": int}
ASSESSMENT_DATE_FIELDS = {"created_at", "completed_at", "updated_at"}
ASSESSMENT_FIELDS = {"assessment_id", "tree_id", "status", "class_id", "class_name", "confidence", "model_name",
                     "model_display_name", "model_version", "error_code", "created_at", "completed_at", "updated_at"}

TREE_COLUMNS = [*list(_TREE_FIELDS), "image_ref", "image_available_at_source"]
ASSESSMENT_COLUMNS = sorted(ASSESSMENT_FIELDS | {"image_ref", "image_available_at_source"})
LOG_COLUMNS = ["id", "at", "actor_email", "actor_role", "action", "summary", "target_type", "target_id", "details"]
TAG_COLUMNS = ["id", "name", "slug", "color", "description"]
MAX_XLSX_CELL = 32_000


def _collect_export(db: Database, ids: list[str]) -> dict[str, Any]:
    """Load the selected trees with their related assessments, activity entries and tags."""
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
    safe_assessments = [{k: v for k, v in row.items() if k not in {"_id", "image_path", "created_by", "updated_by", "server_version", "server_updated_at"}} for row in assessments]
    safe_trees = [{**row, "image_ref": row.get("id") if row.get("image_path") else None, "image_available_at_source": bool(row.get("image_path"))} for row in trees]
    for row in safe_trees: row.pop("image_path", None)
    safe_assessments = [{**row, "image_ref": row.get("assessment_id") if source.get("image_path") else None,
                         "image_available_at_source": bool(source.get("image_path"))} for row, source in zip(safe_assessments, assessments)]
    return {"ids": ids, "trees": safe_trees, "assessments": safe_assessments, "events": events, "tags": tags,
            "now": datetime.now(timezone.utc).isoformat()}


def export_date() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _audit_export(db: Database, actor: dict, data: dict[str, Any], fmt: str) -> None:
    audit.record(db, actor, "data_transfer.export", f"Exported data for {len(data['trees'])} tree(s)", "tree", None,
                 {"treeCount": len(data["trees"]), "assessmentCount": len(data["assessments"]), "format": fmt,
                  "result": "success"})


def export_package(db: Database, ids: list[str], actor: dict) -> bytes:
    data = _collect_export(db, ids)
    files = {
        "trees.csv": _csv_bytes(data["trees"], TREE_COLUMNS),
        "assessments.csv": _csv_bytes(data["assessments"], ASSESSMENT_COLUMNS),
        "activity_logs.csv": _csv_bytes(data["events"], LOG_COLUMNS),
        "tags.csv": _csv_bytes(data["tags"], TAG_COLUMNS) if data["tags"] else None,
    }
    files = {k: v for k, v in files.items() if v is not None}
    manifest = {"packageType": "vane-selected-tree-data", "packageId": str(uuid.uuid4()), "schemaVersion": 1,
                "generatedAt": data["now"], "sourceApplication": "VANE", "scope": "selected_trees",
                "treeCount": len(data["trees"]), "assessmentCount": len(data["assessments"]),
                "activityLogCount": len(data["events"]), "treeIds": ids,
                "tables": {k: {"rows": _csv_row_count(v), "sha256": hashlib.sha256(v).hexdigest()} for k, v in files.items()}}
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("manifest.json", json.dumps(manifest, indent=2).encode())
        for name, blob in files.items(): archive.writestr(name, blob)
    _audit_export(db, actor, data, "zip")
    return out.getvalue()


def _xlsx_value(value: Any) -> Any:
    if isinstance(value, datetime): return value.isoformat()
    if isinstance(value, bool): return "true" if value else "false"
    if isinstance(value, (dict, list)): return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    if isinstance(value, str) and _formula_like(value): return "'" + value
    return value


def _write_sheet(sheet, columns: list[str], rows: list[dict]) -> None:
    sheet.append(columns)
    for row in rows:
        sheet.append([_xlsx_value(row.get(column)) for column in columns])


def export_workbook(db: Database, ids: list[str], actor: dict) -> bytes:
    """Excel-compatible workbook: one sheet per table, stable IDs keep the one-to-many links."""
    from openpyxl import Workbook

    data = _collect_export(db, ids)
    workbook = Workbook()
    manifest_sheet = workbook.active
    manifest_sheet.title = "Manifest"
    manifest_sheet.append(["Key", "Value"])
    header = {
        "packageType": "vane-selected-tree-data", "schemaVersion": 1, "packageId": str(uuid.uuid4()),
        "generatedAt": data["now"], "sourceApplication": "VANE", "scope": "selected_trees",
        "treeCount": len(data["trees"]), "assessmentCount": len(data["assessments"]),
        "activityLogCount": len(data["events"]), "tagCount": len(data["tags"]),
        "sheets": "Trees,Assessments,ActivityLogs,Tags",
    }
    for key, value in header.items():
        manifest_sheet.append([key, _xlsx_value(value)])
    # Tree identities stay in one cell each so the manifest cannot be confused with the data sheets.
    for tree_id in ids:
        manifest_sheet.append(["treeId", tree_id])
    _write_sheet(workbook.create_sheet("Trees"), TREE_COLUMNS, data["trees"])
    _write_sheet(workbook.create_sheet("Assessments"), ASSESSMENT_COLUMNS, data["assessments"])
    _write_sheet(workbook.create_sheet("ActivityLogs"), LOG_COLUMNS, data["events"])
    _write_sheet(workbook.create_sheet("Tags"), TAG_COLUMNS, data["tags"])
    out = io.BytesIO()
    workbook.save(out)
    _audit_export(db, actor, data, "xlsx")
    return out.getvalue()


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


def _package_kind(filename: str) -> str:
    name = (filename or "").lower()
    if name.endswith(".xlsx"): return "xlsx"
    if name.endswith(".zip"): return "zip"
    raise ApiError(415, "IMPORT_FORMAT_UNSUPPORTED", "Choose a VANE .xlsx workbook or .zip data package.")


def _cell_text(value: Any) -> str:
    """Workbook cell to text, so typed rows are parsed exactly like the CSV package."""
    if value is None: return ""
    if isinstance(value, datetime): return value.isoformat()
    if isinstance(value, bool): return "true" if value else "false"
    if isinstance(value, float) and value.is_integer(): return str(int(value))
    return str(value).strip()


def _sheet_rows(sheet) -> tuple[list[str], list[dict[str, str]]]:
    rows = sheet.iter_rows(values_only=True)
    header = [_cell_text(value) for value in next(rows, ())]
    if not header or any(not name for name in header): raise ValueError(f"Sheet {sheet.title} needs a header row.")
    if len(set(header)) != len(header): raise ValueError(f"Sheet {sheet.title} has duplicate columns.")
    out: list[dict[str, str]] = []
    for row in rows:
        values = [_cell_text(value) for value in row]
        if not any(values): continue
        out.append({key: values[index] if index < len(values) else "" for index, key in enumerate(header)})
        if len(out) > MAX_ROWS: raise ValueError(f"Sheet {sheet.title} exceeds the {MAX_ROWS} row limit.")
    return header, out


def _parse_xlsx_package(data: bytes) -> dict[str, Any]:
    """Read a VANE workbook into the same record shape the ZIP package produces."""
    from openpyxl import load_workbook

    try:
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception:
        raise ValueError("The workbook could not be opened. Save it as .xlsx and try again.") from None
    try:
        missing = {"Manifest", "Trees", "Assessments", "ActivityLogs"} - set(workbook.sheetnames)
        if missing: raise ValueError(f"Workbook is missing the {', '.join(sorted(missing))} sheet(s).")
        manifest: dict[str, Any] = {}
        tree_ids: list[str] = []
        for pair in workbook["Manifest"].iter_rows(min_row=2, values_only=True):
            key = _cell_text(pair[0] if pair else "")
            value = _cell_text(pair[1] if pair and len(pair) > 1 else "")
            if not key: continue
            if key == "treeId": tree_ids.append(value)
            else: manifest[key] = value
        if manifest.get("packageType") != "vane-selected-tree-data": raise ValueError("Unsupported package type in the Manifest sheet.")
        if manifest.get("schemaVersion") != "1": raise ValueError("Unsupported package schema version in the Manifest sheet.")
        manifest["treeIds"] = tree_ids
        trees_header, trees = _sheet_rows(workbook["Trees"])
        assessments_header, assessments = _sheet_rows(workbook["Assessments"])
        logs_header, logs = _sheet_rows(workbook["ActivityLogs"])
        tags = _sheet_rows(workbook["Tags"])[1] if "Tags" in workbook.sheetnames else []
    finally:
        workbook.close()
    if not {"id", "tree_code", "latitude", "longitude", "accuracy_meters", "location_captured_at", "created_at", "updated_at"}.issubset(trees_header):
        raise ValueError("Trees sheet is missing required columns.")
    if not {"assessment_id", "tree_id", "status", "created_at", "updated_at"}.issubset(assessments_header):
        raise ValueError("Assessments sheet is missing required columns.")
    if set(trees_header) - (set(_TREE_FIELDS) | {"image_ref", "image_available_at_source"}):
        raise ValueError("Trees sheet contains unsupported columns.")
    if set(assessments_header) - (ASSESSMENT_FIELDS | {"image_ref", "image_available_at_source"}):
        raise ValueError("Assessments sheet contains unsupported columns.")
    if set(logs_header) != set(LOG_COLUMNS):
        raise ValueError("ActivityLogs sheet has missing or unsupported columns.")
    if manifest["treeIds"] != [row.get("id") for row in trees] or manifest.get("treeCount") != str(len(trees)):
        raise ValueError("Manifest tree identities or count do not match the Trees sheet.")
    if manifest.get("assessmentCount") != str(len(assessments)) or manifest.get("activityLogCount") != str(len(logs)):
        raise ValueError("Manifest related-record counts do not match the data sheets.")
    return {"manifest": manifest, "trees": trees, "assessments": assessments, "logs": logs, "tags": tags}


def _read_zip_package(data: bytes) -> dict[str, Any]:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        def read(name: str) -> list[dict[str, str]]:
            return list(csv.DictReader(io.StringIO(archive.read(name).decode("utf-8-sig"))))
        return {"trees": read("trees.csv"), "assessments": read("assessments.csv"), "logs": read("activity_logs.csv")}


def _validate_records(trees: list[dict[str, str]], assessments: list[dict[str, str]], logs: list[dict[str, str]], db: Database) -> None:
    """Record-level checks shared by the workbook import and the CSV package import."""
    if not trees or len(trees) > MAX_ROWS or len(assessments) > MAX_ROWS or len(logs) > MAX_ROWS:
        raise ValueError("Tree data is empty or a table row limit was exceeded.")
    ids = [row.get("id") for row in trees]
    if any(not value for value in ids) or len(set(ids)) != len(ids): raise ValueError("Tree IDs are missing or duplicated.")
    for row in trees:
        if not row.get("tree_code"): raise ValueError("Every tree needs a Tree Code.")
        uuid.UUID(row["id"])
        typed = _typed_row(row, TREE_FIELD_TYPES, TREE_DATE_FIELDS, TREE_LIST_FIELDS, TREE_BOOL_FIELDS)
        if not typed.get("location_captured_at") or not typed.get("created_at") or not typed.get("updated_at"):
            raise ValueError(f"Tree {row['id']} is missing required timestamps.")
        TreeSyncRequest.model_validate(typed)
        for key, low, high in (("latitude", -90, 90), ("longitude", -180, 180)):
            if row.get(key):
                number = float(row[key])
                if not math.isfinite(number) or not low <= number <= high: raise ValueError("Invalid coordinates.")
    known = set(ids)
    assessment_ids = [row.get("assessment_id") for row in assessments]
    if any(not value for value in assessment_ids) or len(set(assessment_ids)) != len(assessment_ids):
        raise ValueError("Assessment IDs are missing or duplicated.")
    if any(row.get("tree_id") not in known for row in assessments):
        raise ValueError("Assessment references a missing tree.")
    for row in assessments:
        uuid.UUID(row["assessment_id"]); uuid.UUID(row["tree_id"])
        typed = _typed_row(row, ASSESSMENT_FIELD_TYPES, ASSESSMENT_DATE_FIELDS, allowed=ASSESSMENT_FIELDS)
        LeafAssessmentSyncRequest.model_validate(typed)
        if typed.get("confidence") is not None and not 0 <= typed["confidence"] <= 1:
            raise ValueError("Assessment confidence must be between 0 and 1.")
        if not typed.get("created_at") or not typed.get("updated_at"): raise ValueError("Assessment timestamps are required.")
    if any(row.get("target_type") != "tree" or row.get("target_id") not in known for row in logs):
        raise ValueError("Activity log references an unrelated tree.")
    for row in logs:
        uuid.UUID(row["id"])
        at = datetime.fromisoformat(row["at"].replace("Z", "+00:00"))
        if at.tzinfo is None: raise ValueError("Activity log timestamps must include a timezone.")
        if len(row.get("details", "")) > MAX_XLSX_CELL: raise ValueError("Activity log details are too large.")
    tag_ids = {tag for row in trees for tag in (json.loads(row["tag_ids"]) if row.get("tag_ids") else [])}
    found = {row["id"] for row in db[TAGS].find({"id": {"$in": list(tag_ids)}}, {"_id": False, "id": True})}
    if tag_ids - found: raise ValueError("Package references tags that do not exist in this VANE installation.")


def _stage_package(db: Database, data: bytes, kind: str, actor: dict[str, Any]) -> str:
    token = secrets.token_urlsafe(32)
    bucket = GridFS(db, collection="data_transfer_stages")
    # GridFS stores large staged packages in chunks and survives worker restarts.
    db[STAGES].create_index("expires_at", name="data_transfer_stage_expiry")
    db[STAGES].create_index("token_hash", unique=True, name="data_transfer_stage_token")
    cleanup_expired_stages(db)
    file_id = bucket.put(data, filename=f"stage-{token}.{kind}", metadata={"sha256": hashlib.sha256(data).hexdigest()})
    now = datetime.now(timezone.utc)
    db[STAGES].insert_one({"token_hash": hashlib.sha256(token.encode()).hexdigest(), "file_id": file_id,
                           "sha256": hashlib.sha256(data).hexdigest(), "kind": kind, "created_by": actor["email"],
                           "created_at": now, "expires_at": now + timedelta(minutes=30)})
    return token


def _preview(db: Database, trees: list[dict], assessments: list[dict], logs: list[dict]) -> tuple[list[dict], dict]:
    existing = {row["id"]: row for row in db[TREES].find({"id": {"$in": [r["id"] for r in trees]}}, {"_id": False})}
    code_rows = {row["tree_code_normalized"] for row in db[TREES].find(
        {"tree_code_normalized": {"$in": [r["tree_code"].strip().upper() for r in trees]}}, {"_id": False, "tree_code_normalized": True})}
    rows = [{"id": row["id"], "tree_code": row["tree_code"],
             "outcome": "duplicate" if row["id"] in existing and existing[row["id"]].get("tree_code_normalized") == row["tree_code"].strip().upper()
             else "conflict" if row["id"] in existing or row["tree_code"].strip().upper() in code_rows else "create"} for row in trees]
    counts = {"trees": len(trees), "assessments": len(assessments), "activityLogs": len(logs),
              "create": sum(row["outcome"] == "create" for row in rows),
              "duplicate": sum(row["outcome"] == "duplicate" for row in rows),
              "conflict": sum(row["outcome"] == "conflict" for row in rows)}
    return rows, counts


async def validate_upload(upload: UploadFile, db: Database, actor: dict[str, Any]) -> dict:
    data = await upload.read(MAX_UPLOAD + 1)
    kind = _package_kind(upload.filename or "")
    try:
        if len(data) > MAX_UPLOAD: raise ApiError(413, "IMPORT_TOO_LARGE", "The package exceeds the 20 MB upload limit.")
        if kind == "xlsx":
            package = _parse_xlsx_package(data)
            _validate_records(package["trees"], package["assessments"], package["logs"], db)
        else:
            validate_parsed_package(data, db)
            package = _read_zip_package(data)
        token = _stage_package(db, data, kind, actor)
        rows, counts = _preview(db, package["trees"], package["assessments"], package["logs"])
        audit.record(db, actor, "data_transfer.import.validate", "Validated selected tree data package", "import", None, {**counts, "format": kind, "result": "success"})
        return {"stageToken": token, "counts": counts, "rows": rows, "format": kind}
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
        # Re-run all package checks, including current tag references, before writes.
        if stage.get("kind") == "xlsx":
            package = _parse_xlsx_package(data)
            _validate_records(package["trees"], package["assessments"], package["logs"], db)
        else:
            validate_parsed_package(data, db)
            package = _read_zip_package(data)
        trees, assessments, logs = package["trees"], package["assessments"], package["logs"]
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
