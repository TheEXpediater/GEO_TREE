"""Backup & Restore API (Module 3.4.12).

Every route is Super Admin only, including reads, downloads and validation: a backup contains the
complete account database, so hiding a tab in the web client is never the security boundary.
Operations that create, export, replace or delete an archive additionally require the signed-in
Super Admin's current password, verified against MongoDB in ``confirm_current_password`` before
the service runs. Read-only archive validation deliberately does not require the password.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import FileResponse
from pymongo.database import Database
from starlette.concurrency import run_in_threadpool

from app.core.auth.dependencies import confirm_current_password, get_db, get_settings, require_super_admin
from app.core.config import Settings
from app.core.errors import ApiError
from app.modules.activity_logs import audit
from app.modules.backup_restore import service
from app.modules.backup_restore.schemas import (
    CreateBackupRequest,
    DeleteBackupRequest,
    DownloadBackupRequest,
    RestoreRequest,
)
from app.shared.pagination import PageParams, page_params

router = APIRouter(prefix="/api/v1/admin/backups", tags=["admin: backup and restore"],
                   dependencies=[Depends(require_super_admin)])


# Static paths are declared before /{backup_id} routes so they cannot be shadowed.
@router.get("/overview")
def overview(db: Database = Depends(get_db), settings: Settings = Depends(get_settings)) -> dict[str, Any]:
    return service.overview(db, settings)


@router.get("")
def list_backups(paging: PageParams = Depends(page_params), db: Database = Depends(get_db),
                 settings: Settings = Depends(get_settings)) -> dict[str, Any]:
    items, total = service.page(db, settings, paging.skip, paging.page_size)
    return paging.response(items, total)


@router.post("", status_code=201)
async def create_backup(body: CreateBackupRequest, db: Database = Depends(get_db),
                        settings: Settings = Depends(get_settings),
                        user: dict[str, Any] = Depends(require_super_admin)) -> dict[str, Any]:
    confirm_current_password(user, body.password)
    components = service.normalize_components(body.components)
    return await run_in_threadpool(service.create_backup, db, settings, user, components)


@router.post("/validate-upload")
async def validate_upload(request: Request, file: UploadFile = File(...),
                          settings: Settings = Depends(get_settings),
                          user: dict[str, Any] = Depends(require_super_admin)) -> dict[str, Any]:
    _guard_upload_size(request)
    return await run_in_threadpool(service.validate_upload, settings, file.file, user)


@router.post("/restore-upload")
async def restore_upload(request: Request, file: UploadFile = File(...), confirm: bool = Form(default=False),
                         password: str = Form(default=""), db: Database = Depends(get_db),
                         settings: Settings = Depends(get_settings),
                         user: dict[str, Any] = Depends(require_super_admin)) -> dict[str, Any]:
    _require_confirmation(confirm)
    confirm_current_password(user, password)
    _guard_upload_size(request)
    return await run_in_threadpool(service.restore_upload, db, settings, user, file.file)


@router.post("/{backup_id}/validate")
async def validate_stored(backup_id: str, db: Database = Depends(get_db), settings: Settings = Depends(get_settings),
                          user: dict[str, Any] = Depends(require_super_admin)) -> dict[str, Any]:
    return await run_in_threadpool(service.validate_stored, db, settings, user, backup_id)


@router.post("/{backup_id}/restore")
async def restore_stored(backup_id: str, body: RestoreRequest, db: Database = Depends(get_db),
                         settings: Settings = Depends(get_settings),
                         user: dict[str, Any] = Depends(require_super_admin)) -> dict[str, Any]:
    _require_confirmation(body.confirm)
    confirm_current_password(user, body.password)
    return await run_in_threadpool(service.restore_backup, db, settings, user, backup_id)


# A POST body carries the password for the protected download: query strings end up in proxies and
# access logs, so the exported archive cannot be fetched by a plain authenticated GET.
@router.post("/{backup_id}/download")
def download(backup_id: str, body: DownloadBackupRequest, db: Database = Depends(get_db),
             settings: Settings = Depends(get_settings),
             user: dict[str, Any] = Depends(require_super_admin)) -> FileResponse:
    confirm_current_password(user, body.password)
    path, name = service.download_path(db, settings, backup_id)
    audit.record(db, user, "backup.download", f"Downloaded backup {name}", "backup", backup_id)
    return FileResponse(path, media_type="application/zip", filename=name)


@router.delete("/{backup_id}")
async def delete_backup(backup_id: str, body: DeleteBackupRequest, db: Database = Depends(get_db),
                        settings: Settings = Depends(get_settings),
                        user: dict[str, Any] = Depends(require_super_admin)) -> dict[str, Any]:
    confirm_current_password(user, body.password)
    return await run_in_threadpool(service.delete_backup, db, settings, user, backup_id)


def _require_confirmation(confirm: bool) -> None:
    if not confirm:
        raise ApiError(422, "RESTORE_NOT_CONFIRMED",
                       "Restoring replaces the current database and photos. Confirm the restore explicitly.")


def _guard_upload_size(request: Request) -> None:
    declared = int(request.headers.get("content-length") or 0)
    if declared > service.MAX_UPLOAD_BYTES + 1024 * 1024:
        raise ApiError(413, "BACKUP_TOO_LARGE", "The backup archive exceeds the upload limit.")
