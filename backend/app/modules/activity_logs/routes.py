"""System activity log for the web administration (paper section 3.4.6).

``audit.record`` (the writer used by every module) lives next to this route in
``app.modules.activity_logs.audit``; this module exposes the read-only feed of the recorded
login, tree, assessment, tag, condition-style and account transactions.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from pymongo.database import Database

from app.core.auth.dependencies import get_db, require_admin
from app.modules.activity_logs import audit
from app.shared.pagination import PageParams, page_params

router = APIRouter(prefix="/api/v1/admin", tags=["admin: activity log"])


@router.get("/activity")
def activity(
    action: str | None = Query(default=None, max_length=40, pattern=r"^[a-z_.]+$"),
    actor: str | None = Query(default=None, max_length=100),
    paging: PageParams = Depends(page_params),
    db: Database = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    entries, total = audit.page(db, action, actor, paging.skip, paging.page_size)
    return paging.response([audit.view(e) for e in entries], total)
