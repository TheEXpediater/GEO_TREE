"""Map marker colours for the three canonical leaf-assessment conditions.

* ``GET /api/v1/condition-styles`` — read-only, for every signed-in account (Admin, Super Admin and
  the Android FIELD_TESTER app). The marker category comes from the tree's latest leaf assessment;
  this only says which colour that category is drawn in.
* ``PATCH /api/v1/admin/condition-styles/{class_key}`` — Admin only, and only the colour changes.
  Class keys and names are fixed: a request that tries to send them is rejected, not ignored.

These settings are deliberately separate from ``/admin/tags`` (general tree metadata).
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from pymongo.database import Database

from app.core.auth.dependencies import get_current_user, get_db, require_admin
from app.core.errors import ApiError
from app.modules.map_filtering import condition_style_repository
from app.modules.activity_logs import audit

router = APIRouter(prefix="/api/v1", tags=["condition-styles"])


class ConditionStyleUpdate(BaseModel):
    """Only the colour is editable. ``extra="forbid"`` rejects name/classKey rather than ignoring them."""

    color_key: str = Field(min_length=1, max_length=32, alias="colorKey")

    model_config = {"populate_by_name": True, "extra": "forbid"}


@router.get("/condition-styles")
def read_condition_styles(
    db: Database = Depends(get_db), _: dict[str, Any] = Depends(get_current_user)
) -> dict[str, Any]:
    condition_style_repository.seed(db)  # idempotent: fills only what is missing
    return {
        "items": [condition_style_repository.view(document) for document in condition_style_repository.list_all(db)],
        "palette": condition_style_repository.palette_view(),
    }


@router.patch("/admin/condition-styles/{class_key}")
def update_condition_style(
    class_key: str,
    body: ConditionStyleUpdate,
    db: Database = Depends(get_db),
    actor: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    if class_key not in condition_style_repository.CONDITION_KEYS:
        raise ApiError(404, "CONDITION_NOT_FOUND", "Unknown leaf condition.")
    if body.color_key not in condition_style_repository.PALETTE:
        raise ApiError(
            422,
            "INVALID_COLOR",
            "Choose one of the supported map colours.",
            {"allowed": list(condition_style_repository.PALETTE)},
        )
    current = condition_style_repository.find(db, class_key)
    if current is None:
        condition_style_repository.seed(db)
        current = condition_style_repository.find(db, class_key)
    if current is None:
        raise ApiError(503, "CONDITION_UNAVAILABLE", "The condition configuration could not be loaded.")
    previous = condition_style_repository.color_of(current)
    if previous == body.color_key:
        return condition_style_repository.view(current)
    updated = condition_style_repository.update_color(db, class_key, body.color_key, actor["email"])
    if updated is None:
        raise ApiError(503, "CONDITION_UNAVAILABLE", "The condition configuration could not be saved.")
    name = updated.get("name") or condition_style_repository.DEFAULT_NAME[class_key]
    audit.record(
        db, actor, "condition_style.update",
        f"Set the {name} map marker colour to {body.color_key}", "condition_style", class_key,
        {"from": previous, "to": body.color_key},
    )
    return condition_style_repository.view(updated)
