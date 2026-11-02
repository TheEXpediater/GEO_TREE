from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import mongomock
import pytest

from scripts.reset_local_admin_password import (
    ResetRefused,
    reset_existing_local_admin_password,
    validate_local_environment,
)


LOCAL_ENV = {
    "ENVIRONMENT": "development",
    "LOCAL_MODEL_CONSOLE_ENABLED": "true",
    "LOCAL_MODEL_CONSOLE_DATABASE": "geo_tree_model_console",
    "MONGO_URI": "mongodb://mongodb:27017",
    "MONGO_DATABASE": "geo_tree",
}


def test_documented_script_invocation_loads_help_without_connecting_to_mongo(tmp_path):
    script = Path(__file__).resolve().parents[1] / "scripts" / "reset_local_admin_password.py"
    result = subprocess.run([sys.executable, str(script), "--help"], cwd=tmp_path, capture_output=True, text=True, check=False)
    assert result.returncode == 0
    assert "--email" in result.stdout
    assert result.stderr == ""


def test_recovery_environment_is_pinned_to_local_compose_databases():
    assert validate_local_environment(LOCAL_ENV) == ("mongodb://mongodb:27017", "geo_tree")

    for changes in (
        {"MONGO_URI": "mongodb+srv://cluster.example.net/geo_tree"},
        {"MONGO_DATABASE": "geo_tree_model_console"},
        {"LOCAL_MODEL_CONSOLE_ENABLED": "false"},
        {"ENVIRONMENT": "production"},
        {"LOCAL_MODEL_CONSOLE_DATABASE": "atlas"},
    ):
        environment = {**LOCAL_ENV, **changes}
        with pytest.raises(ResetRefused):
            validate_local_environment(environment)


def test_recovery_refuses_missing_account_and_never_bootstraps_a_user():
    db = mongomock.MongoClient(tz_aware=True).geo_tree
    with pytest.raises(ResetRefused, match="does not create accounts"):
        reset_existing_local_admin_password(db, "new-admin@example.test", "a-long-local-password")
    assert db.users.count_documents({}) == 0

    console_metadata_db = mongomock.MongoClient(tz_aware=True).geo_tree_model_console
    with pytest.raises(ResetRefused, match="outside the local GEO Tree auth database"):
        reset_existing_local_admin_password(console_metadata_db, "admin@example.test", "a-long-local-password")
    assert console_metadata_db.users.count_documents({}) == 0


def test_recovery_refuses_duplicate_or_non_admin_accounts_without_writing():
    duplicate_db = mongomock.MongoClient(tz_aware=True).geo_tree
    for password_hash in ("existing-hash-1", "existing-hash-2"):
        duplicate_db.users.insert_one({"email": "admin@example.test", "role": "ADMIN", "active": True,
                                        "password_hash": password_hash})
    with pytest.raises(ResetRefused, match="Multiple local accounts"):
        reset_existing_local_admin_password(duplicate_db, "admin@example.test", "a-long-local-password")
    assert [row["password_hash"] for row in duplicate_db.users.find({})] == ["existing-hash-1", "existing-hash-2"]

    field_db = mongomock.MongoClient(tz_aware=True).geo_tree
    field_db.users.insert_one({"email": "field@example.test", "role": "FIELD_TESTER", "active": True,
                               "password_hash": "existing-hash"})
    with pytest.raises(ResetRefused, match="not an Admin"):
        reset_existing_local_admin_password(field_db, "field@example.test", "a-long-local-password")
    assert field_db.users.find_one({"email": "field@example.test"})["password_hash"] == "existing-hash"
