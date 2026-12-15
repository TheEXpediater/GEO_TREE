"""Reminders derived from real records (Module 3.4.17).

Reminders are not a second copy of the data. Every reminder is computed from a record that already
exists (a scheduled checklist item, an assessment, a tree record) and carries the id of that record,
so the phone can open the tree and the administrator can act on the source record.

A date only exists when the record has one. Items without a schedule are listed as "not scheduled"
and never create a timed local notification.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from pymongo.database import Database

from app.core.errors import ApiError
from app.database.mongo import LEAF_ASSESSMENTS, MAINTENANCE_PLANS, REMINDER_OVERRIDES, TREES
from app.modules.activity_logs import audit
from app.modules.field_notes_maintenance import service as maintenance

logger = logging.getLogger(__name__)

CATEGORIES = {
    "SCHEDULED_INSPECTION": "Scheduled inspection",
    "PENDING_ASSESSMENT": "Pending assessment",
    "INCOMPLETE_TREE_RECORD": "Incomplete tree record",
    "MAINTENANCE_FOLLOW_UP": "Maintenance follow-up",
}
DISEASE_CLASSES = ("Spotting", "Powdery Mildew")
MAX_REMINDERS = 500
GOOD_GPS_METERS = 10.0


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _rid(category: str, source_type: str, source_id: str) -> str:
    return f"{category}:{source_type}:{source_id}"


def _reminder(category: str, tree: dict[str, Any], source_type: str, source_id: str, title: str,
              message: str, due_at: datetime | None = None) -> dict[str, Any]:
    return {
        "id": _rid(category, source_type, source_id), "category": category,
        "categoryLabel": CATEGORIES[category], "treeId": tree["id"], "treeCode": tree.get("tree_code"),
        "sourceType": source_type, "sourceId": source_id, "title": title, "message": message,
        "dueAt": due_at, "scheduled": due_at is not None,
    }


def _latest_disease(db: Database, tree_id: str) -> dict[str, Any] | None:
    return db[LEAF_ASSESSMENTS].find_one(
        {"tree_id": tree_id, "status": "COMPLETED", "class_name": {"$in": list(DISEASE_CLASSES)}},
        {"_id": False, "assessment_id": True, "class_name": True, "created_at": True}, sort=[("created_at", -1)],
    )


def derive(db: Database) -> list[dict[str, Any]]:
    """All reminders that the underlying records currently justify."""
    trees = {tree["id"]: tree for tree in db[TREES].find({}, {"_id": False, "id": True, "tree_code": True, "archived": True})}
    out: list[dict[str, Any]] = []

    # 1. Scheduled checklist items.
    for entry in maintenance.outstanding_items(db):
        plan, item = entry["plan"], entry["item"]
        tree = trees.get(plan["tree_id"])
        if tree is None or tree.get("archived"):
            continue
        inspection = item.get("title", "").lower() in {"follow-up inspection", "leaf reassessment"}
        category = "SCHEDULED_INSPECTION" if inspection else "MAINTENANCE_FOLLOW_UP"
        out.append(_reminder(
            category, tree, "maintenance_task", item["task_id"], item.get("title") or "Maintenance task",
            f"{item.get('title')} for {tree.get('tree_code')} is due.", item.get("scheduled_for"),
        ))
        if len(out) >= MAX_REMINDERS:
            return out

    assessed = set(db[LEAF_ASSESSMENTS].distinct("tree_id"))
    photographed = set(db[TREES].distinct("id", {"image_path": {"$ne": None}}))
    for tree in trees.values():
        if tree.get("archived"):
            continue
        # 2. A disease result with no scheduled follow-up needs a person to look at it.
        disease = _latest_disease(db, tree["id"])
        if disease is not None:
            scheduled = db[MAINTENANCE_PLANS].count_documents({
                "tree_id": tree["id"], "items": {"$elemMatch": {"status": {"$in": ["PENDING", "IN_PROGRESS"]}, "scheduled_for": {"$ne": None}}},
            })
            if not scheduled:
                out.append(_reminder(
                    "MAINTENANCE_FOLLOW_UP", tree, "assessment", disease["assessment_id"],
                    f"{disease['class_name']} recorded for {tree.get('tree_code')}",
                    "No follow-up activity is scheduled for this tree yet.", None,
                ))
        # 3. A tree that has never been assessed.
        elif tree["id"] not in assessed:
            out.append(_reminder(
                "PENDING_ASSESSMENT", tree, "tree", tree["id"], f"{tree.get('tree_code')} has no leaf assessment",
                "This tree has no recorded leaf assessment yet.", None,
            ))
        # 4. A tree record that is missing required evidence.
        if tree["id"] not in photographed:
            out.append(_reminder(
                "INCOMPLETE_TREE_RECORD", tree, "tree", tree["id"], f"{tree.get('tree_code')} has no registration photo",
                "Add a registration photo so the tree record is complete.", None,
            ))
        if len(out) >= MAX_REMINDERS:
            break
    return out


def _overrides(db: Database) -> dict[str, dict[str, Any]]:
    return {row["reminder_id"]: row for row in db[REMINDER_OVERRIDES].find({}, {"_id": False})}


def list_reminders(db: Database) -> dict[str, Any]:
    overrides = _overrides(db)
    items: list[dict[str, Any]] = []
    for reminder in derive(db):
        override = overrides.get(reminder["id"])
        if override and override.get("action") == "CANCELLED":
            continue
        if override and override.get("action") == "RESCHEDULED" and reminder["dueAt"] is not None:
            reminder = {**reminder, "dueAt": override.get("due_at"), "scheduled": True}
        items.append(reminder)
    items.sort(key=lambda row: (row["dueAt"] is None, str(row["dueAt"] or ""), row["treeCode"] or ""))
    counts = {key: sum(1 for row in items if row["category"] == key) for key in CATEGORIES}
    return {"generatedAt": _now(), "items": items, "counts": counts,
            "categories": [{"id": key, "label": label} for key, label in CATEGORIES.items()]}


def _find(db: Database, reminder_id: str) -> dict[str, Any]:
    for reminder in derive(db):
        if reminder["id"] == reminder_id:
            return reminder
    raise ApiError(404, "REMINDER_NOT_FOUND", "This reminder no longer exists. Its record may have changed or been removed.")


def cancel(db: Database, reminder_id: str, actor: dict[str, Any]) -> dict[str, Any]:
    reminder = _find(db, reminder_id)
    db[REMINDER_OVERRIDES].update_one({"reminder_id": reminder_id}, {"$set": {
        "reminder_id": reminder_id, "action": "CANCELLED", "due_at": None,
        "actor": actor.get("email"), "updated_at": _now(),
    }}, upsert=True)
    audit.record(db, actor, "reminder.cancel", "Cancelled a reminder", "tree", reminder["treeId"],
                 {"reminderId": reminder_id, "category": reminder["category"], "result": "success"})
    return {**reminder, "cancelled": True}


def reschedule(db: Database, reminder_id: str, due_at: datetime, actor: dict[str, Any]) -> dict[str, Any]:
    reminder = _find(db, reminder_id)
    if reminder["sourceType"] == "maintenance_task":
        # The task owns the schedule, so the reminder and the checklist item never disagree.
        plan = db[MAINTENANCE_PLANS].find_one({"items.task_id": reminder["sourceId"]}, {"id": True, "tree_id": True})
        if plan is None:
            raise ApiError(404, "TASK_NOT_FOUND", "The checklist item behind this reminder no longer exists.")
        maintenance.update_item(db, plan["id"], reminder["sourceId"], actor, scheduled_for=due_at)
    db[REMINDER_OVERRIDES].update_one({"reminder_id": reminder_id}, {"$set": {
        "reminder_id": reminder_id, "action": "RESCHEDULED", "due_at": due_at,
        "actor": actor.get("email"), "updated_at": _now(),
    }}, upsert=True)
    audit.record(db, actor, "reminder.reschedule", "Rescheduled a reminder", "tree", reminder["treeId"],
                 {"reminderId": reminder_id, "dueAt": due_at.isoformat(), "result": "success"})
    return {**reminder, "dueAt": due_at, "scheduled": True}
