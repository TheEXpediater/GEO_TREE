"""Explicit recovery of an existing local GEO Tree web Admin password.

Run only through ``docker compose exec backend``. Authentication accounts are stored in the
local backend's ``geo_tree.users`` collection; the model-console metadata database is separate.
This command never creates accounts and never runs during application startup.
"""

from __future__ import annotations

import argparse
import getpass
import hmac
import os
import re
import sys
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from pymongo import MongoClient
from pymongo.database import Database
from pymongo.errors import PyMongoError

# A script launched as ``python scripts/name.py`` gets scripts/ as sys.path[0], not /app.
if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.auth import roles
from app.core.auth.security import hash_password
from app.core.config import local_mongo_uri
from app.database.mongo import USERS
from app.repositories import user_repository
from app.schemas.admin import MIN_PASSWORD_LENGTH

LOCAL_AUTH_DATABASE = "geo_tree"
LOCAL_CONSOLE_DATABASE = "geo_tree_model_console"
MAX_PASSWORD_LENGTH = 256
MAX_BCRYPT_PASSWORD_BYTES = 72


class ResetRefused(ValueError):
    """The reset would not target one active local administrator."""


def validate_local_environment(environ: Mapping[str, str]) -> tuple[str, str]:
    """Require the explicitly enabled Compose setup and its local auth database."""
    enabled = environ.get("LOCAL_MODEL_CONSOLE_ENABLED", "").strip().lower() in {"1", "true", "yes", "on"}
    if not enabled:
        raise ResetRefused("Local model console is not enabled; refusing to change any account.")
    if environ.get("ENVIRONMENT", "").strip().lower() != "development":
        raise ResetRefused("This recovery command is available only in the local development environment.")
    if environ.get("LOCAL_MODEL_CONSOLE_DATABASE") != LOCAL_CONSOLE_DATABASE:
        raise ResetRefused("The expected local model-console database is not configured.")

    uri = environ.get("MONGO_URI", "").strip()
    try:
        parsed = urlparse(uri)
        is_local = local_mongo_uri(uri)
    except ValueError:
        raise ResetRefused("Refusing a malformed MongoDB URI.") from None
    if parsed.scheme != "mongodb" or parsed.username is not None or parsed.password is not None or not is_local:
        raise ResetRefused("Refusing a non-local or credential-bearing MongoDB URI.")
    if environ.get("MONGO_DATABASE") != LOCAL_AUTH_DATABASE:
        raise ResetRefused("Refusing to change an account outside the local GEO Tree auth database.")
    return uri, LOCAL_AUTH_DATABASE


def _find_single_active_admin(db: Database, email: str) -> dict:
    normalized = user_repository.normalize_email(email)
    selector = {"email": re.compile(rf"^{re.escape(normalized)}$", re.IGNORECASE)}
    count = db[USERS].count_documents(selector)
    if count != 1:
        if count == 0:
            raise ResetRefused("No existing local account matches that email; this command does not create accounts.")
        raise ResetRefused("Multiple local accounts match that email; no account was changed.")

    user = db[USERS].find_one(selector)
    if user is None or user.get("email") != normalized:
        raise ResetRefused("The stored account email is not in canonical form; no account was changed.")
    if user.get("role") not in roles.ADMIN_ROLES:
        raise ResetRefused("The matching account is not an Admin account; no account was changed.")
    if not roles.is_active(user):
        raise ResetRefused("The matching Admin account is suspended; no account was changed.")
    return user


def reset_existing_local_admin_password(db: Database, email: str, password: str) -> str:
    """Update only an existing active Admin's password hash and token-revocation timestamp."""
    if db.name != LOCAL_AUTH_DATABASE:
        raise ResetRefused("Refusing to change an account outside the local GEO Tree auth database.")
    if not MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH:
        raise ResetRefused(f"Password must be between {MIN_PASSWORD_LENGTH} and {MAX_PASSWORD_LENGTH} characters.")
    if len(password.encode("utf-8")) > MAX_BCRYPT_PASSWORD_BYTES:
        raise ResetRefused("Password exceeds bcrypt's 72-byte input limit; choose a shorter password.")

    user = _find_single_active_admin(db, email)
    result = db[USERS].update_one(
        {"_id": user["_id"], "password_hash": user["password_hash"]},
        {"$set": {"password_hash": hash_password(password), "password_changed_at": datetime.now(timezone.utc)}},
    )
    if result.matched_count != 1:
        raise ResetRefused("The account changed during recovery; rerun the command after checking its state.")
    return user["email"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Interactively reset an existing local GEO Tree Admin password.")
    parser.add_argument("--email", required=True, help="Email of the existing local ADMIN or SUPER_ADMIN account")
    args = parser.parse_args(argv)

    try:
        uri, database_name = validate_local_environment(os.environ)
    except ResetRefused as error:
        print(str(error), file=sys.stderr)
        return 2

    if not sys.stdin.isatty() or not sys.stdout.isatty():
        print("Run this command in an interactive terminal so the new password can be entered without echo.", file=sys.stderr)
        return 2

    client: MongoClient | None = None
    try:
        client = MongoClient(uri, serverSelectionTimeoutMS=3000)
        client.admin.command("ping")
        db = client[database_name]
        user = _find_single_active_admin(db, args.email)
        email = user["email"]
        print(f"Target: existing {user['role']} account {email} in local {database_name}. No other database will be changed.")
        if input("Type this email to confirm the password reset: ").strip().lower() != email:
            print("Confirmation did not match; no account was changed.", file=sys.stderr)
            return 2

        password = getpass.getpass("New password (hidden): ")
        confirmation = getpass.getpass("Repeat new password (hidden): ")
        if not hmac.compare_digest(password.encode("utf-8"), confirmation.encode("utf-8")):
            print("Passwords did not match; no account was changed.", file=sys.stderr)
            return 2

        reset_existing_local_admin_password(db, email, password)
        print(f"Password updated for {email}. The new password was not displayed; sign in again to receive a new session.")
        return 0
    except ResetRefused as error:
        print(str(error), file=sys.stderr)
        return 2
    except PyMongoError:
        # Do not include connection details or credentials in terminal output.
        print("Could not reach the configured local MongoDB service; no recovery was confirmed.", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Recovery cancelled.", file=sys.stderr)
        return 130
    except EOFError:
        print("Interactive input ended; recovery cancelled.", file=sys.stderr)
        return 130
    finally:
        if client is not None:
            client.close()


if __name__ == "__main__":
    raise SystemExit(main())
