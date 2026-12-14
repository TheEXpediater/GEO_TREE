from typing import Any

from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.core.auth.dependencies import get_db, require_admin
from app.modules.assessment_reports.schemas import ReportRequest
from app.modules.assessment_reports.service import area_count, report_data

router = APIRouter(prefix="/api/v1/admin/assessment-reports", tags=["admin: assessment reports"])


@router.post("/preview")
def preview(body: ReportRequest, db: Database = Depends(get_db), actor: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    return report_data(db, body.scope, body.tree_ids, body.polygon, actor)


@router.post("/area/count")
def count_area(body: ReportRequest, db: Database = Depends(get_db), _: dict[str, Any] = Depends(require_admin)) -> dict[str, int]:
    return {"treeCount": area_count(db, body.polygon or [])}
