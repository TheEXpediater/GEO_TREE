"""End-to-end check of the four VANE modules against the LOCAL backend.

Safety:
- Creates one temporary Admin account with a random password, then deletes it.
- Creates one field note and one maintenance plan on one existing tree, then deletes both.
- Reads only existing tree/assessment data.
- Prints status codes and counts, never passwords or tokens.

Run inside the backend container:
    docker cp scripts/verify_local_api.py geo-tree-backend:/tmp/verify_local_api.py
    docker exec geo-tree-backend python /tmp/verify_local_api.py
"""
from __future__ import annotations

import json
import secrets
import sys
import urllib.error
import urllib.request
import uuid

sys.path.insert(0, "/app")

from pymongo import MongoClient  # noqa: E402

from app.core.auth.security import hash_password  # noqa: E402

BASE = "http://127.0.0.1:8000"
EMAIL = "vane.local.check@example.test"
PASSWORD = "Tmp-" + secrets.token_urlsafe(12)
RESULTS: list[tuple[str, str, str]] = []


def record(name: str, ok: bool, detail: str) -> None:
    RESULTS.append((name, "PASS" if ok else "FAIL", detail))


def call(method: str, path: str, token: str | None = None, body=None, raw: bytes | None = None,
         content_type: str = "application/json") -> tuple[int, bytes]:
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(BASE + path, data=data, method=method)
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    if data is not None:
        req.add_header("Content-Type", content_type)
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def multipart(field: str, filename: str, content: bytes, content_type: str) -> tuple[bytes, str]:
    boundary = "----vane" + uuid.uuid4().hex
    body = b"".join([
        f"--{boundary}\r\n".encode(),
        f'Content-Disposition: form-data; name="{field}"; filename="{filename}"\r\n'.encode(),
        f"Content-Type: {content_type}\r\n\r\n".encode(),
        content,
        f"\r\n--{boundary}--\r\n".encode(),
    ])
    return body, f"multipart/form-data; boundary={boundary}"


def main() -> int:
    client = MongoClient("mongodb://mongodb:27017", serverSelectionTimeoutMS=10000)
    db = client["geo_tree"]
    user_id = None
    note_id = None
    plan_id = None
    try:
        db.users.delete_many({"email": EMAIL})
        inserted = db.users.insert_one({
            "email": EMAIL,
            "password_hash": hash_password(PASSWORD),
            "display_name": "VANE local check",
            "role": "SUPER_ADMIN",
            "status": "ACTIVE",
        })
        user_id = inserted.inserted_id

        status, payload = call("POST", "/api/v1/auth/login", body={"email": EMAIL, "password": PASSWORD, "platform": "web"})
        if status != 200:
            record("auth login", False, f"status {status}")
            return 1
        data = json.loads(payload)
        token = data.get("access_token") or data.get("accessToken")
        record("auth login", bool(token), "200 token issued")

        status, payload = call("GET", "/api/v1/admin/trees?page=1&pageSize=1", token)
        items = json.loads(payload).get("items", []) if status == 200 else []
        if not items:
            record("tree fixture", False, f"list status {status}, no items")
            return 1
        tree_id = items[0]["id"]
        record("tree fixture", True, f"using existing tree {items[0]['treeCode']}")

        polygon = [[120.6930, 15.2170], [120.6930, 15.2190], [120.6960, 15.2190], [120.6930, 15.2170]]
        status, payload = call("POST", "/api/v1/admin/assessment-reports/area/count", token, {"scope": "area", "polygon": polygon})
        record("assessment report area count", status == 200, f"status {status} {payload[:80]!r}")

        status, payload = call("POST", "/api/v1/admin/assessment-reports/preview", token, {"scope": "selected", "treeIds": [tree_id]})
        detail = f"status {status}"
        if status == 200:
            report = json.loads(payload)
            detail += f", trees={report.get('treeCount')}, counts={report.get('assessmentCounts')}"
        record("assessment report preview", status == 200, detail)

        status, xlsx = call("POST", "/api/v1/admin/data-transfer/exports/trees", token, {"treeIds": [tree_id], "format": "xlsx"})
        is_zip = xlsx[:2] == b"PK"
        record("excel export", status == 200 and is_zip, f"status {status}, xlsx={is_zip}, bytes={len(xlsx)}")

        if status == 200 and is_zip:
            body, ctype = multipart("file", "vane_check.xlsx", xlsx,
                                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            status, payload = call("POST", "/api/v1/admin/data-transfer/imports/validate", token, raw=body, content_type=ctype)
            detail = f"status {status}"
            if status == 200:
                staged = json.loads(payload)
                stage_token = staged.get("stageToken")
                detail += f", stage={bool(stage_token)}, trees={staged.get('treeCount')}, conflicts={staged.get('conflicts')}"
                record("import validate", True, detail)
                if stage_token:
                    status2, _ = call("POST", "/api/v1/admin/data-transfer/imports/cancel", token, {"stageToken": stage_token})
                    record("import cancel (stage cleanup)", status2 == 200, f"status {status2}")
            else:
                record("import validate", False, detail + " " + payload[:160].decode("utf-8", "replace"))

        status, payload = call("GET", f"/api/v1/maintenance/trees/{tree_id}", token)
        record("field notes and maintenance read", status == 200, f"status {status}")

        status, payload = call("POST", f"/api/v1/maintenance/trees/{tree_id}/notes", token,
                               {"content": "VANE local verification note (temporary)"})
        if status == 201:
            note_id = json.loads(payload).get("id")
            record("field note create", True, "201")
            status, _ = call("DELETE", f"/api/v1/maintenance/notes/{note_id}", token)
            record("field note delete", status in (200, 204), f"status {status}")
            note_id = None
        else:
            record("field note create", False, f"status {status} {payload[:120]!r}")

        status, payload = call("POST", f"/api/v1/maintenance/trees/{tree_id}/plans", token,
                               {"title": "VANE local verification plan", "items": [{"title": "Watering"}]})
        if status == 201:
            plan_id = json.loads(payload).get("id")
            record("maintenance plan create", True, "201")
        else:
            record("maintenance plan create", False, f"status {status} {payload[:120]!r}")

        status, payload = call("GET", "/api/v1/reminders", token)
        detail = f"status {status}"
        if status == 200:
            detail += f", reminders={len(json.loads(payload).get('reminders', []))}"
        record("reminders list", status == 200, detail)

        status, payload = call("GET", "/api/v1/admin/trees?page=1&pageSize=5", token)
        record("tree records list", status == 200, f"status {status}, total={json.loads(payload).get('total') if status == 200 else '?'}")

        status, _ = call("GET", "/api/v1/admin/backups/overview", token)
        record("backup overview (super admin)", status == 200, f"status {status}")

        status, _ = call("GET", "/api/v1/admin/backups", token)
        record("backup list (super admin)", status == 200, f"status {status}")
        return 0
    finally:
        if note_id:
            db.maintenance_notes.delete_many({"content": "VANE local verification note (temporary)"})
        if plan_id:
            db.maintenance_plans.delete_many({"title": "VANE local verification plan"})
        db.maintenance_notes.delete_many({"content": "VANE local verification note (temporary)"})
        db.maintenance_plans.delete_many({"title": "VANE local verification plan"})
        if user_id is not None:
            db.users.delete_one({"_id": user_id})
        print(json.dumps({"checks": RESULTS}, indent=2))


if __name__ == "__main__":
    raise SystemExit(main())
