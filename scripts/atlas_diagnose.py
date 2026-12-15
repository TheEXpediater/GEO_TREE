"""Diagnose an Atlas connection without printing secrets.

Reports the failure class and the Atlas-style error code when the server
returns one. Never prints the URI, user name or password.
"""
from __future__ import annotations

import os

from pymongo import MongoClient

uri = os.environ.get("MONGO_URI", "")
if not uri:
    raise SystemExit("MONGO_URI is not set")
client = MongoClient(uri, serverSelectionTimeoutMS=20000, connectTimeoutMS=20000)
try:
    client.admin.command("ping")
    print("ping: ok")
    print("databases:", sorted(client.list_database_names()))
except Exception as exc:  # noqa: BLE001
    print("class:", type(exc).__name__)
    text = str(exc)
    for line in text.splitlines():
        low = line.lower()
        if any(k in low for k in ("whitelist", "not allowed", "authentication", "timed out", "dns", "ssl", "tls", "ip ")):
            print("detail:", line.strip()[:200])
    if "Authentication failed" in text:
        print("hint: credentials rejected by the cluster")
