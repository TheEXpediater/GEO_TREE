from __future__ import annotations

import io
import json
import zipfile
from typing import Any

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import Response
from pymongo.database import Database

from app.core.auth.dependencies import confirm_current_password, get_db, require_admin, require_super_admin
from app.core.errors import ApiError
from app.modules.offline_data_transfer import service
from app.modules.offline_data_transfer.schemas import CancelRequest, CommitRequest, ExportRequest

router = APIRouter(prefix="/api/v1/admin/data-transfer", tags=["admin: offline data transfer"])


@router.post("/exports/trees")
def export_trees(body: ExportRequest, db: Database = Depends(get_db), actor: dict[str, Any] = Depends(require_admin)) -> Response:
    content = service.export_package(db, body.tree_ids, actor)
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        manifest = json.loads(archive.read("manifest.json"))
    package_id = str(manifest["packageId"])
    filename = f"VANE_tree_data_{manifest['generatedAt'][:10]}_{package_id}.zip"
    return Response(content, media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.post("/imports/validate")
async def validate_import(file: UploadFile = File(...), db: Database = Depends(get_db), actor: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    if not (file.filename or "").lower().endswith(".zip"):
        raise ApiError(415, "IMPORT_FORMAT_UNSUPPORTED", "Choose a VANE data-transfer ZIP package.")
    return await service.validate_upload(file, db, actor)


@router.post("/imports/commit")
def commit_import(body: CommitRequest, db: Database = Depends(get_db), actor: dict[str, Any] = Depends(require_super_admin)) -> dict[str, Any]:
    if not body.confirm: raise ApiError(422, "IMPORT_NOT_CONFIRMED", "Explicit import confirmation is required.")
    confirm_current_password(actor, body.password)
    return service.commit_import(db, body.stage_token, actor)


@router.post("/imports/cancel")
def cancel_import(body: CancelRequest, db: Database = Depends(get_db), actor: dict[str, Any] = Depends(require_admin)) -> dict[str, bool]:
    service.cancel_stage(db, body.stage_token, actor)
    return {"cancelled": True}
