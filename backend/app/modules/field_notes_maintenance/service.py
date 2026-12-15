"""Field notes and maintenance checklists for individual trees (Module 3.4.16).

Three related record types live here:

* **Field notes** — free-text observations about one tree, written by a person.
* **Maintenance plans** — a checklist of suggested actions for one tree. A plan can be created by
  an administrator, or suggested automatically from a completed disease assessment.
* **Scheduled activities** — the ``scheduled_for`` date on each checklist item. Nothing gets a date
  unless a person or the requesting assessment set one.

Suggested plans are keyed by the source assessment, so a re-synchronized or retried assessment can
never create a second checklist.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.core.errors import ApiError
from app.database.mongo import FIELD_NOTES, MAINTENANCE_PLANS, TREES
from app.modules.activity_logs import audit
from app.modules.field_notes_maintenance.templates import DISEASE_CLASSES, SUGGESTED_ACTIONS

logger = logging.getLogger(__name__)

TASK_STATUSES = ("PENDING", "IN_PROGRESS", "COMPLETED", "SKIPPED")
SYSTEM_ACTOR = {"email": "system:assessment", "role": "SYSTEM", "display_name": "Automatic suggestion"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _actor_name(actor: dict[str, Any]) -> str:
    return actor.get("display_name") or actor.get("email") or "Unknown user"


def _audit_actor(actor: dict[str, Any]) -> dict[str, Any]:
    return {"email": actor.get("email"), "role": actor.get("role")}


# Suggested checklists -----------------------------------------------------------------------------
def _item(title: str, description: str, actor: dict[str, Any], scheduled_for: datetime | None = None) -> dict[str, Any]:
    now = _now()
    return {
        "task_id": str(uuid.uuid4()), "title": title, "description": description, "status": "PENDING",
        "scheduled_for": scheduled_for, "created_by": actor["email"], "created_by_name": _actor_name(actor),
        "created_at": now, "updated_by": actor["email"], "updated_by_name": _actor_name(actor), "updated_at": now,
        "completed_by": None, "completed_by_name": None, "completed_at": None, "completion_note": None,
        "history": [],
    }


def suggested_items(actor: dict[str, Any], scheduled_for: datetime | None = None) -> list[dict[str, Any]]:
    return [_item(action["title"], action["description"], actor, scheduled_for) for action in SUGGESTED_ACTIONS]


def ensure_suggested_plan(db: Database, *, tree_id: str, assessment_id: str, class_name: str | None,
                          created_at: datetime | None = None) -> dict[str, Any] | None:
    """Create the suggested checklist for an eligible assessment, at most once."""
    if class_name not in DISEASE_CLASSES:
        return None
    dedupe_key = f"assessment:{tree_id}:{assessment_id}"
    existing = db[MAINTENANCE_PLANS].find_one({"dedupe_key": dedupe_key})
    if existing is not None:
        return existing
    now = _now()
    document = {
        "id": str(uuid.uuid4()), "tree_id": tree_id, "dedupe_key": dedupe_key, "source": "assessment",
        "source_assessment_id": assessment_id, "assessment_class": class_name, "assessment_created_at": created_at,
        "title": f"Suggested maintenance actions · {class_name}", "created_by": SYSTEM_ACTOR["email"],
        "created_by_name": SYSTEM_ACTOR["display_name"], "created_at": now, "updated_by": None,
        "updated_by_name": None, "updated_at": now, "items": suggested_items(SYSTEM_ACTOR),
    }
    try:
        db[MAINTENANCE_PLANS].insert_one(document)
    except DuplicateKeyError:
        # Another worker or a retried request won the insert; the stored checklist is authoritative.
        return db[MAINTENANCE_PLANS].find_one({"dedupe_key": dedupe_key})
    audit.record(db, None, "maintenance.checklist.suggested", f"Suggested maintenance actions for a {class_name} assessment",
                 "tree", tree_id, {"planId": document["id"], "assessmentId": assessment_id, "result": "success"})
    return document


def generate_for_assessment(db: Database, assessment: dict[str, Any]) -> dict[str, Any] | None:
    """Hook for the assessment sync: never let checklist generation break the assessment record."""
    if str(assessment.get("status") or "").upper() != "COMPLETED":
        return None
    try:
        return ensure_suggested_plan(
            db, tree_id=assessment.get("tree_id"), assessment_id=assessment.get("assessment_id"),
            class_name=assessment.get("class_name"), created_at=assessment.get("created_at"),
        )
    except Exception:  # noqa: BLE001 - the assessment stays valid even if the suggestion cannot be saved
        logger.exception("Could not create a suggested maintenance checklist for assessment %s", assessment.get("assessment_id"))
        return None


# Views -------------------------------------------------------------------------------------------
def _view_item(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "taskId": item["task_id"], "title": item["title"], "description": item.get("description"),
        "status": item.get("status", "PENDING"), "scheduledFor": item.get("scheduled_for"),
        "createdBy": item.get("created_by"), "createdByName": item.get("created_by_name"),
        "createdAt": item.get("created_at"), "updatedBy": item.get("updated_by"),
        "updatedByName": item.get("updated_by_name"), "updatedAt": item.get("updated_at"),
        "completedBy": item.get("completed_by"), "completedByName": item.get("completed_by_name"),
        "completedAt": item.get("completed_at"), "completionNote": item.get("completion_note"),
        "history": item.get("history") or [],
    }


def _counts(items: list[dict[str, Any]]) -> dict[str, int]:
    counts = {status.lower(): 0 for status in TASK_STATUSES}
    for item in items:
        key = str(item.get("status", "PENDING")).lower()
        counts[key] = counts.get(key, 0) + 1
    counts["total"] = len(items)
    counts["outstanding"] = counts.get("pending", 0) + counts.get("in_progress", 0)
    return counts


def _view_plan(plan: dict[str, Any]) -> dict[str, Any]:
    items = plan.get("items") or []
    return {
        "id": plan["id"], "treeId": plan["tree_id"], "source": plan.get("source", "manual"),
        "assessmentId": plan.get("source_assessment_id"), "assessmentClass": plan.get("assessment_class"),
        "title": plan.get("title") or "Maintenance checklist", "createdBy": plan.get("created_by"),
        "createdByName": plan.get("created_by_name"), "createdAt": plan.get("created_at"),
        "updatedBy": plan.get("updated_by"), "updatedByName": plan.get("updated_by_name"),
        "updatedAt": plan.get("updated_at"), "items": [_view_item(item) for item in items],
        "counts": _counts(items),
    }


def _view_note(note: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": note["id"], "treeId": note["tree_id"], "content": note["content"],
        "authorEmail": note.get("author_email"), "authorName": note.get("author_name"),
        "createdAt": note.get("created_at"), "updatedAt": note.get("updated_at"),
        "updatedBy": note.get("updated_by"), "updatedByName": note.get("updated_by_name"),
        "relatedAssessmentId": note.get("related_assessment_id"), "relatedPlanId": note.get("related_plan_id"),
    }


# Reads -------------------------------------------------------------------------------------------
def _tree(db: Database, tree_id: str) -> dict[str, Any]:
    tree = db[TREES].find_one({"id": tree_id}, {"_id": False, "id": True, "tree_code": True, "archived": True})
    if tree is None:
        raise ApiError(404, "TREE_NOT_FOUND", "This tree does not exist.")
    return tree


def tree_summary(db: Database, tree_id: str) -> dict[str, Any]:
    tree = _tree(db, tree_id)
    notes = list(db[FIELD_NOTES].find({"tree_id": tree_id}, {"_id": False}).sort("created_at", -1))
    plans = list(db[MAINTENANCE_PLANS].find({"tree_id": tree_id}, {"_id": False}).sort("created_at", -1))
    items = [item for plan in plans for item in (plan.get("items") or [])]
    return {
        "treeId": tree_id, "treeCode": tree.get("tree_code"), "archived": bool(tree.get("archived")),
        "notes": [_view_note(note) for note in notes],
        "plans": [_view_plan(plan) for plan in plans],
        "counts": _counts(items),
    }


def outstanding_items(db: Database) -> list[dict[str, Any]]:
    """Scheduled, unfinished checklist items across all trees (used by the reminder module)."""
    plans = db[MAINTENANCE_PLANS].find({}, {"_id": False})
    out: list[dict[str, Any]] = []
    for plan in plans:
        for item in plan.get("items") or []:
            if item.get("status") in {"COMPLETED", "SKIPPED"} or not item.get("scheduled_for"):
                continue
            out.append({"plan": plan, "item": item})
    return out


# Notes -------------------------------------------------------------------------------------------
def add_note(db: Database, tree_id: str, content: str, actor: dict[str, Any], *,
             related_assessment_id: str | None = None, related_plan_id: str | None = None,
             mobile_sync_id: str | None = None) -> dict[str, Any]:
    _tree(db, tree_id)
    text = content.strip()
    if not text:
        raise ApiError(422, "NOTE_EMPTY", "Write something in the note first.")
    if mobile_sync_id:
        # A retried offline note must not create a second record.
        existing = db[FIELD_NOTES].find_one({"mobile_sync_id": mobile_sync_id})
        if existing is not None:
            return _view_note(existing)
    now = _now()
    document = {
        "id": str(uuid.uuid4()), "tree_id": tree_id, "content": text[:4000],
        "author_email": actor.get("email"), "author_name": _actor_name(actor),
        "created_at": now, "updated_at": now, "updated_by": None, "updated_by_name": None,
        "related_assessment_id": related_assessment_id, "related_plan_id": related_plan_id,
        "mobile_sync_id": mobile_sync_id,
    }
    db[FIELD_NOTES].insert_one(document)
    audit.record(db, _audit_actor(actor), "maintenance.note.create", "Added a field note", "tree", tree_id,
                 {"noteId": document["id"], "result": "success"})
    return _view_note(document)


def update_note(db: Database, note_id: str, content: str, actor: dict[str, Any]) -> dict[str, Any]:
    note = db[FIELD_NOTES].find_one({"id": note_id})
    if note is None:
        raise ApiError(404, "NOTE_NOT_FOUND", "This field note does not exist.")
    text = content.strip()
    if not text:
        raise ApiError(422, "NOTE_EMPTY", "Write something in the note first.")
    db[FIELD_NOTES].update_one({"id": note_id}, {"$set": {
        "content": text[:4000], "updated_at": _now(), "updated_by": actor.get("email"),
        "updated_by_name": _actor_name(actor),
    }})
    audit.record(db, _audit_actor(actor), "maintenance.note.update", "Edited a field note", "tree", note["tree_id"],
                 {"noteId": note_id, "result": "success"})
    return _view_note(db[FIELD_NOTES].find_one({"id": note_id}))


def delete_note(db: Database, note_id: str, actor: dict[str, Any]) -> None:
    note = db[FIELD_NOTES].find_one({"id": note_id})
    if note is None:
        raise ApiError(404, "NOTE_NOT_FOUND", "This field note does not exist.")
    db[FIELD_NOTES].delete_one({"id": note_id})
    audit.record(db, _audit_actor(actor), "maintenance.note.delete", "Deleted a field note", "tree", note["tree_id"],
                 {"noteId": note_id, "result": "success"})


# Plans -------------------------------------------------------------------------------------------
def _plan(db: Database, plan_id: str) -> dict[str, Any]:
    plan = db[MAINTENANCE_PLANS].find_one({"id": plan_id})
    if plan is None:
        raise ApiError(404, "PLAN_NOT_FOUND", "This maintenance checklist does not exist.")
    return plan


def _index(plan: dict[str, Any], task_id: str) -> int:
    for position, item in enumerate(plan.get("items") or []):
        if item.get("task_id") == task_id:
            return position
    raise ApiError(404, "TASK_NOT_FOUND", "This checklist item does not exist.")


def _save(db: Database, plan_id: str, items: list[dict[str, Any]], actor: dict[str, Any]) -> None:
    db[MAINTENANCE_PLANS].update_one({"id": plan_id}, {"$set": {
        "items": items, "updated_at": _now(), "updated_by": actor.get("email"), "updated_by_name": _actor_name(actor),
    }})


def create_plan(db: Database, tree_id: str, actor: dict[str, Any], *, title: str | None = None,
                assessment_id: str | None = None, items: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    _tree(db, tree_id)
    now = _now()
    document = {
        "id": str(uuid.uuid4()), "tree_id": tree_id, "dedupe_key": f"manual:{uuid.uuid4()}", "source": "manual",
        "source_assessment_id": assessment_id, "assessment_class": None, "assessment_created_at": None,
        "title": (title or "Maintenance checklist")[:120], "created_by": actor.get("email"),
        "created_by_name": _actor_name(actor), "created_at": now, "updated_by": None, "updated_by_name": None,
        "updated_at": now, "items": [],
    }
    for payload in items or []:
        document["items"].append(_item(payload.get("title") or "Task", payload.get("description") or "", actor,
                                       payload.get("scheduled_for")))
    db[MAINTENANCE_PLANS].insert_one(document)
    audit.record(db, _audit_actor(actor), "maintenance.checklist.create", "Created a maintenance checklist", "tree", tree_id,
                 {"planId": document["id"], "items": len(document["items"]), "result": "success"})
    return _view_plan(document)


def add_item(db: Database, plan_id: str, actor: dict[str, Any], *, title: str, description: str | None = None,
             scheduled_for: datetime | None = None) -> dict[str, Any]:
    plan = _plan(db, plan_id)
    items = plan.get("items") or []
    items.append(_item(title[:120], (description or "")[:1000], actor, scheduled_for))
    _save(db, plan_id, items, actor)
    audit.record(db, _audit_actor(actor), "maintenance.item.add", "Added a checklist item", "tree", plan["tree_id"],
                 {"planId": plan_id, "title": title[:120], "result": "success"})
    return _view_plan(db[MAINTENANCE_PLANS].find_one({"id": plan_id}))


def update_item(db: Database, plan_id: str, task_id: str, actor: dict[str, Any], *,
                title: str | None = None, description: str | None = None, status: str | None = None,
                scheduled_for: datetime | None = None, clear_schedule: bool = False,
                completion_note: str | None = None) -> dict[str, Any]:
    plan = _plan(db, plan_id)
    items = plan.get("items") or []
    position = _index(plan, task_id)
    item = dict(items[position])
    now = _now()
    history = list(item.get("history") or [])
    changed: dict[str, Any] = {}
    if title is not None and title.strip() and title.strip() != item.get("title"):
        changed["title"] = item["title"]
        item["title"] = title.strip()[:120]
    if description is not None and description != (item.get("description") or ""):
        changed["description"] = item.get("description")
        item["description"] = description[:1000]
    if scheduled_for is not None and scheduled_for != item.get("scheduled_for"):
        changed["scheduledFor"] = item.get("scheduled_for")
        item["scheduled_for"] = scheduled_for
    if clear_schedule and item.get("scheduled_for") is not None:
        changed["scheduledFor"] = item.get("scheduled_for")
        item["scheduled_for"] = None
    if status is not None:
        normalized = status.strip().upper()
        if normalized not in TASK_STATUSES:
            raise ApiError(422, "TASK_STATUS_INVALID", f"Status must be one of {', '.join(TASK_STATUSES)}.")
        if normalized != item.get("status"):
            changed["status"] = item.get("status")
            item["status"] = normalized
            if normalized == "COMPLETED":
                item["completed_by"] = actor.get("email")
                item["completed_by_name"] = _actor_name(actor)
                item["completed_at"] = now
            else:
                # Reopening clears the completion stamp but the history below keeps the record.
                item["completed_by"] = None
                item["completed_by_name"] = None
                item["completed_at"] = None
            history.append({"at": now, "action": f"status:{normalized}", "by": actor.get("email"),
                            "byName": _actor_name(actor), "previous": changed.get("status")})
    if completion_note is not None and completion_note != (item.get("completion_note") or ""):
        item["completion_note"] = completion_note[:1000] or None
    item["history"] = history
    item["updated_by"] = actor.get("email")
    item["updated_by_name"] = _actor_name(actor)
    item["updated_at"] = now
    items[position] = item
    _save(db, plan_id, items, actor)
    if changed:
        audit.record(db, _audit_actor(actor), "maintenance.item.update", "Updated a checklist item", "tree", plan["tree_id"],
                     {"planId": plan_id, "taskId": task_id, "changes": changed, "result": "success"})
    return _view_plan(db[MAINTENANCE_PLANS].find_one({"id": plan_id}))


def remove_item(db: Database, plan_id: str, task_id: str, actor: dict[str, Any]) -> dict[str, Any]:
    plan = _plan(db, plan_id)
    items = plan.get("items") or []
    position = _index(plan, task_id)
    removed = items.pop(position)
    _save(db, plan_id, items, actor)
    audit.record(db, _audit_actor(actor), "maintenance.item.remove", "Removed a checklist item", "tree", plan["tree_id"],
                 {"planId": plan_id, "taskId": task_id, "title": removed.get("title"), "result": "success"})
    return _view_plan(db[MAINTENANCE_PLANS].find_one({"id": plan_id}))


def delete_plan(db: Database, plan_id: str, actor: dict[str, Any]) -> None:
    plan = _plan(db, plan_id)
    db[MAINTENANCE_PLANS].delete_one({"id": plan_id})
    audit.record(db, _audit_actor(actor), "maintenance.checklist.delete", "Deleted a maintenance checklist", "tree",
                 plan["tree_id"], {"planId": plan_id, "result": "success"})
