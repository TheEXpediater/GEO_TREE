"""Notification and reminder endpoints (Module 3.4.17).

Every signed-in user can read the reminder list, which the Android app stores locally so its
notifications still arrive offline. Cancelling or rescheduling a reminder is an administrator
action and changes the underlying record or a stored override.
"""

from typing import Any

from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.core.auth.dependencies import get_current_user, get_db, require_admin
from app.modules.notifications_reminders import service
from app.modules.notifications_reminders.schemas import RescheduleRequest

router = APIRouter(prefix="/api/v1/reminders", tags=["notifications and reminders"])


@router.get("")
def list_reminders(db: Database = Depends(get_db), _: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return service.list_reminders(db)


@router.post("/{reminder_id}/cancel")
def cancel_reminder(reminder_id: str, db: Database = Depends(get_db), actor: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    return service.cancel(db, reminder_id, actor)


@router.post("/{reminder_id}/reschedule")
def reschedule_reminder(reminder_id: str, body: RescheduleRequest, db: Database = Depends(get_db),
                        actor: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    return service.reschedule(db, reminder_id, body.due_at, actor)
