"""Reconcile the three approved VANE test identities in one MongoDB database.

Use this from an environment that is allowed to reach the target database (for example the Render
shell, or a workstation on the Atlas Network Access List). It never creates duplicate records,
never deletes unrelated accounts, and preserves each existing ``_id``, email and display name.
The password is read from ``VANE_TEST_ACCOUNT_PASSWORD`` or prompted for; it is never stored in
the repository or printed. Hashes use the application's existing bcrypt helper.

    python scripts/ensure_test_accounts.py --dry-run
    python scripts/ensure_test_accounts.py --confirm
"""

from __future__ import annotations

import getpass
import os
import re
import sys
from datetime import datetime, timezone
from typing import Any

from pymongo import MongoClient

from app.core.auth import roles
from app.core.auth.security import hash_password
from app.core.config import load_settings
from app.database.mongo import USERS

ACCOUNTS = (
    ("superadmin@gmail.com", "Super Admin", roles.SUPER_ADMIN),
    ("admin@gmail.com", "Admin", roles.ADMIN),
    ("user@gmail.com", "Field Tester", roles.FIELD_TESTER),
)
MIN_PASSWORD = 10
MAX_PASSWORD_BYTES = 72  # bcrypt input limit


def _password() -> str:
    value = os.environ.get("VANE_TEST_ACCOUNT_PASSWORD")
    if value is None:
        value = getpass.getpass("Shared test password: ")
        if value != getpass.getpass("Confirm test password: "):
            raise SystemExit("Passwords did not match; no database changes were made.")
    if len(value) < MIN_PASSWORD:
        raise SystemExit(f"Password must contain at least {MIN_PASSWORD} characters.")
    if len(value.encode("utf-8")) > MAX_PASSWORD_BYTES:
        raise SystemExit(f"Password must be at most {MAX_PASSWORD_BYTES} UTF-8 bytes (bcrypt limit).")
    return value


def _find_existing(collection, email: str) -> list[dict[str, Any]]:
    pattern = {"$regex": f"^{re.escape(email)}$", "$options": "i"}
    return list(collection.find({"email": pattern}))


def main() -> int:
    dry_run = "--dry-run" in sys.argv
    if not dry_run and "--confirm" not in sys.argv:
        raise SystemExit("Refusing to write without --confirm (use --dry-run to preview).")

    settings = load_settings()
    client = MongoClient(settings.mongo_uri, serverSelectionTimeoutMS=10000, tz_aware=True)
    try:
        client.admin.command("ping")
        db = client[settings.mongo_database]
        collection = db[USERS]
        print(f"database: {db.name}")

        plan: list[tuple[str, str, str, dict[str, Any] | None, str]] = []
        for email, display_name, role in ACCOUNTS:
            matches = _find_existing(collection, email)
            if len(matches) > 1:
                raise SystemExit(
                    f"Refusing: {len(matches)} records already use {email}. "
                    "Resolve the duplicates manually; nothing was changed."
                )
            plan.append((email, display_name, role, matches[0] if matches else None,
                         "update" if matches else "create"))

        password_hash = hash_password(_password()) if not dry_run else None
        now = datetime.now(timezone.utc)
        for email, display_name, role, existing, action in plan:
            if dry_run:
                print(f"{action}: {email} -> {role}")
                continue
            if existing is None:
                collection.insert_one({
                    "email": email,
                    "password_hash": password_hash,
                    "display_name": display_name,
                    "role": role,
                    "active": True,
                    "created_at": now,
                    "created_by": "ensure_test_accounts",
                    "password_changed_at": now,
                })
            else:
                # Keep the stable _id, email and any display name already chosen. The password
                # change timestamp revokes older sessions for this identity.
                collection.update_one({"_id": existing["_id"]}, {"$set": {
                    "role": role,
                    "active": True,
                    "password_hash": password_hash,
                    "password_changed_at": now,
                    "updated_at": now,
                    "updated_by": "ensure_test_accounts",
                }})
            print(f"{action}: {email} -> {role}")

        print("dry run: no changes written" if dry_run else "done: 3 accounts reconciled")
        return 0
    finally:
        client.close()


if __name__ == "__main__":
    raise SystemExit(main())
