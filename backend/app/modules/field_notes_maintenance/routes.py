"""Field notes and maintenance checklist endpoints (Module 3.4.16).

Reading a tree's notes and checklists, adding a note, and completing or annotating a checklist item
are available to any signed-in field user. Creating, editing the wording or schedule, and deleting
records are administrator actions.
"""

from typing import Any

from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.core.auth import roles
from app.core.auth.dependencies import get_current_user, get_db, require_admin
from app.core.errors import ApiError
from app.modules.field_notes_maintenance import service
from app.modules.field_notes_maintenance.schemas import ItemCreate, ItemUpdate, NoteCreate, NoteUpdate, PlanCreate

router = APIRouter(prefix="/api/v1/maintenance", tags=["field notes and maintenance"])


def _is_admin(actor: dict[str, Any]) -> bool:
    return roles.is_admin(actor)


@router.get("/trees/{tree_id}")
def tree_maintenance(tree_id: str, db: Database = Depends(get_db), _: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return service.tree_summary(db, tree_id)


@router.post("/trees/{tree_id}/notes", status_code=201)
def add_note(tree_id: str, body: NoteCreate, db: Database = Depends(get_db), actor: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return service.add_note(db, tree_id, body.content, actor, related_assessment_id=body.related_assessment_id,
                            related_plan_id=body.related_plan_id, mobile_sync_id=body.mobile_sync_id)


@router.patch("/notes/{note_id}")
def update_note(note_id: str, body: NoteUpdate, db: Database = Depends(get_db), actor: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    return service.update_note(db, note_id, body.content, actor)


@router.delete("/notes/{note_id}")
def delete_note(note_id: str, db: Database = Depends(get_db), actor: dict[str, Any] = Depends(require_admin)) -> dict[str, bool]:
    service.delete_note(db, note_id, actor)
    return {"deleted": True}


@router.post("/trees/{tree_id}/plans", status_code=201)
def create_plan(tree_id: str, body: PlanCreate, db: Database = Depends(get_db), actor: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    items = [{"title": item.title, "description": item.description, "scheduled_for": item.scheduled_for} for item in body.items]
    return service.create_plan(db, tree_id, actor, title=body.title, assessment_id=body.assessment_id, items=items)


@router.delete("/plans/{plan_id}")
def delete_plan(plan_id: str, db: Database = Depends(get_db), actor: dict[str, Any] = Depends(require_admin)) -> dict[str, bool]:
    service.delete_plan(db, plan_id, actor)
    return {"deleted": True}


@router.post("/plans/{plan_id}/items", status_code=201)
def add_item(plan_id: str, body: ItemCreate, db: Database = Depends(get_db), actor: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    return service.add_item(db, plan_id, actor, title=body.title, description=body.description, scheduled_for=body.scheduled_for)


@router.patch("/plans/{plan_id}/items/{task_id}")
def update_item(plan_id: str, task_id: str, body: ItemUpdate, db: Database = Depends(get_db),
                actor: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    administrative = (body.title is not None or body.description is not None or body.scheduled_for is not None or body.clear_schedule)
    if administrative and not _is_admin(actor):
        raise ApiError(403, "ADMIN_REQUIRED", "Only an administrator can change a task title, description or schedule.")
    return service.update_item(db, plan_id, task_id, actor, title=body.title, description=body.description,
                               status=body.status, scheduled_for=body.scheduled_for, clear_schedule=body.clear_schedule,
                               completion_note=body.completion_note)


@router.delete("/plans/{plan_id}/items/{task_id}")
def remove_item(plan_id: str, task_id: str, db: Database = Depends(get_db), actor: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    return service.remove_item(db, plan_id, task_id, actor)
