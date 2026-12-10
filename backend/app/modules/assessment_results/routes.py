"""Leaf assessment records (paper section 3.4.5): store each device scan and return its result.

The prediction itself is produced by ``POST /api/v1/ai/leaf-assessment`` (section 3.4.4). This
module owns the stored record — Tree ID, preserved leaf image reference, predicted condition,
confidence score, assessment date and model version — and hands it back to the field app.

These are plain data routes (no DINOv2 needed), so they also work where AI_ENABLED=false.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, File, Response, UploadFile
from pymongo.database import Database

from app.core.auth.dependencies import get_current_user, get_db, get_settings
from app.core.config import Settings
from app.core.errors import ApiError
from app.repositories import leaf_assessment_repository
from app.schemas.leaf_assessment import (
    LeafAssessmentOut,
    LeafAssessmentSyncRequest,
    LeafAssessmentSyncResponse,
)
from app.services import image_storage, leaf_assessment_sync

router = APIRouter(prefix="/api/v1", tags=["leaf-assessments"])


@router.post("/leaf-assessments/sync", response_model=LeafAssessmentSyncResponse)
def sync(
    body: LeafAssessmentSyncRequest,
    db: Database = Depends(get_db),
    user: dict[str, Any] = Depends(get_current_user),
) -> LeafAssessmentSyncResponse:
    result, document = leaf_assessment_sync.sync_assessment(db, body, user["email"])
    return LeafAssessmentSyncResponse(result=result, assessment=LeafAssessmentOut.from_document(document))


@router.get("/leaf-assessments/{assessment_id}", response_model=LeafAssessmentOut)
def get_assessment(
    assessment_id: UUID, db: Database = Depends(get_db), _: dict[str, Any] = Depends(get_current_user)
) -> LeafAssessmentOut:
    document = leaf_assessment_repository.find_by_id(db, str(assessment_id))
    if document is None:
        raise ApiError(404, "ASSESSMENT_NOT_FOUND", "Leaf assessment not found.")
    return LeafAssessmentOut.from_document(document)


@router.post("/leaf-assessments/{assessment_id}/image", response_model=LeafAssessmentOut)
async def upload_image(
    assessment_id: UUID,
    response: Response,
    file: UploadFile = File(...),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _: dict[str, Any] = Depends(get_current_user),
) -> LeafAssessmentOut:
    """Stores the scan's photo once under ``uploads/leaf_assessments/``. Never training data."""
    existing = leaf_assessment_repository.find_by_id(db, str(assessment_id))
    if existing is None:
        raise ApiError(404, "ASSESSMENT_NOT_FOUND", "Sync the assessment before uploading its photo.")
    if existing.get("image_path"):
        return LeafAssessmentOut.from_document(existing)  # idempotent: the first photo stays
    if not settings.image_storage_enabled:
        # No durable photo storage on this host: the scan is synced, its photo stays on the phone.
        response.headers[image_storage.IMAGE_STORAGE_HEADER] = "disabled"
        return LeafAssessmentOut.from_document(existing)
    data = await file.read(settings.max_image_bytes + 1)
    image_path = image_storage.save_assessment_image(settings.upload_dir, str(assessment_id), data, settings.max_image_bytes)
    updated = leaf_assessment_sync.attach_image(db, str(assessment_id), image_path)
    return LeafAssessmentOut.from_document(updated or leaf_assessment_repository.find_by_id(db, str(assessment_id)))
