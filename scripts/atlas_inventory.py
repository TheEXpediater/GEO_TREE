"""Read-only Atlas inventory.

Prints database/collection counts only. It never prints the connection string,
user name or password. Run inside the backend image with --env-file backend/.env
so MONGO_URI is taken from the environment.
"""
from __future__ import annotations

import os
import sys

from pymongo import MongoClient

MASKED = "mongodb+srv://[REDACTED]"


def main() -> int:
    uri = os.environ.get("MONGO_URI", "")
    if not uri:
        print("MONGO_URI is not set")
        return 2
    database = os.environ.get("MONGO_DATABASE", "geo_tree")
    print(f"providers: scheme={uri.split(':', 1)[0]}, host={MASKED}")
    client = MongoClient(uri, serverSelectionTimeoutMS=15000, connectTimeoutMS=15000)
    try:
        client.admin.command("ping")
    except Exception as exc:  # noqa: BLE001
        print(f"ping failed: {type(exc).__name__}")
        return 3
    print("ping: ok")
    for name in sorted(client.list_database_names()):
        if name in {"admin", "local", "config"}:
            continue
        db = client[name]
        print(f"DB: {name}")
        for coll in sorted(db.list_collection_names()):
            print(f"  {coll} {db[coll].count_documents({})}")
    print(f"target database: {database}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
