"""Provision the three approved local GEO Tree test accounts.

Run only through scripts/provision-local-test-accounts.ps1. That wrapper verifies the running
Docker Compose Mongo and backend containers before setting the private verification marker.
"""

from __future__ import annotations

import getpass
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from bson import json_util
from pymongo import MongoClient

from app.core.auth.security import hash_password
from app.core.config import load_settings, local_mongo_uri
from app.database.mongo import USERS

ACCOUNTS = (
    ("admin@gmail.com", "Admin", "ADMIN"),
    ("user@gmail.com", "Field Tester", "FIELD_TESTER"),
    ("superadmin@gmail.com", "Super Admin", "SUPER_ADMIN"),
)


def main() -> int:
    settings = load_settings()
    if os.environ.get("VANE_LOCAL_DOCKER_VERIFIED") != "geo-tree":
        raise SystemExit("Refusing: run scripts/provision-local-test-accounts.ps1 to verify local Docker first.")
    if settings.environment.lower() not in {"development", "dev", "local"}:
        raise SystemExit(f"Refusing non-development environment: {settings.environment!r}.")
    if not local_mongo_uri(settings.mongo_uri) or settings.mongo_database != "geo_tree":
        raise SystemExit("Refusing: expected the local geo_tree development database.")

    password = getpass.getpass("Shared local testing password (at least 10 characters): ")
    if len(password) < 10:
        raise SystemExit("Password must contain at least 10 characters.")
    if password != getpass.getpass("Confirm testing password: "):
        raise SystemExit("Passwords did not match; no database changes were made.")
    password_hash = hash_password(password)
    del password

    client = MongoClient(settings.mongo_uri, serverSelectionTimeoutMS=3000, tz_aware=True)
    try:
        client.admin.command("ping")
        db = client[settings.mongo_database]
        collection = db[USERS]
        existing = list(collection.find({}))
        by_email: dict[str, list[dict]] = {}
        for document in existing:
            email = document.get("email")
            if isinstance(email, str):
                by_email.setdefault(email.strip().lower(), []).append(document)

        keep_ids: set[object] = set()
        keep_rows: list[dict] = []
        remove_rows: list[dict] = []
        for email, display_name, role in ACCOUNTS:
            matches = by_email.get(email, [])
            if matches:
                keep_ids.add(matches[0]["_id"])
                keep_rows.append({"email": email, "display_name": display_name, "role": role, "action": "update"})
                remove_rows.extend(matches[1:])
            else:
                keep_rows.append({"email": email, "display_name": display_name, "role": role, "action": "create"})
        for document in existing:
            email = document.get("email", "")
            normalized = email.strip().lower() if isinstance(email, str) else ""
            if normalized not in {entry[0] for entry in ACCOUNTS}:
                remove_rows.append(document)

        backup_dir = Path(os.environ.get("VANE_USERS_BACKUP_DIR", "/app/uploads/local-user-backups"))
        backup_dir.mkdir(parents=True, exist_ok=True)
        try:
            backup_dir.chmod(0o700)
        except OSError:
            pass
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup_path = backup_dir / f"geo_tree_users_{stamp}.json"
        backup_path.write_text(json_util.dumps(existing, indent=2) + "\n", encoding="utf-8")
        try:
            backup_path.chmod(0o600)
        except OSError:
            pass
        print(f"Backed up {len(existing)} users documents to {backup_path}")
        print("\nAccounts to retain:")
        for row in keep_rows:
            print(f"  {row['email']}  {row['role']}  ({row['action']})")
        print("\nAccounts to remove:")
        if remove_rows:
            for row in remove_rows:
                print(f"  {row.get('email', '<missing email>')}  {row.get('role', '<no role>')}")
        else:
            print("  (none)")
        if remove_rows:
            expected = f"REMOVE {len(remove_rows)} USERS"
            if input(f"\nType {expected} to continue: ").strip() != expected:
                print("No account changes were made. The backup was retained.")
                return 1

        now = datetime.now(timezone.utc)
        for email, display_name, role in ACCOUNTS:
            matches = by_email.get(email, [])
            fields = {
                "email": email,
                "display_name": display_name,
                "role": role,
                "active": True,
                "password_hash": password_hash,
                "password_changed_at": now,
            }
            if matches:
                collection.update_one({"_id": matches[0]["_id"]}, {"$set": fields})
            else:
                collection.insert_one({**fields, "created_at": now})

        unwanted_ids = [doc["_id"] for doc in existing if doc["_id"] not in keep_ids]
        if unwanted_ids:
            result = collection.delete_many({"_id": {"$in": unwanted_ids}})
            print(f"Removed {result.deleted_count} other user documents from {settings.mongo_database}.{USERS}.")
        final_users = list(collection.find({}))
        final_by_email = {str(row.get("email", "")).strip().lower(): row for row in final_users}
        expected_emails = {email for email, _, _ in ACCOUNTS}
        if set(final_by_email) != expected_emails or len(final_users) != len(ACCOUNTS):
            raise RuntimeError("Post-provision verification failed: users collection does not contain exactly the three requested accounts.")
        for email, _, role in ACCOUNTS:
            row = final_by_email[email]
            if row.get("role") != role or row.get("active") is not True:
                raise RuntimeError(f"Post-provision verification failed for {email}.")
        print("Provisioned the three local accounts with active status and the shared password hash.")
        return 0
    finally:
        client.close()


if __name__ == "__main__":
    sys.exit(main())
