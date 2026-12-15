"""Check that an exported workbook opens with openpyxl and passes import validation."""
from __future__ import annotations

import io
import json
import secrets
import sys
import urllib.error
import urllib.request
import uuid

sys.path.insert(0, "/app")

import openpyxl  # noqa: E402
from pymongo import MongoClient  # noqa: E402

from app.core.auth.security import hash_password  # noqa: E402

BASE = "http://127.0.0.1:8000"
c = MongoClient("mongodb://mongodb:27017")
db = c["geo_tree"]
email = "vane.import.probe@example.test"
pw = "Tmp-" + secrets.token_urlsafe(12)
db.users.delete_many({"email": email})
db.users.insert_one({"email": email, "password_hash": hash_password(pw), "display_name": "probe", "role": "ADMIN", "status": "ACTIVE"})


def call(method, path, token=None, body=None, raw=None, ctype="application/json"):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(BASE + path, data=data, method=method)
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    if data is not None:
        req.add_header("Content-Type", ctype)
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


try:
    status, payload = call("POST", "/api/v1/auth/login", body={"email": email, "password": pw, "platform": "web"})
    token = json.loads(payload)["access_token"]
    status, payload = call("GET", "/api/v1/admin/trees?page=1&pageSize=2", token)
    ids = [t["id"] for t in json.loads(payload)["items"]]
    status, xlsx = call("POST", "/api/v1/admin/data-transfer/exports/trees", token, {"treeIds": ids})
    print("export status", status, "bytes", len(xlsx))
    wb = openpyxl.load_workbook(io.BytesIO(xlsx))
    print("openpyxl sheets:", wb.sheetnames)

    boundary = "----vane" + uuid.uuid4().hex
    body = b"".join([
        f"--{boundary}\r\n".encode(),
        b'Content-Disposition: form-data; name="file"; filename="vane_check.xlsx"\r\n',
        b"Content-Type: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet\r\n\r\n",
        xlsx,
        f"\r\n--{boundary}--\r\n".encode(),
    ])
    status, payload = call("POST", "/api/v1/admin/data-transfer/imports/validate", token, raw=body,
                           ctype=f"multipart/form-data; boundary={boundary}")
    print("validate status", status, payload[:300].decode("utf-8", "replace"))
    if status == 200:
        stage = json.loads(payload).get("stageToken")
        status2, payload2 = call("POST", "/api/v1/admin/data-transfer/imports/cancel", token, {"stageToken": stage})
        print("cancel status", status2)
finally:
    db.users.delete_one({"email": email})
