"""Module 3.4.12 Backup & Restore: authorization, archive assembly, validation, isolated restore,
safety recovery, locking and activity logging.

The production tools (mongodump/mongorestore) are not installed on the test host, so the two
database tool functions are replaced with deterministic fakes. Everything else — ZIP assembly,
manifest, checksums, path guards, media swaps, safety backups, metadata and audit entries — runs
for real against a temporary directory and an in-memory MongoDB.
"""

from __future__ import annotations

import dataclasses
import hashlib
import io
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.ai.config import AiSettings
from app.core.auth import roles
from app.main import create_app
from app.modules.backup_restore import service
from tests.test_admin_roles import PASSWORD, add_user, headers_for

BASE = "/api/v1/admin/backups"
DB_ARCHIVE = "database/geo_tree.archive.gz"
ALL_COMPONENTS = ("database", "tree_images", "leaf_assessments", "ai_runtime")


# Fixtures and helpers --------------------------------------------------------------------------

@pytest.fixture
def backup_settings(settings, tmp_path: Path):
    ai = AiSettings(enabled=False, data_dir=tmp_path / "ai_data")
    return dataclasses.replace(settings, backup_dir=tmp_path / "backups", ai=ai)


@pytest.fixture
def bclient(backup_settings, db, monkeypatch):
    monkeypatch.setattr(service, "tools_available", lambda: True)

    def fake_dump(_settings, target: Path) -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"fake-mongodump-archive")

    monkeypatch.setattr(service, "_dump_database", fake_dump)
    with TestClient(create_app(settings=backup_settings, database=db)) as client:
        yield client


@pytest.fixture
def superadmin(bclient, db) -> dict[str, str]:
    add_user(db, "super@example.com", roles.SUPER_ADMIN)
    return headers_for(bclient, "super@example.com")


@pytest.fixture
def admin(bclient) -> dict[str, str]:
    return headers_for(bclient, "admin@gmail.com", "admin123")


def seed_media(settings) -> None:
    tree = settings.upload_dir / "tree_images"
    leaf = settings.upload_dir / "leaf_assessments"
    tree.mkdir(parents=True, exist_ok=True)
    leaf.mkdir(parents=True, exist_ok=True)
    (tree / "tree-1.jpg").write_bytes(b"tree-photo")
    (leaf / "assessment-1.jpg").write_bytes(b"assessment-photo")
    (settings.upload_dir / "local-user-backups").mkdir(parents=True, exist_ok=True)
    (settings.upload_dir / "local-user-backups" / "secret.json").write_text("{}", encoding="utf-8")


def create(client, headers, password: str = PASSWORD, components=None) -> dict:
    payload = {"password": password}
    if components is not None:
        payload["components"] = components
    response = client.post(BASE, headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def read_zip(path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(path) as archive:
        return {info.filename: archive.read(info) for info in archive.infolist() if not info.is_dir()}


def write_zip(path: Path, entries: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
    return path


def checksums(entries: dict[str, bytes]) -> bytes:
    return ("\n".join(f"{hashlib.sha256(data).hexdigest()}  {name}"
                      for name, data in sorted(entries.items()) if name != "checksums.sha256") + "\n").encode()


def make_archive(path: Path, components=ALL_COMPONENTS, ai_files: dict[str, bytes] | None = None) -> Path:
    """A VANE backup archive containing exactly the requested components.

    The default is still a complete archive; passing a subset produces a genuine partial archive
    with matching manifest and payloads, mirroring what the service now writes.
    """
    selected = set(components)
    manifest: dict = {
        "formatVersion": 1,
        "backupId": "a" * 32,
        "backupName": path.name,
        "createdAt": datetime(2026, 12, 9, 4, 0, tzinfo=timezone.utc).isoformat(),
        "kind": "MANUAL",
        "components": [name for name in ALL_COMPONENTS if name in selected],
        "media": {},
        "counts": {},
    }
    entries: dict[str, bytes] = {}
    counts: dict[str, int] = {}
    if "database" in selected:
        manifest["database"] = {
            "name": "geo_tree", "archive": DB_ARCHIVE,
            "collections": [{"name": "users", "count": 1}, {"name": "trees", "count": 1},
                            {"name": "leaf_assessments", "count": 1}],
        }
        entries[DB_ARCHIVE] = b"synthetic-mongodump"
        counts.update(collections=3, documents=3)
    if "tree_images" in selected:
        manifest["media"]["tree_images"] = {"path": "media/tree_images", "files": 1, "bytes": len(b"backup-tree")}
        entries["media/tree_images/backup-tree.jpg"] = b"backup-tree"
        counts["treeImages"] = 1
    if "leaf_assessments" in selected:
        manifest["media"]["leaf_assessments"] = {"path": "media/leaf_assessments", "files": 1, "bytes": len(b"backup-leaf")}
        entries["media/leaf_assessments/backup-leaf.jpg"] = b"backup-leaf"
        counts["leafAssessments"] = 1
    if "ai_runtime" in selected:
        files = ai_files or {}
        manifest["aiRuntime"] = {"path": "ai_runtime", "files": len(files), "bytes": sum(len(data) for data in files.values())}
        for name, data in files.items():
            entries[f"ai_runtime/{name}"] = data
        counts["aiRuntimeFiles"] = len(files)
    manifest["counts"] = counts
    entries["manifest.json"] = json.dumps(manifest, indent=2).encode()
    entries["checksums.sha256"] = checksums(entries)
    return write_zip(path, entries)


def mutate(path: Path, change, resign: bool = True) -> Path:
    entries = read_zip(path)
    change(entries)
    if resign and "manifest.json" in entries:
        entries["checksums.sha256"] = checksums(entries)
    return write_zip(path, entries)


def rewrite_manifest(entries: dict[str, bytes], change) -> None:
    manifest = json.loads(entries["manifest.json"])
    change(manifest)
    entries["manifest.json"] = json.dumps(manifest).encode()


# Authorization ---------------------------------------------------------------------------------

def test_admin_is_forbidden_on_every_backup_operation(bclient, admin):
    assert bclient.get(BASE, headers=admin).json()["error"]["code"] == "SUPER_ADMIN_REQUIRED"
    for method, path, kwargs in (
        ("post", BASE, {"json": {"password": PASSWORD}}),
        ("post", f"{BASE}/{'a' * 32}/restore", {"json": {"confirm": True, "password": PASSWORD}}),
        ("post", f"{BASE}/{'a' * 32}/validate", {}),
        ("post", f"{BASE}/{'a' * 32}/download", {"json": {"password": PASSWORD}}),
        ("delete", f"{BASE}/{'a' * 32}", {"json": {"password": PASSWORD}}),
        ("post", f"{BASE}/validate-upload", {"files": {"file": ("a.zip", b"x", "application/zip")}}),
    ):
        response = bclient.request(method.upper(), path, headers=admin, **kwargs)
        assert response.status_code == 403, (method, path, response.text)
        assert response.json()["error"]["code"] == "SUPER_ADMIN_REQUIRED"


def test_backup_routes_require_sign_in(bclient):
    assert bclient.get(BASE).status_code == 401


# Backup creation and contents ----------------------------------------------------------------

def test_superadmin_creates_a_complete_verifiable_backup(bclient, superadmin, backup_settings, db, tmp_path):
    seed_media(backup_settings)
    body = create(bclient, superadmin)
    assert body["status"] == "SUCCESS" and body["components"] == ["database", "tree_images", "leaf_assessments", "ai_runtime"]
    assert body["counts"]["treeImages"] == 1 and body["counts"]["leafAssessments"] == 1
    assert body["name"].startswith("VANE_Backup_") and body["name"].endswith(".zip")

    path = backup_settings.backup_dir / body["name"]
    assert path.is_file() and body["size"] == path.stat().st_size
    entries = read_zip(path)
    assert set(entries) >= {"manifest.json", "checksums.sha256", DB_ARCHIVE,
                            "media/tree_images/tree-1.jpg", "media/leaf_assessments/assessment-1.jpg"}
    manifest = json.loads(entries["manifest.json"])
    assert manifest["formatVersion"] == 1 and manifest["database"]["name"] == "geo_tree"
    assert {c["name"] for c in manifest["database"]["collections"]} >= {"users", "trees", "leaf_assessments"}
    # Local account backups are sensitive and must never be swept into a VANE backup.
    assert not any("local-user-backups" in name for name in entries)

    report = service.validate_archive(path)
    assert report["valid"] is True and report["checksumCount"] == len(entries) - 1
    assert db.backups.count_documents({"status": "SUCCESS"}) == 1
    assert db.audit_log.count_documents({"action": "backup.create"}) == 1
    assert bclient.get(f"{BASE}/overview", headers=superadmin).json()["lastSuccessful"]["id"] == body["id"]


def test_backup_records_a_failed_run_without_claiming_success(bclient, superadmin, backup_settings, monkeypatch, db):
    def failing_dump(_settings, _target):
        raise RuntimeError("mongodump exited with status 1")

    monkeypatch.setattr(service, "_dump_database", failing_dump)
    response = bclient.post(BASE, headers=superadmin, json={"password": PASSWORD})
    assert response.status_code == 500 and response.json()["error"]["code"] == "BACKUP_FAILED"
    assert not list(backup_settings.backup_dir.glob("VANE_Backup_*.zip"))
    assert db.backups.count_documents({"status": "FAILED"}) == 1
    assert db.audit_log.count_documents({"action": "backup.create.failed"}) == 1


def test_all_components_are_selected_when_none_are_requested(bclient, superadmin, backup_settings):
    seed_media(backup_settings)
    body = create(bclient, superadmin)
    assert body["components"] == list(ALL_COMPONENTS)
    entries = read_zip(backup_settings.backup_dir / body["name"])
    assert json.loads(entries["manifest.json"])["components"] == list(ALL_COMPONENTS)


def test_partial_backup_contains_only_the_selected_components(bclient, superadmin, backup_settings):
    seed_media(backup_settings)
    body = create(bclient, superadmin, components=["database", "tree_images"])
    assert body["components"] == ["database", "tree_images"]
    path = backup_settings.backup_dir / body["name"]
    entries = read_zip(path)

    assert DB_ARCHIVE in entries
    assert "media/tree_images/tree-1.jpg" in entries
    assert not any(name.startswith("media/leaf_assessments/") for name in entries)
    assert not any(name.startswith("ai_runtime/") for name in entries)
    manifest = json.loads(entries["manifest.json"])
    assert manifest["components"] == ["database", "tree_images"]
    assert set(manifest["media"]) == {"tree_images"}
    assert "aiRuntime" not in manifest
    assert "leafAssessments" not in manifest["counts"]

    listed = {line.split("  ", 1)[1] for line in entries["checksums.sha256"].decode().splitlines()}
    assert listed == set(entries) - {"checksums.sha256"}
    report = service.validate_archive(path)
    assert report["valid"] is True and report["components"] == ["database", "tree_images"]


def test_photo_only_backup_has_no_database_section(bclient, superadmin, backup_settings):
    seed_media(backup_settings)
    body = create(bclient, superadmin, components=["tree_images"])
    assert body["components"] == ["tree_images"] and body["database"] is None
    entries = read_zip(backup_settings.backup_dir / body["name"])
    assert DB_ARCHIVE not in entries
    assert "database" not in json.loads(entries["manifest.json"])


def test_invalid_component_selections_are_rejected_before_any_archive(bclient, superadmin, backup_settings, db):
    for components, code in (
        ([], "BACKUP_COMPONENTS_REQUIRED"),
        (["database", "database"], "BACKUP_COMPONENT_DUPLICATE"),
        (["database", "not_a_component"], "BACKUP_COMPONENT_INVALID"),
    ):
        response = bclient.post(BASE, headers=superadmin, json={"password": PASSWORD, "components": components})
        assert response.status_code == 422, response.text
        assert response.json()["error"]["code"] == code
    assert db.backups.count_documents({}) == 0
    assert not list(backup_settings.backup_dir.glob("VANE_Backup_*.zip"))


def test_backup_requires_enabled_storage_and_tools(settings, db):
    with TestClient(create_app(settings=settings, database=db)) as client:
        add_user(db, "super2@example.com", roles.SUPER_ADMIN)
        headers = headers_for(client, "super2@example.com")
        response = client.post(BASE, headers=headers, json={"password": PASSWORD})
        assert response.status_code == 503 and response.json()["error"]["code"] == "BACKUPS_DISABLED"


def test_download_returns_the_archive_and_is_audited(bclient, superadmin, backup_settings, db):
    seed_media(backup_settings)
    body = create(bclient, superadmin)
    response = bclient.post(f"{BASE}/{body['id']}/download", headers=superadmin, json={"password": PASSWORD})
    assert response.status_code == 200 and response.headers["content-type"] == "application/zip"
    assert response.content == (backup_settings.backup_dir / body["name"]).read_bytes()
    assert bclient.get(BASE, headers=superadmin).json()["items"][0]["id"] == body["id"]
    assert db.audit_log.count_documents({"action": "backup.download"}) == 1


def test_protected_download_is_not_reachable_with_a_plain_get(bclient, superadmin, backup_settings):
    body = create(bclient, superadmin)
    response = bclient.get(f"{BASE}/{body['id']}/download", headers=superadmin)
    assert response.status_code == 405
    assert PASSWORD not in response.text


def test_delete_removes_the_archive_but_keeps_the_last_backup(bclient, superadmin, backup_settings):
    body = create(bclient, superadmin)
    only = bclient.request("DELETE", f"{BASE}/{body['id']}", headers=superadmin, json={"password": PASSWORD})
    assert only.status_code == 409 and only.json()["error"]["code"] == "LAST_BACKUP"

    second = create(bclient, superadmin)
    response = bclient.request("DELETE", f"{BASE}/{body['id']}", headers=superadmin, json={"password": PASSWORD})
    assert response.status_code == 200 and response.json()["status"] == "DELETED"
    assert not (backup_settings.backup_dir / body["name"]).exists()
    listing = bclient.get(BASE, headers=superadmin).json()
    assert [item["id"] for item in listing["items"]] == [second["id"]]


# Archive validation --------------------------------------------------------------------------

def upload_validate(client, headers, path: Path, name: str = "backup.zip"):
    return client.post(f"{BASE}/validate-upload", headers=headers,
                       files={"file": (name, path.read_bytes(), "application/zip")})


def test_validate_upload_accepts_a_complete_archive(bclient, superadmin, tmp_path):
    path = make_archive(tmp_path / "good.zip")
    response = upload_validate(bclient, superadmin, path)
    assert response.status_code == 200, response.text
    assert response.json()["valid"] is True and response.json()["database"] == "geo_tree"


def test_partial_archive_validation_accepts_a_model_only_archive(bclient, superadmin, tmp_path):
    path = make_archive(tmp_path / "ai-only.zip", components=("ai_runtime",),
                        ai_files={"model.bin": b"weights"})
    response = upload_validate(bclient, superadmin, path)
    assert response.status_code == 200, response.text
    assert response.json()["valid"] is True
    assert response.json()["components"] == ["ai_runtime"]
    assert response.json()["database"] is None


def test_manifest_must_not_claim_a_component_without_its_payload(bclient, superadmin, tmp_path):
    path = make_archive(tmp_path / "missing-ai.zip", components=("database",))
    mutate(path, lambda e: rewrite_manifest(e, lambda m: m["components"].append("ai_runtime")))
    response = upload_validate(bclient, superadmin, path)
    assert response.status_code == 422, response.text
    assert "AI runtime" in response.json()["error"]["message"]


def test_undeclared_component_payloads_are_rejected(bclient, superadmin, tmp_path):
    for index, component in enumerate(("tree_images", "leaf_assessments")):
        path = make_archive(tmp_path / f"undeclared-{index}.zip")
        mutate(path, lambda entries, name=component: rewrite_manifest(
            entries, lambda manifest: manifest.update(
                components=[item for item in manifest["components"] if item != name])))
        response = upload_validate(bclient, superadmin, path)
        assert response.status_code == 422, response.text
        assert "does not declare" in response.json()["error"]["message"]


@pytest.mark.parametrize("mutation, message", [
    (lambda p: p.write_bytes(b"this is not a zip"), "not a readable"),
    (lambda p: mutate(p, lambda e: e.pop(DB_ARCHIVE)), "declared database payload"),
    (lambda p: mutate(p, lambda e: rewrite_manifest(e, lambda m: m["media"].pop("leaf_assessments"))),
     "leaf_assessments"),
    (lambda p: mutate(p, lambda e: rewrite_manifest(e, lambda m: m.update(formatVersion=2))),
     "not supported"),
    (lambda p: mutate(p, lambda e: e.__setitem__("media/tree_images/backup-tree.jpg", b"tampered"), resign=False),
     "checksum"),
    (lambda p: mutate(p, lambda e: e.__setitem__("../../escape.txt", b"x")), "unsafe"),
    (lambda p: mutate(p, lambda e: e.__setitem__("checksums.sha256", b"not a checksum"), resign=False), "checksum list"),
])
def test_invalid_archives_are_rejected(bclient, superadmin, tmp_path, mutation, message):
    path = make_archive(tmp_path / "candidate.zip")
    mutation(path)
    response = upload_validate(bclient, superadmin, path)
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "BACKUP_INVALID"
    assert message in response.json()["error"]["message"]


def test_restore_requires_explicit_confirmation(bclient, superadmin, db, monkeypatch, backup_settings):
    seed_media(backup_settings)
    body = create(bclient, superadmin)
    response = bclient.post(f"{BASE}/{body['id']}/restore", headers=superadmin,
                            json={"confirm": False, "password": PASSWORD})
    assert response.status_code == 422 and response.json()["error"]["code"] == "RESTORE_NOT_CONFIRMED"


# Current-password enforcement ------------------------------------------------------------------

def test_wrong_or_missing_password_rejects_every_protected_backup_operation(bclient, superadmin, backup_settings, db):
    seed_media(backup_settings)
    body = create(bclient, superadmin)
    backups_before = db.backups.count_documents({})

    for payload in ({"password": "not-the-password"}, {}, {"password": ""}):
        response = bclient.post(BASE, headers=superadmin, json=payload)
        assert response.status_code == 403, response.text
        assert response.json()["error"]["code"] == "INCORRECT_PASSWORD"
    assert db.backups.count_documents({}) == backups_before

    download = bclient.post(f"{BASE}/{body['id']}/download", headers=superadmin, json={"password": "nope"})
    assert download.status_code == 403 and download.json()["error"]["code"] == "INCORRECT_PASSWORD"

    restore = bclient.post(f"{BASE}/{body['id']}/restore", headers=superadmin,
                           json={"confirm": True, "password": "nope"})
    assert restore.status_code == 403 and restore.json()["error"]["code"] == "INCORRECT_PASSWORD"
    # No safety backup, no replacement: the password check runs before any archive work.
    assert db.backups.count_documents({}) == backups_before
    assert db.audit_log.count_documents({"action": {"$in": ["backup.restore", "backup.restore.failed"]}}) == 0

    deleted = bclient.request("DELETE", f"{BASE}/{body['id']}", headers=superadmin, json={"password": "nope"})
    assert deleted.status_code == 403
    assert (backup_settings.backup_dir / body["name"]).is_file()
    assert db.backups.count_documents({"status": "DELETED"}) == 0


def test_upload_restore_rejects_a_wrong_password_before_anything_starts(bclient, superadmin, tmp_path, db):
    path = make_archive(tmp_path / "upload.zip")
    backups_before = db.backups.count_documents({})
    response = bclient.post(f"{BASE}/restore-upload", headers=superadmin,
                            files={"file": ("upload.zip", path.read_bytes(), "application/zip")},
                            data={"confirm": "true", "password": "nope"})
    assert response.status_code == 403 and response.json()["error"]["code"] == "INCORRECT_PASSWORD"
    assert db.backups.count_documents({}) == backups_before


def test_validation_never_requires_a_password(bclient, superadmin, backup_settings):
    seed_media(backup_settings)
    body = create(bclient, superadmin)
    stored = bclient.post(f"{BASE}/{body['id']}/validate", headers=superadmin)
    assert stored.status_code == 200 and stored.json()["valid"] is True
    path = make_archive(backup_settings.backup_dir / "manual-upload.zip")
    uploaded = upload_validate(bclient, superadmin, path)
    assert uploaded.status_code == 200 and uploaded.json()["valid"] is True


def test_passwords_never_appear_in_audit_records_or_errors(bclient, superadmin, db, backup_settings):
    seed_media(backup_settings)
    wrong = "definitely-not-the-password"
    response = bclient.post(BASE, headers=superadmin, json={"password": wrong})
    assert wrong not in response.text
    create(bclient, superadmin)
    entries = json.dumps(list(db.audit_log.find({}, {"_id": False})), default=str)
    assert wrong not in entries and PASSWORD not in entries
    assert db.audit_log.count_documents({"details.password": {"$exists": True}}) == 0


# Isolated restore ----------------------------------------------------------------------------

def restore_setup(monkeypatch, db, backup_settings):
    backup_settings.upload_dir.mkdir(parents=True, exist_ok=True)
    seed_media(backup_settings)
    db.users.insert_one({"email": "actor@example.com"})
    monkeypatch.setattr(service, "tools_available", lambda: True)
    monkeypatch.setattr(service, "_dump_database",
                        lambda _settings, target: (target.parent.mkdir(parents=True, exist_ok=True),
                                                   target.write_bytes(b"synthetic-safety-dump")))
    return {"email": "super@example.com", "role": roles.SUPER_ADMIN}


def test_database_only_restore_leaves_both_photo_directories_untouched(monkeypatch, tmp_path, db, backup_settings):
    actor = restore_setup(monkeypatch, db, backup_settings)
    path = make_archive(tmp_path / "db-only.zip", components=("database",))

    def fake_restore(_settings, archive: Path) -> None:
        db.trees.delete_many({})
        db.trees.insert_one({"id": "restored-tree", "image_path": "tree_images/tree-1.jpg"})
        db.leaf_assessments.delete_many({})
        db.leaf_assessments.insert_one({"assessment_id": "restored", "image_path": "leaf_assessments/assessment-1.jpg"})

    monkeypatch.setattr(service, "_restore_database", fake_restore)
    result = service.restore_upload(db, backup_settings, actor, io.BytesIO(path.read_bytes()))

    assert result["components"] == ["database"]
    assert result["verification"]["collections"] == 3
    assert (backup_settings.upload_dir / "tree_images" / "tree-1.jpg").is_file()
    assert (backup_settings.upload_dir / "leaf_assessments" / "assessment-1.jpg").is_file()
    assert not (backup_settings.upload_dir / "tree_images" / "backup-tree.jpg").exists()
    safety = db.backups.find_one({"kind": "SAFETY"})
    assert safety["components"] == list(ALL_COMPONENTS)


def test_photo_only_restore_does_not_alter_mongodb(monkeypatch, tmp_path, db, backup_settings):
    actor = restore_setup(monkeypatch, db, backup_settings)
    before = list(db.users.find({}, {"_id": False}))
    path = make_archive(tmp_path / "photos-only.zip", components=("tree_images",))

    def forbidden(*_args, **_kwargs):
        raise AssertionError("mongorestore must not run for an archive without the database component")

    monkeypatch.setattr(service, "_restore_database", forbidden)
    result = service.restore_upload(db, backup_settings, actor, io.BytesIO(path.read_bytes()))

    assert result["components"] == ["tree_images"]
    assert result["verification"]["collections"] == 0
    assert list(db.users.find({}, {"_id": False})) == before
    assert (backup_settings.upload_dir / "tree_images" / "backup-tree.jpg").is_file()
    assert not (backup_settings.upload_dir / "tree_images" / "tree-1.jpg").exists()
    assert (backup_settings.upload_dir / "leaf_assessments" / "assessment-1.jpg").is_file()


def test_ai_only_restore_leaves_database_and_photos_untouched(monkeypatch, tmp_path, db, backup_settings):
    actor = restore_setup(monkeypatch, db, backup_settings)
    before_users = list(db.users.find({}, {"_id": False}))
    before_tree = (backup_settings.upload_dir / "tree_images" / "tree-1.jpg").read_bytes()
    path = make_archive(tmp_path / "ai-only.zip", components=("ai_runtime",),
                        ai_files={"model_v1.json": b"synthetic-weights"})

    def forbidden(*_args, **_kwargs):
        raise AssertionError("mongorestore must not run for a model-only archive")

    monkeypatch.setattr(service, "_restore_database", forbidden)
    result = service.restore_upload(db, backup_settings, actor, io.BytesIO(path.read_bytes()))

    assert result["components"] == ["ai_runtime"]
    assert result["verification"]["aiRuntimeFiles"] == 1
    assert (backup_settings.ai.data_dir / "model_v1.json").read_bytes() == b"synthetic-weights"
    assert (backup_settings.upload_dir / "tree_images" / "tree-1.jpg").read_bytes() == before_tree
    assert list(db.users.find({}, {"_id": False})) == before_users
    assert not (backup_settings.upload_dir / "leaf_assessments" / "backup-leaf.jpg").exists()


def test_restore_uses_an_isolated_temp_environment(monkeypatch, tmp_path, db, backup_settings):
    """No live database or media is involved: the fake replace writes into the test DB/dir."""
    backup_settings.upload_dir.mkdir(parents=True, exist_ok=True)
    seed_media(backup_settings)
    db.users.insert_one({"email": "actor@example.com"})
    path = make_archive(tmp_path / "restore-me.zip")
    applied: list[Path] = []

    def fake_restore(_settings, archive: Path) -> None:
        applied.append(archive)
        db.trees.delete_many({})
        db.trees.insert_one({"id": "restored-tree", "image_path": "tree_images/backup-tree.jpg"})
        db.leaf_assessments.delete_many({})
        db.leaf_assessments.insert_one({"assessment_id": "restored-assessment",
                                        "image_path": "leaf_assessments/backup-leaf.jpg"})

    monkeypatch.setattr(service, "_restore_database", fake_restore)
    monkeypatch.setattr(service, "_dump_database",
                        lambda _settings, target: (target.parent.mkdir(parents=True, exist_ok=True),
                                                   target.write_bytes(b"synthetic-safety-dump")))
    monkeypatch.setattr(service, "tools_available", lambda: True)
    actor = {"email": "super@example.com", "role": roles.SUPER_ADMIN}

    result = service.restore_upload(db, backup_settings, actor, io.BytesIO(path.read_bytes()))
    assert result["restored"] is True
    assert result["verification"]["imagePathsChecked"] == 2
    assert result["verification"]["imagePathsMissing"] == 0
    assert db.trees.find_one({"id": "restored-tree"}) is not None
    assert (backup_settings.upload_dir / "tree_images" / "backup-tree.jpg").is_file()
    assert not (backup_settings.upload_dir / "tree_images" / "tree-1.jpg").exists()
    assert applied and applied[0].name == "geo_tree.archive.gz"
    safety = db.backups.find_one({"kind": "SAFETY"})
    assert safety is not None and (backup_settings.backup_dir / safety["name"]).is_file()
    assert db.audit_log.count_documents({"action": "backup.restore"}) == 1


def test_failed_restore_recovers_from_the_safety_backup(monkeypatch, tmp_path, db, backup_settings):
    backup_settings.upload_dir.mkdir(parents=True, exist_ok=True)
    seed_media(backup_settings)
    db.users.insert_one({"email": "actor@example.com"})
    path = make_archive(tmp_path / "broken-restore.zip", components=("database",))
    calls: list[Path] = []

    def flaky_restore(_settings, archive: Path) -> None:
        calls.append(archive)
        if len(calls) == 1:
            raise RuntimeError("simulated mongorestore failure")
        db.trees.delete_many({})
        db.trees.insert_one({"id": "recovered-tree", "image_path": "tree_images/tree-1.jpg"})
        db.leaf_assessments.insert_one({"assessment_id": "recovered-assessment"})

    monkeypatch.setattr(service, "_restore_database", flaky_restore)
    monkeypatch.setattr(service, "_dump_database",
                        lambda _settings, target: (target.parent.mkdir(parents=True, exist_ok=True),
                                                   target.write_bytes(b"synthetic-safety-dump")))
    monkeypatch.setattr(service, "tools_available", lambda: True)
    actor = {"email": "super@example.com", "role": roles.SUPER_ADMIN}
    with pytest.raises(service.ApiError) as exc:
        service.restore_upload(db, backup_settings, actor, io.BytesIO(path.read_bytes()))
    assert exc.value.code == "RESTORE_FAILED"
    assert exc.value.details["recovery"] == "SUCCEEDED"
    assert len(calls) == 2  # candidate, then the safety backup
    assert (backup_settings.upload_dir / "tree_images" / "tree-1.jpg").is_file()
    assert db.audit_log.count_documents({"action": "backup.restore.failed"}) == 1
    safety = db.backups.find_one({"kind": "SAFETY"})
    assert safety["components"] == list(ALL_COMPONENTS)


# Locking and presentation --------------------------------------------------------------------

def test_backup_lock_blocks_concurrent_operations(bclient, superadmin, db):
    with service.operation_lock(db):
        response = bclient.post(BASE, headers=superadmin, json={"password": PASSWORD})
    assert response.status_code == 409 and response.json()["error"]["code"] == "BACKUP_BUSY"


def test_missing_archive_is_reported_as_validation_required(bclient, superadmin, backup_settings):
    body = create(bclient, superadmin)
    (backup_settings.backup_dir / body["name"]).unlink()
    listing = bclient.get(BASE, headers=superadmin).json()
    assert listing["items"][0]["status"] == "VALIDATION_REQUIRED"
    assert bclient.get(f"{BASE}/overview", headers=superadmin).json()["lastSuccessful"] is None
    download = bclient.post(f"{BASE}/{body['id']}/download", headers=superadmin, json={"password": PASSWORD})
    assert download.status_code == 409


def test_list_is_paginated_and_newest_first(bclient, superadmin):
    first = create(bclient, superadmin)
    second = create(bclient, superadmin)
    page = bclient.get(BASE, headers=superadmin, params={"page": 1, "pageSize": 1}).json()
    assert page["total"] == 2 and [item["id"] for item in page["items"]] == [second["id"]]
    page2 = bclient.get(BASE, headers=superadmin, params={"page": 2, "pageSize": 1}).json()
    assert [item["id"] for item in page2["items"]] == [first["id"]]
