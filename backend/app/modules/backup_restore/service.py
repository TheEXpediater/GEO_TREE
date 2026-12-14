"""Backup and Restore (Module 3.4.12).

A backup is one ZIP containing a complete ``mongodump`` archive of the application database, the
tree and leaf-assessment photo folders, and the runtime model assets the server needs for leaf
inference. Every file is listed in ``checksums.sha256`` and described by ``manifest.json``.

Design constraints, in order:

* never claim success for a partial archive;
* never touch the live data during validation — a restore is the only destructive operation;
* validate the ZIP, manifest, checksums and required components before replacing anything;
* take a safety backup before a restore, and recover from it if the restore fails;
* serialize backup/restore operations so two archives can never be assembled or applied at once.

MongoDB is a single-node local deployment. ``mongodump`` on a standalone server captures each
collection sequentially, not as a point-in-time snapshot; the manifest records that limitation
instead of claiming a consistency the deployment cannot provide.
"""

from __future__ import annotations

import hashlib
import json
import logging
import shutil
import stat
import subprocess
import threading
import uuid
import zipfile
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path, PurePosixPath
from typing import Any, BinaryIO

from pydantic import ValidationError
from pymongo import DESCENDING
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.core.config import Settings
from app.core.errors import ApiError
from app.database.mongo import AI_MODELS, BACKUPS, BACKUP_LOCKS, LEAF_ASSESSMENTS, TREES
from app.modules.activity_logs import audit
from app.modules.backup_restore.schemas import BackupManifest
from app.services.image_storage import ASSESSMENT_SUBDIR, IMAGE_SUBDIR, resolve_image

logger = logging.getLogger(__name__)

FORMAT_VERSION = 1
APP_VERSION = "0.4.0"  # mirrors FastAPI(version=...) in app/main.py
BACKUP_PREFIX = "VANE_Backup_"
SAFETY_PREFIX = "VANE_SafetyBackup_"
SUCCESS, FAILED, VALIDATION_REQUIRED, DELETED = "SUCCESS", "FAILED", "VALIDATION_REQUIRED", "DELETED"
COMPONENTS = ("database", IMAGE_SUBDIR, ASSESSMENT_SUBDIR, "ai_runtime")

MANIFEST_NAME = "manifest.json"
CHECKSUMS_NAME = "checksums.sha256"
DATABASE_ARCHIVE = f"database/geo_tree.archive.gz"
MEDIA_PREFIX = "media"
AI_RUNTIME_PREFIX = "ai_runtime"

# Guards for uploaded/stored archives (the real payload is ~120 MB today).
MAX_MEMBERS = 20_000
MAX_TOTAL_UNCOMPRESSED = 8 * 1024 * 1024 * 1024
MAX_MEMBER_BYTES = 4 * 1024 * 1024 * 1024
MAX_COMPRESSION_RATIO = 250
MAX_UPLOAD_BYTES = 8 * 1024 * 1024 * 1024
TOOL_TIMEOUT_SECONDS = 30 * 60
LOCK_TTL = timedelta(hours=1)
LOCK_KEY = "backup-restore"

# One operation at a time inside this process. The MongoDB lock additionally covers a second
# worker/process; both are released in ``finally`` so a crash cannot wedge the feature forever
# (the database lock also expires).
_process_lock = threading.Lock()


class BackupInvalid(ValueError):
    """The archive as a whole cannot be used for a restore."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).isoformat()
    return str(value)


# Paths and small helpers -----------------------------------------------------------------------

def backup_root(settings: Settings) -> Path:
    if settings.backup_dir is None:
        raise ApiError(503, "BACKUPS_DISABLED", "Backup and Restore is not enabled on this server.")
    try:
        settings.backup_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        logger.exception("Backup directory is not writable")
        raise ApiError(503, "BACKUPS_UNAVAILABLE", "The backup storage folder is not writable.") from exc
    try:
        settings.backup_dir.chmod(0o700)
    except OSError:
        # Host bind mounts (Windows/Docker Desktop) do not implement POSIX modes; the container
        # write test above is the real permission check, so a failed chmod is not fatal.
        logger.debug("Could not set a restrictive mode on the backup directory (non-POSIX mount).")
    return settings.backup_dir


def tools_available() -> bool:
    return shutil.which("mongodump") is not None and shutil.which("mongorestore") is not None


def _safe_folder(root: Path, backup_id: str) -> Path:
    if len(backup_id) != 32 or any(char not in "0123456789abcdef" for char in backup_id):
        raise ApiError(404, "BACKUP_NOT_FOUND", "That backup does not exist.")
    return root / f"{backup_id}.zip"


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _unsafe_name(name: str) -> str | None:
    if "\x00" in name or "\\" in name:
        return "backslash or NUL in an archive entry name"
    if name.startswith("/") or (len(name) > 1 and name[1] == ":"):
        return "absolute path in the archive"
    if ".." in PurePosixPath(name).parts:
        return "parent-directory (..) component in the archive"
    return None


def _safe_relative(relative: str) -> str:
    if not relative or _unsafe_name(relative):
        raise BackupInvalid("The manifest contains an unsafe file path.")
    return relative


# Operation lock --------------------------------------------------------------------------------

@contextmanager
def operation_lock(db: Database) -> Iterator[None]:
    """Exclusive backup/restore lock (one process and one MongoDB lock document)."""
    if not _process_lock.acquire(blocking=False):
        raise ApiError(409, "BACKUP_BUSY", "A backup or restore is already running. Wait for it to finish.")
    owner = uuid.uuid4().hex
    acquired = False
    try:
        now = _now()
        existing = db[BACKUP_LOCKS].find_one({"_id": LOCK_KEY})
        if existing and existing.get("expires_at") and existing["expires_at"] > now:
            raise ApiError(409, "BACKUP_BUSY", "A backup or restore is already running. Wait for it to finish.")
        record = {"_id": LOCK_KEY, "owner": owner, "started_at": now, "expires_at": now + LOCK_TTL}
        try:
            db[BACKUP_LOCKS].insert_one(record)
        except DuplicateKeyError:
            # A previous holder died without releasing the lock; take it over only after expiry.
            result = db[BACKUP_LOCKS].update_one({"_id": LOCK_KEY, "expires_at": {"$lte": now}}, {"$set": record})
            if result.modified_count != 1:
                raise ApiError(409, "BACKUP_BUSY", "A backup or restore is already running. Wait for it to finish.")
        acquired = True
        yield
    finally:
        if acquired:
            try:
                db[BACKUP_LOCKS].delete_one({"_id": LOCK_KEY, "owner": owner})
            except Exception:  # noqa: BLE001 - the lock also expires on its own
                logger.exception("Could not release the backup lock")
        _process_lock.release()


# MongoDB tools ---------------------------------------------------------------------------------

def _run_tool(command: list[str]) -> None:
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=TOOL_TIMEOUT_SECONDS, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(f"{command[0]} could not finish") from exc
    if result.returncode != 0:
        # The command line may contain the MongoDB URI, so only a short diagnostic is logged.
        logger.error("%s failed (exit %s): %s", command[0], result.returncode, (result.stderr or "").strip()[-1500:])
        raise RuntimeError(f"{command[0]} exited with status {result.returncode}")


def _dump_database(settings: Settings, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    # The operation lock is transient in-process state; restoring a stale copy of it would make
    # the next backup look busy until the old expiry passed, so it is never dumped.
    _run_tool(["mongodump", f"--uri={settings.mongo_uri}", f"--db={settings.mongo_database}",
               f"--excludeCollection={BACKUP_LOCKS}", f"--archive={target}", "--gzip", "--quiet"])
    if not target.is_file() or target.stat().st_size == 0:
        raise RuntimeError("mongodump produced no database archive")


def _restore_database(settings: Settings, archive: Path) -> None:
    if not archive.is_file() or archive.stat().st_size == 0:
        raise RuntimeError("the database archive is missing")
    _run_tool(["mongorestore", f"--uri={settings.mongo_uri}", f"--archive={archive}", "--gzip", "--drop",
               f"--nsInclude={settings.mongo_database}.*"])


def _mongodb_version(db: Database) -> str | None:
    try:
        return str(db.client.server_info().get("version") or "") or None
    except Exception:  # noqa: BLE001 - informational only
        return None


# Collection and media capture ------------------------------------------------------------------

def _database_capture(db: Database) -> list[dict[str, Any]]:
    collections = []
    for name in sorted(db.list_collection_names()):
        if name.startswith("system.") or name == BACKUP_LOCKS:
            continue
        try:
            count = db[name].count_documents({})
        except Exception:  # noqa: BLE001 - a count is metadata, not a reason to lose the backup
            count = -1
        collections.append({"name": name, "count": count})
    return collections


def normalize_components(requested: Iterable[str] | None) -> list[str]:
    """Validates a requested component selection and returns it in canonical order.

    ``None`` means the caller did not ask for a partial backup, so all four components are used.
    Unknown names, duplicates and an empty selection are rejected before any archive work.
    """
    if requested is None:
        return list(COMPONENTS)
    chosen = list(requested)
    if not chosen:
        raise ApiError(422, "BACKUP_COMPONENTS_REQUIRED", "Select at least one component for the backup.")
    if len(set(chosen)) != len(chosen):
        raise ApiError(422, "BACKUP_COMPONENT_DUPLICATE", "Each backup component may be selected only once.")
    unknown = sorted(set(chosen) - set(COMPONENTS))
    if unknown:
        raise ApiError(422, "BACKUP_COMPONENT_INVALID", f"Unknown backup component: {', '.join(unknown)}.")
    return [component for component in COMPONENTS if component in chosen]


def _copy_media(upload_dir: Path, target_media: Path, components: Iterable[str]) -> dict[str, dict[str, Any]]:
    """Copies only the selected photo folders; excluded folders are never read or written."""
    selected = set(components)
    summary: dict[str, dict[str, Any]] = {}
    for subdir in (IMAGE_SUBDIR, ASSESSMENT_SUBDIR):
        if subdir not in selected:
            continue
        source = upload_dir / subdir
        destination = target_media / subdir
        destination.mkdir(parents=True, exist_ok=True)
        files = 0
        total = 0
        if source.is_dir():
            for path in sorted(source.iterdir()):
                # Photos are stored flat by image_storage; hidden files are operating-system noise.
                if not path.is_file() or path.name.startswith("."):
                    continue
                shutil.copy2(path, destination / path.name)
                files += 1
                total += path.stat().st_size
        summary[subdir] = {"path": f"{MEDIA_PREFIX}/{subdir}", "files": files, "bytes": total}
    return summary


def _copy_ai_runtime(db: Database, data_dir: Path, target: Path) -> dict[str, Any]:
    """The trained active model plus the DINOv2 weight cache; training datasets are excluded."""
    target.mkdir(parents=True, exist_ok=True)
    items: list[str] = []
    files = 0
    total = 0

    active = db[AI_MODELS].find_one({"active": True})
    active_version = active.get("model_version") if active else None
    artifact_path = str((active or {}).get("artifact_path") or "")
    if artifact_path:
        relative = _safe_relative(artifact_path)
        artifact = (data_dir / relative).resolve()
        try:
            artifact.relative_to(data_dir.resolve())
        except ValueError as exc:
            raise RuntimeError("the active model artifact path is outside the AI data folder") from exc
        if not artifact.is_file():
            raise RuntimeError(f"the active model artifact v{active_version} is missing")
        for candidate in (artifact, artifact.with_suffix(".json")):
            if candidate.is_file():
                destination = target / "models" / candidate.name
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(candidate, destination)
                items.append(f"models/{candidate.name}")
                files += 1
                total += candidate.stat().st_size

    cache = data_dir / "model_cache"
    cache_files = 0
    if cache.is_dir():
        destination = target / "model_cache"
        for path in sorted(cache.rglob("*")):
            if not path.is_file():
                continue
            relative = path.relative_to(cache)
            out = destination / relative
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, out)
            cache_files += 1
            total += path.stat().st_size
    files += cache_files
    return {"path": AI_RUNTIME_PREFIX, "files": files, "bytes": total,
            "activeModelVersion": active_version, "models": items, "modelCacheFiles": cache_files}


# Archive assembly ------------------------------------------------------------------------------

def _write_checksums(root: Path) -> None:
    lines = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(root).as_posix()
        if relative == CHECKSUMS_NAME:
            continue
        lines.append(f"{_sha256_file(path)}  {relative}")
    (root / CHECKSUMS_NAME).write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_zip(root: Path, target: Path) -> None:
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted(root.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(root).as_posix())


def _unique_archive_path(root: Path, name: str) -> Path:
    candidate = root / name
    if not candidate.exists():
        return candidate
    return root / f"{name[:-4]}-{uuid.uuid4().hex[:6]}.zip"


def _create_locked(db: Database, settings: Settings, actor: dict[str, Any] | None, *,
                   safety: bool, components: Iterable[str] = COMPONENTS) -> dict[str, Any]:
    selected = tuple(components)
    includes_database = "database" in selected
    root = backup_root(settings)
    now = _now()
    stamp = now.strftime("%Y-%m-%d_%H-%M-%S")
    name = f"{SAFETY_PREFIX}{stamp}.zip" if safety else f"{BACKUP_PREFIX}{stamp}.zip"
    backup_id = uuid.uuid4().hex
    work = root / ".tmp" / backup_id
    partial_zip = root / ".tmp" / f"{backup_id}.zip"
    stage = "preparing"
    record: dict[str, Any] | None = None
    try:
        if includes_database:
            (work / "database").mkdir(parents=True, exist_ok=True)
            stage = "database"
            _dump_database(settings, work / DATABASE_ARCHIVE)
        stage = "media"
        media = _copy_media(settings.upload_dir, work / MEDIA_PREFIX, selected)
        stage = "ai_runtime"
        ai_runtime = _copy_ai_runtime(db, settings.ai.data_dir, work / AI_RUNTIME_PREFIX) \
            if "ai_runtime" in selected else None
        stage = "manifest"
        collections = _database_capture(db) if includes_database else []
        counts: dict[str, int] = {}
        if includes_database:
            counts["collections"] = len(collections)
            counts["documents"] = sum(entry["count"] for entry in collections if entry["count"] >= 0)
        if IMAGE_SUBDIR in selected:
            counts["treeImages"] = media[IMAGE_SUBDIR]["files"]
        if ASSESSMENT_SUBDIR in selected:
            counts["leafAssessments"] = media[ASSESSMENT_SUBDIR]["files"]
        if ai_runtime is not None:
            counts["aiRuntimeFiles"] = ai_runtime["files"]
        manifest: dict[str, Any] = {
            "formatVersion": FORMAT_VERSION,
            "backupId": backup_id,
            "backupName": name,
            "createdAt": now.isoformat(),
            "kind": "SAFETY" if safety else "MANUAL",
            "application": {"name": "VANE", "version": APP_VERSION, "codeRevision": settings.code_revision},
            "mongodb": {
                "version": _mongodb_version(db),
                "database": settings.mongo_database,
                "consistency": "standalone single-node dump: collections are captured sequentially, "
                               "not as a point-in-time snapshot",
            },
            "media": media,
            "components": list(selected),
            "counts": counts,
        }
        if includes_database:
            manifest["database"] = {"name": settings.mongo_database, "archive": DATABASE_ARCHIVE,
                                    "collections": collections}
        if ai_runtime is not None:
            manifest["aiRuntime"] = ai_runtime
        (work / MANIFEST_NAME).write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        _write_checksums(work)
        stage = "packaging"
        _write_zip(work, partial_zip)
        stage = "verification"
        report = validate_archive(partial_zip)
        archive_sha = _sha256_file(partial_zip)
        final = _unique_archive_path(root, name)
        partial_zip.replace(final)
        record = {
            "id": backup_id,
            "name": final.name,
            "file_name": final.name,
            "created_at": now,
            "size": final.stat().st_size,
            "sha256": archive_sha,
            "database": settings.mongo_database if includes_database else None,
            "components": list(selected),
            "counts": counts,
            "collections": collections,
            "format_version": FORMAT_VERSION,
            "status": SUCCESS,
            "kind": "SAFETY" if safety else "MANUAL",
            "created_by": (actor or audit.SYSTEM).get("email"),
            "error": None,
            "validation": {"checksums": report["checksumCount"], "members": report["memberCount"]},
            "last_restored_at": None,
        }
        db[BACKUPS].insert_one(dict(record))
        audit.record(db, actor, "backup.create",
                     f"Created {'safety ' if safety else ''}backup {final.name} ({record['size']} bytes)",
                     "backup", backup_id, {"sha256": archive_sha, "counts": record["counts"]})
        return view(record)
    except BaseException as exc:  # noqa: BLE001 - every failure is recorded, then re-raised
        partial_zip.unlink(missing_ok=True)
        logger.exception("Backup %s failed during %s", name, stage)
        try:
            failed_record = {
                "id": backup_id, "name": name, "file_name": name, "created_at": _now(), "size": 0,
                "sha256": None, "database": settings.mongo_database, "components": [], "counts": {},
                "collections": [], "format_version": FORMAT_VERSION, "status": FAILED,
                "kind": "SAFETY" if safety else "MANUAL", "created_by": (actor or audit.SYSTEM).get("email"),
                "error": f"Backup creation failed while {stage.replace('_', ' ')}. See the server log for details.",
                "validation": None, "last_restored_at": None,
            }
            db[BACKUPS].insert_one(dict(failed_record))
            audit.record(db, actor, "backup.create.failed",
                         f"Backup creation failed while {stage.replace('_', ' ')}", "backup", backup_id)
        except Exception:  # noqa: BLE001 - never mask the original failure
            logger.exception("Could not record the failed backup")
        if isinstance(exc, ApiError):
            raise
        raise ApiError(500, "BACKUP_FAILED",
                       f"Backup creation failed while {stage.replace('_', ' ')}. No archive was saved.") from exc
    finally:
        shutil.rmtree(work, ignore_errors=True)
        partial_zip.unlink(missing_ok=True)


def create_backup(db: Database, settings: Settings, actor: dict[str, Any] | None,
                  components: Iterable[str] | None = None) -> dict[str, Any]:
    selected = normalize_components(components)
    if settings.backup_dir is None:
        raise ApiError(503, "BACKUPS_DISABLED", "Backup and Restore is not enabled on this server.")
    if not tools_available():
        raise ApiError(503, "BACKUP_TOOLS_UNAVAILABLE", "The MongoDB backup tools are not available in this server.")
    with operation_lock(db):
        return _create_locked(db, settings, actor, safety=False, components=selected)


# Validation ------------------------------------------------------------------------------------

def _read_checksums(archive: zipfile.ZipFile) -> dict[str, str]:
    try:
        info = archive.getinfo(CHECKSUMS_NAME)
        if info.file_size > 32 * 1024 * 1024:
            raise BackupInvalid("The checksum list is unreasonably large.")
        text = archive.read(CHECKSUMS_NAME).decode("utf-8")
    except (KeyError, UnicodeDecodeError) as exc:
        raise BackupInvalid("The archive has no readable checksum list.") from exc
    checksums: dict[str, str] = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        digest, separator, relative = line.partition("  ")
        if not separator or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise BackupInvalid("The checksum list is malformed.")
        if _unsafe_name(relative):
            raise BackupInvalid("The checksum list contains an unsafe path.")
        if relative in checksums:
            raise BackupInvalid("The checksum list lists a file twice.")
        checksums[relative] = digest
    return checksums


def validate_archive(path: Path) -> dict[str, Any]:
    """Validates an archive without extracting it; raises BackupInvalid with a safe reason."""
    try:
        archive = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError) as exc:
        raise BackupInvalid("The file is not a readable VANE backup ZIP archive.") from exc
    with archive:
        infos = archive.infolist()
        if not infos:
            raise BackupInvalid("The archive is empty.")
        if len(infos) > MAX_MEMBERS:
            raise BackupInvalid("The archive contains too many files.")
        declared = sum(info.file_size for info in infos)
        if declared > MAX_TOTAL_UNCOMPRESSED:
            raise BackupInvalid("The archive expands beyond the allowed size.")
        for info in infos:
            if _unsafe_name(info.filename):
                raise BackupInvalid("The archive contains an unsafe file path.")
            if info.flag_bits & 0x1:
                raise BackupInvalid("The archive contains encrypted entries.")
            if stat.S_ISLNK(info.external_attr >> 16):
                raise BackupInvalid("The archive contains a symbolic link.")
            if info.file_size > MAX_MEMBER_BYTES:
                raise BackupInvalid("A file in the archive is too large.")
            if info.compress_size and info.file_size / info.compress_size > MAX_COMPRESSION_RATIO:
                raise BackupInvalid("The archive contains a suspicious compression ratio.")
        names = {info.filename for info in infos if not info.is_dir()}
        for required in (MANIFEST_NAME, CHECKSUMS_NAME):
            if required not in names:
                raise BackupInvalid(f"The archive is missing {required}.")
        try:
            if archive.getinfo(MANIFEST_NAME).file_size > 4 * 1024 * 1024:
                raise BackupInvalid("The archive manifest is unreasonably large.")
            manifest = BackupManifest.model_validate_json(archive.read(MANIFEST_NAME))
        except BackupInvalid:
            raise
        except (KeyError, ValidationError, ValueError) as exc:
            raise BackupInvalid("The archive manifest is missing or invalid.") from exc
        if manifest.format_version != FORMAT_VERSION:
            raise BackupInvalid(f"Backup format version {manifest.format_version} is not supported.")

        declared = manifest.components
        if not declared:
            raise BackupInvalid("The manifest does not declare any components.")
        if len(set(declared)) != len(declared):
            raise BackupInvalid("The manifest lists a component more than once.")
        unknown = sorted(set(declared) - set(COMPONENTS))
        if unknown:
            raise BackupInvalid(f"The manifest declares an unsupported component: {', '.join(unknown)}.")
        selected = set(declared)

        if "database" in selected:
            if DATABASE_ARCHIVE not in names:
                raise BackupInvalid("The archive is missing the declared database payload.")
            if manifest.database is None:
                raise BackupInvalid("The manifest declares the database component without its details.")
            _safe_relative(manifest.database.archive)
            if manifest.database.archive != DATABASE_ARCHIVE:
                raise BackupInvalid("The manifest points at an unexpected database archive.")
            if not manifest.database.name.strip():
                raise BackupInvalid("The manifest does not name a database.")
        else:
            if DATABASE_ARCHIVE in names:
                raise BackupInvalid("The archive contains a database payload that the manifest does not declare.")
            if manifest.database is not None:
                raise BackupInvalid("The manifest declares database details but not the database component.")

        checksums = _read_checksums(archive)
        expected_files = names - {CHECKSUMS_NAME}
        if set(checksums) != expected_files:
            raise BackupInvalid("The checksum list does not match the files in the archive.")
        for relative, digest in checksums.items():
            actual = hashlib.sha256()
            with archive.open(relative) as handle:
                for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                    actual.update(chunk)
            if actual.hexdigest() != digest:
                raise BackupInvalid(f"The checksum for {relative} does not match.")

        def files_under(prefix: str) -> list[str]:
            return [name for name in names if name == prefix or name.startswith(prefix + "/")]

        allowed: set[str] = {MANIFEST_NAME, CHECKSUMS_NAME}
        if "database" in selected:
            allowed.add(DATABASE_ARCHIVE)
        unknown_media = set(manifest.media) - {IMAGE_SUBDIR, ASSESSMENT_SUBDIR}
        if unknown_media:
            raise BackupInvalid(f"The manifest declares an unsupported media component: {', '.join(sorted(unknown_media))}.")
        for key in (IMAGE_SUBDIR, ASSESSMENT_SUBDIR):
            prefix = f"{MEDIA_PREFIX}/{key}"
            present = files_under(prefix)
            component = manifest.media.get(key)
            if key in selected:
                if component is None:
                    raise BackupInvalid(f"The manifest is missing the declared {key} media component.")
                if component.path != prefix:
                    raise BackupInvalid(f"The {key} media component has an unexpected path.")
                # An empty folder is valid (no photos yet) as long as the count agrees.
                if len(present) != component.files:
                    raise BackupInvalid(f"The {key} media file count does not match the manifest.")
                allowed.add(prefix)
            elif present or component is not None:
                raise BackupInvalid(f"The archive contains {key} data that the manifest does not declare.")
        if "ai_runtime" in selected:
            component = manifest.ai_runtime
            if component is None:
                raise BackupInvalid("The manifest is missing the declared AI runtime component.")
            if component.path != AI_RUNTIME_PREFIX:
                raise BackupInvalid("The AI runtime component has an unexpected path.")
            if len(files_under(AI_RUNTIME_PREFIX)) != component.files:
                raise BackupInvalid("The AI runtime file count does not match the manifest.")
            allowed.add(AI_RUNTIME_PREFIX)
        elif manifest.ai_runtime is not None or files_under(AI_RUNTIME_PREFIX):
            raise BackupInvalid("The archive contains AI runtime data that the manifest does not declare.")

        unexpected = sorted(
            name for name in names
            if not any(name == prefix or name.startswith(prefix + "/") for prefix in allowed)
        )
        if unexpected:
            raise BackupInvalid("The archive contains files outside the components declared in its manifest.")

        bad = archive.testzip()
        if bad is not None:
            raise BackupInvalid(f"The archive member {bad} is corrupt.")

    return {
        "valid": True,
        "formatVersion": manifest.format_version,
        "backupId": manifest.backup_id,
        "name": path.name,
        "createdAt": manifest.created_at,
        "database": manifest.database.name if manifest.database is not None else None,
        "components": manifest.components,
        "counts": manifest.counts,
        "bytes": path.stat().st_size,
        "sha256": _sha256_file(path),
        "memberCount": len(names) + 1,
        "checksumCount": len(checksums),
        "manifest": manifest.model_dump(by_alias=True),
    }


# Restore ----------------------------------------------------------------------------------------

def _extract(archive_path: Path, target: Path) -> None:
    try:
        archive = zipfile.ZipFile(archive_path)
    except (zipfile.BadZipFile, OSError) as exc:
        raise BackupInvalid("The archive is no longer readable.") from exc
    with archive:
        for info in archive.infolist():
            if info.is_dir():
                continue
            relative = _safe_relative(info.filename)
            destination = target / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            written = 0
            with archive.open(info) as source, destination.open("wb") as out:
                for chunk in iter(lambda: source.read(1024 * 1024), b""):
                    written += len(chunk)
                    if written > info.file_size:
                        raise BackupInvalid("An archive entry expands beyond its declared size.")
                    out.write(chunk)
            if written != info.file_size:
                raise BackupInvalid("An archive entry is truncated.")


def _swap_directory(staged: Path, current: Path, recovery: Path) -> None:
    recovery.parent.mkdir(parents=True, exist_ok=True)
    if recovery.exists():
        shutil.rmtree(recovery)
    current.parent.mkdir(parents=True, exist_ok=True)
    if current.exists():
        shutil.move(str(current), str(recovery))
    if staged.is_dir() and any(staged.iterdir()):
        shutil.move(str(staged), str(current))
    else:
        current.mkdir(parents=True, exist_ok=True)


def _copy_ai_runtime_into(settings: Settings, staged: Path) -> int:
    if not staged.is_dir():
        return 0
    copied = 0
    for path in sorted(staged.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(staged)
        destination = settings.ai.data_dir / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)
        copied += 1
    return copied


def _verify_after_restore(db: Database, settings: Settings, manifest: dict[str, Any]) -> dict[str, Any]:
    try:
        db.client.admin.command("ping")
    except Exception as exc:  # noqa: BLE001 - verification is explicit
        raise RuntimeError("MongoDB did not answer after the restore") from exc
    components = set(manifest.get("components") or COMPONENTS)
    if "database" not in components:
        # A photo-only or model-only archive leaves MongoDB untouched, so there is nothing to
        # verify there and no claim is made about database contents.
        return {"collections": 0, "imagePathsChecked": 0, "imagePathsMissing": 0}
    expected = [entry.get("name") for entry in (manifest.get("database") or {}).get("collections", [])]
    present = set(db.list_collection_names())
    missing = [name for name in expected if name not in present]
    if missing:
        raise RuntimeError(f"restored database is missing {', '.join(missing[:5])}")
    for required in ("users", TREES, LEAF_ASSESSMENTS):
        if required not in present:
            raise RuntimeError(f"restored database has no {required} collection")

    checked = 0
    missing_images = 0
    for collection, subdir in ((TREES, IMAGE_SUBDIR), (LEAF_ASSESSMENTS, ASSESSMENT_SUBDIR)):
        for row in db[collection].find({"image_path": {"$ne": None}}, {"_id": False, "image_path": 1}).limit(100):
            path = str(row.get("image_path") or "")
            if not path:
                continue
            checked += 1
            if resolve_image(settings.upload_dir, PurePosixPath(path).name, subdir) is None:
                missing_images += 1
            if checked >= 10:
                break
    # A dangling reference predates the backup and is reported, not turned into a failed restore.
    return {"collections": len(expected), "imagePathsChecked": checked, "imagePathsMissing": missing_images}


def _apply_archive(db: Database, settings: Settings, archive_path: Path, manifest: dict[str, Any],
                   extraction_root: Path) -> dict[str, Any]:
    """Replaces the database and media from a validated archive. Callers handle recovery."""
    staging = extraction_root / f"payload-{uuid.uuid4().hex}"
    recovery = extraction_root / f"previous-{uuid.uuid4().hex}"
    succeeded = False
    try:
        staging.mkdir(parents=True, exist_ok=True)
        _extract(archive_path, staging)
        components = set(manifest.get("components") or COMPONENTS)
        # Excluded components are never swapped, emptied or overwritten: a partial archive only
        # applies what it actually contains.
        if "database" in components:
            database = manifest.get("database") or {}
            _restore_database(settings, staging / _safe_relative(database["archive"]))
        for key in (IMAGE_SUBDIR, ASSESSMENT_SUBDIR):
            if key not in components:
                continue
            staged = staging / _safe_relative(manifest["media"][key]["path"])
            _swap_directory(staged, settings.upload_dir / key, recovery / key)
        ai_files = 0
        ai_runtime = manifest.get("aiRuntime") if "ai_runtime" in components else None
        if ai_runtime is not None:
            ai_files = _copy_ai_runtime_into(settings, staging / _safe_relative(ai_runtime["path"]))
        verification = _verify_after_restore(db, settings, manifest)
        verification["aiRuntimeFiles"] = ai_files
        succeeded = True
        return verification
    finally:
        shutil.rmtree(staging, ignore_errors=True)
        # Keep the displaced folders only while the restore can still fail; the mandatory safety
        # backup is the durable recovery source, so a verified restore leaves no scratch data.
        if succeeded:
            shutil.rmtree(recovery, ignore_errors=True)


def _recover_from_safety(db: Database, settings: Settings, safety_zip: Path) -> bool:
    try:
        report = validate_archive(safety_zip)
        _apply_archive(db, settings, safety_zip, report["manifest"], settings.upload_dir)
        return True
    except Exception:  # noqa: BLE001 - reported to the operator instead of raised
        logger.exception("Automatic recovery from the safety backup failed")
        return False


def _restore_locked(db: Database, settings: Settings, actor: dict[str, Any] | None, archive_path: Path,
                    source_name: str, record: dict[str, Any] | None = None) -> dict[str, Any]:
    root = backup_root(settings)
    report = validate_archive(archive_path)
    safety = _create_locked(db, settings, actor, safety=True)
    safety_zip = root / safety["name"]
    safety_record = db[BACKUPS].find_one({"id": safety["id"]}, {"_id": False})
    audit.record(db, actor, "backup.validate", f"Validated backup {source_name} before restore",
                 "backup", report["backupId"], {"sha256": report["sha256"]})
    try:
        verification = _apply_archive(db, settings, archive_path, report["manifest"], settings.upload_dir / ".restore-work")
        # A restore replaces the database, so the safety-backup record may no longer exist; put it
        # back so the archive stays visible in history for rollback.
        if safety_record is not None and db[BACKUPS].find_one({"id": safety["id"]}) is None:
            db[BACKUPS].insert_one(dict(safety_record))
        if record is not None:
            # The archive predates its own history row. Keep the restored archive visible so the
            # same recovery point can be used again.
            db[BACKUPS].update_one({"id": record["id"]}, {"$set": {"last_restored_at": _now()}})
            if db[BACKUPS].find_one({"id": record["id"]}) is None:
                db[BACKUPS].insert_one({**record, "last_restored_at": _now()})
        db[BACKUPS].update_one({"id": report["backupId"]}, {"$set": {"last_restored_at": _now()}})
        audit.record(db, actor, "backup.restore", f"Restored backup {source_name}",
                     "backup", report["backupId"], {"sha256": report["sha256"], "safetyBackup": safety["name"]})
        return {"restored": True, "backupId": report["backupId"], "name": source_name,
                "components": report["manifest"].get("components", list(COMPONENTS)),
                "safetyBackup": {"id": safety["id"], "name": safety["name"]}, "verification": verification}
    except BaseException as exc:  # noqa: BLE001 - recover, report, then raise
        logger.exception("Restore of %s failed", source_name)
        recovered = _recover_from_safety(db, settings, safety_zip)
        audit.record(db, actor, "backup.restore.failed",
                     f"Restore of {source_name} failed; safety backup {'restored' if recovered else 'could not be restored'}",
                     "backup", report["backupId"], {"recovery": "SUCCEEDED" if recovered else "FAILED"})
        if isinstance(exc, ApiError):
            raise
        raise ApiError(500, "RESTORE_FAILED",
                       "The restore did not complete."
                       + (" The previous data was recovered from the safety backup."
                          if recovered else " Automatic recovery also failed; use the safety backup manually."),
                       {"recovery": "SUCCEEDED" if recovered else "FAILED",
                        "safetyBackup": safety["name"]}) from exc
    finally:
        shutil.rmtree(settings.upload_dir / ".restore-work", ignore_errors=True)


def restore_backup(db: Database, settings: Settings, actor: dict[str, Any] | None, backup_id: str) -> dict[str, Any]:
    if not tools_available():
        raise ApiError(503, "BACKUP_TOOLS_UNAVAILABLE", "The MongoDB restore tools are not available in this server.")
    root = backup_root(settings)
    record = get(db, backup_id)
    path = root / record["name"]
    if not path.is_file() or not record.get("sha256") or _sha256_file(path) != record["sha256"]:
        raise ApiError(409, "BACKUP_VALIDATION_REQUIRED", "That backup is missing or its checksum changed.")
    with operation_lock(db):
        return _restore_locked(db, settings, actor, path, record["name"], record)


def validate_stored(db: Database, settings: Settings, actor: dict[str, Any] | None, backup_id: str) -> dict[str, Any]:
    root = backup_root(settings)
    record = get(db, backup_id)
    path = root / record["name"]
    if not path.is_file():
        raise ApiError(409, "BACKUP_VALIDATION_REQUIRED", "That backup file is missing from storage.")
    try:
        report = validate_archive(path)
    except BackupInvalid as exc:
        db[BACKUPS].update_one({"id": backup_id}, {"$set": {"status": VALIDATION_REQUIRED}})
        raise ApiError(422, "BACKUP_INVALID", str(exc)) from exc
    db[BACKUPS].update_one({"id": backup_id}, {"$set": {"status": SUCCESS, "error": None}})
    audit.record(db, actor, "backup.validate", f"Validated backup {record['name']}", "backup", backup_id)
    return report


def _upload_temp(settings: Settings, source: BinaryIO) -> tuple[Path, str]:
    root = backup_root(settings)
    folder = root / ".tmp"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"upload-{uuid.uuid4().hex}.zip"
    digest = hashlib.sha256()
    size = 0
    try:
        with path.open("wb") as out:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise ApiError(413, "BACKUP_TOO_LARGE", "The backup archive exceeds the upload limit.")
                digest.update(chunk)
                out.write(chunk)
        if size == 0:
            raise ApiError(400, "EMPTY_ARCHIVE", "The uploaded backup archive is empty.")
        return path, digest.hexdigest()
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def validate_upload(settings: Settings, source: BinaryIO, actor: dict[str, Any] | None) -> dict[str, Any]:
    path, _ = _upload_temp(settings, source)
    try:
        return validate_archive(path)
    except BackupInvalid as exc:
        raise ApiError(422, "BACKUP_INVALID", str(exc)) from exc
    finally:
        path.unlink(missing_ok=True)


def restore_upload(db: Database, settings: Settings, actor: dict[str, Any] | None, source: BinaryIO) -> dict[str, Any]:
    if not tools_available():
        raise ApiError(503, "BACKUP_TOOLS_UNAVAILABLE", "The MongoDB restore tools are not available in this server.")
    path, _ = _upload_temp(settings, source)
    try:
        with operation_lock(db):
            return _restore_locked(db, settings, actor, path, "Uploaded backup archive")
    finally:
        path.unlink(missing_ok=True)


# History and metadata --------------------------------------------------------------------------

def get(db: Database, backup_id: str) -> dict[str, Any]:
    record = db[BACKUPS].find_one({"id": backup_id}, {"_id": False})
    if record is None or record.get("status") == DELETED:
        raise ApiError(404, "BACKUP_NOT_FOUND", "That backup does not exist.")
    return record


def view(record: dict[str, Any] | None, root: Path | None = None) -> dict[str, Any] | None:
    if record is None:
        return None
    status = record.get("status", FAILED)
    if status == SUCCESS and root is not None and not (root / record.get("name", "")).is_file():
        status = VALIDATION_REQUIRED
    return {
        "id": record["id"],
        "name": record.get("name"),
        "createdAt": _iso(record.get("created_at")),
        "size": record.get("size") or 0,
        "sha256": record.get("sha256"),
        "database": record.get("database"),
        "components": record.get("components") or [],
        "counts": record.get("counts") or {},
        "status": status,
        "kind": record.get("kind", "MANUAL"),
        "createdBy": record.get("created_by"),
        "error": record.get("error"),
        "lastRestoredAt": _iso(record.get("last_restored_at")),
    }


def page(db: Database, settings: Settings, skip: int, limit: int) -> tuple[list[dict[str, Any]], int]:
    selector = {"status": {"$ne": DELETED}}
    total = db[BACKUPS].count_documents(selector)
    records = db[BACKUPS].find(selector, {"_id": False}).sort("created_at", DESCENDING).skip(skip).limit(limit)
    root = settings.backup_dir
    return [view(record, root) for record in records], total


def overview(db: Database, settings: Settings) -> dict[str, Any]:
    configured = settings.backup_dir is not None
    available = configured and tools_available()
    root = settings.backup_dir
    last = db[BACKUPS].find_one({"status": SUCCESS}, {"_id": False}, sort=[("created_at", DESCENDING)])
    total = db[BACKUPS].count_documents({"status": {"$ne": DELETED}})
    last_view = view(last, root) if last else None
    if last_view is not None and root is not None and not (root / str(last.get("name", ""))).is_file():
        last_view = None
    return {
        "serviceAvailable": available,
        "toolsAvailable": tools_available(),
        "storageConfigured": configured,
        "storageLocation": "Private server backup storage" if configured else None,
        "total": total,
        "lastSuccessful": last_view,
    }


def download_path(db: Database, settings: Settings, backup_id: str) -> tuple[Path, str]:
    root = backup_root(settings)
    record = get(db, backup_id)
    path = root / record["name"]
    if not path.is_file():
        db[BACKUPS].update_one({"id": backup_id}, {"$set": {"status": VALIDATION_REQUIRED}})
        raise ApiError(409, "BACKUP_VALIDATION_REQUIRED", "That backup file is missing from storage.")
    if not record.get("sha256") or _sha256_file(path) != record["sha256"]:
        db[BACKUPS].update_one({"id": backup_id}, {"$set": {"status": VALIDATION_REQUIRED}})
        raise ApiError(409, "BACKUP_VALIDATION_REQUIRED", "That backup file no longer matches its recorded checksum.")
    return path, record["name"]


def delete_backup(db: Database, settings: Settings, actor: dict[str, Any] | None, backup_id: str) -> dict[str, Any]:
    root = backup_root(settings)
    record = get(db, backup_id)
    remaining = db[BACKUPS].count_documents({"status": {"$ne": DELETED}, "id": {"$ne": backup_id}})
    if remaining == 0:
        raise ApiError(409, "LAST_BACKUP", "Keep at least one backup so the environment can be recovered.")
    with operation_lock(db):
        (root / record["name"]).unlink(missing_ok=True)
        db[BACKUPS].update_one({"id": backup_id}, {"$set": {"status": DELETED, "deleted_at": _now()}})
        audit.record(db, actor, "backup.delete", f"Deleted backup {record['name']}", "backup", backup_id)
    return {"id": backup_id, "name": record["name"], "status": DELETED}
