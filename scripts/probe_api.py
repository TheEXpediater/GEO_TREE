"""Probe the local API with a temporary admin and print raw responses."""
from __future__ import annotations

import json
import secrets
import sys
import urllib.error
import urllib.request

sys.path.insert(0, "/app")

from pymongo import MongoClient  # noqa: E402

from app.core.auth.security import hash_password  # noqa: E402

BASE = "http://127.0.0.1:8000"
c = MongoClient("mongodb://mongodb:27017")
db = c["geo_tree"]
email = "vane.probe@example.test"
pw = "Tmp-" + secrets.token_urlsafe(12)
db.users.delete_many({"email": email})
db.users.insert_one({"email": email, "password_hash": hash_password(pw), "display_name": "probe", "role": "ADMIN", "status": "ACTIVE"})


def call(method, path, token=None, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    if data:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


try:
    status, payload = call("POST", "/api/v1/auth/login", body={"email": email, "password": pw, "platform": "web"})
    token = json.loads(payload)["access_token"]
    status, payload = call("GET", "/api/v1/admin/trees?page=1&pageSize=3", token)
    data = json.loads(payload)
    print("list status", status, "keys", list(data.keys()))
    print(json.dumps(data["items"][0], indent=1)[:700])
    tid = data["items"][0]["id"]
    print("picked id:", tid)
    for path, body in [
        ("/api/v1/admin/assessment-reports/area/count", {"scope": "selected", "treeIds": [tid]}),
        ("/api/v1/admin/assessment-reports/preview", {"scope": "selected", "treeIds": [tid]}),
        ("/api/v1/admin/data-transfer/exports/trees", {"treeIds": [tid]}),
    ]:
        status, payload = call("POST", path, token, body)
        print(path, "->", status, payload[:200])
    status, payload = call("GET", f"/api/v1/maintenance/trees/{tid}", token)
    print("maintenance read ->", status, payload[:200])
finally:
    db.users.delete_one({"email": email})
