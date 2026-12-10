"""Assessment history and progress tracking (paper section 3.4.8).

Read-only views over the stored assessment records: the incremental change feed a device pulls,
and one tree's chronological assessment history (historical conditions, confidence scores, dates
and leaf image references). Records themselves are written by section 3.4.5.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pymongo.database import Database

from app.core.auth.dependencies import get_current_user, get_db
from app.core.errors import ApiError
from app.repositories import leaf_assessment_repository, tree_repository
from app.schemas.leaf_assessment import (
    LeafAssessmentChangesResponse,
    LeafAssessmentListResponse,
    LeafAssessmentOut,
)

router = APIRouter(prefix="/api/v1", tags=["leaf-assessments"])


@router.get("/leaf-assessments/changes", response_model=LeafAssessmentChangesResponse)
def changes(
    after_version: int = Query(default=0, ge=0),
    limit: int = Query(default=200, ge=1, le=500),
    db: Database = Depends(get_db),
    _: dict[str, Any] = Depends(get_current_user),
) -> LeafAssessmentChangesResponse:
    documents = leaf_assessment_repository.changes_after(db, after_version, limit + 1)
    has_more = len(documents) > limit
    items = [LeafAssessmentOut.from_document(doc) for doc in documents[:limit]]
    latest = items[-1].server_version if items else after_version
    return LeafAssessmentChangesResponse(items=items, latest_version=latest, has_more=has_more)


@router.get("/trees/{tree_id}/leaf-assessments", response_model=LeafAssessmentListResponse)
def tree_history(
    tree_id: UUID,
    limit: int = Query(default=200, ge=1, le=500),
    db: Database = Depends(get_db),
    _: dict[str, Any] = Depends(get_current_user),
) -> LeafAssessmentListResponse:
    if tree_repository.find_by_id(db, str(tree_id)) is None:
        raise ApiError(404, "TREE_NOT_FOUND", "Tree not found.")
    documents = leaf_assessment_repository.for_tree(db, str(tree_id), limit)
    return LeafAssessmentListResponse(items=[LeafAssessmentOut.from_document(doc) for doc in documents])
