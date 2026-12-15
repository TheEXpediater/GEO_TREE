from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any

from pymongo.database import Database

from app.core.errors import ApiError
from app.database.mongo import LEAF_ASSESSMENTS, TREES
from app.modules.activity_logs import audit
from app.shared.media import image_url


def _inside(lon: float, lat: float, ring: list[list[float]]) -> bool:
    inside = False
    j = len(ring) - 1
    for i, p in enumerate(ring):
        xi, yi = p[0], p[1]; xj, yj = ring[j][0], ring[j][1]
        if ((yi > lat) != (yj > lat)) and lon < (xj - xi) * (lat - yi) / ((yj - yi) or 1e-30) + xi: inside = not inside
        j = i
    return inside


def _validated_polygon(polygon: list[list[float]] | None) -> list[list[float]]:
    if not polygon or len(polygon) < 4 or len(polygon) > 1000:
        raise ApiError(422, "REPORT_POLYGON_INVALID", "Draw a closed area with at least three boundary points.")
    if any(len(p) != 2 or not all(math.isfinite(value) for value in p)
           or not (-180 <= p[0] <= 180) or not (-90 <= p[1] <= 90) for p in polygon):
        raise ApiError(422, "REPORT_POLYGON_INVALID", "Area coordinates are invalid.")
    if polygon[0] != polygon[-1] or len({(p[0], p[1]) for p in polygon[:-1]}) < 3:
        raise ApiError(422, "REPORT_POLYGON_INVALID", "The area must be closed and contain at least three distinct points.")
    return polygon


def report_data(db: Database, scope: str, ids: list[str], polygon: list[list[float]] | None, actor: dict) -> dict[str, Any]:
    if scope in {"individual", "selected"}:
        if not ids or (scope == "individual" and len(ids) != 1): raise ApiError(422, "REPORT_SELECTION_REQUIRED", "Select the tree records to report.")
        if len(set(ids)) != len(ids): raise ApiError(422, "REPORT_SELECTION_INVALID", "Tree IDs must be unique.")
        trees = list(db[TREES].find({"id": {"$in": ids}}, {"_id": False}))
        found = {tree["id"] for tree in trees}
        if found != set(ids): raise ApiError(404, "TREE_NOT_FOUND", "One or more selected trees no longer exist.")
        trees.sort(key=lambda tree: ids.index(tree["id"]))
    elif scope == "campus":
        trees = list(db[TREES].find({"archived": {"$ne": True}}, {"_id": False}).sort("tree_code_normalized", 1))
    else:
        polygon = _validated_polygon(polygon)
        trees = [t for t in db[TREES].find({"archived": {"$ne": True}}, {"_id": False}) if isinstance(t.get("latitude"), (int, float)) and isinstance(t.get("longitude"), (int, float)) and _inside(t["longitude"], t["latitude"], polygon)]
    tree_ids = [t["id"] for t in trees]
    assessments = list(db[LEAF_ASSESSMENTS].find({"tree_id": {"$in": tree_ids}}, {"_id": False}).sort("created_at", -1)) if tree_ids else []
    by_tree: dict[str, list] = {i: [] for i in tree_ids}
    for a in assessments:
        by_tree.setdefault(a["tree_id"], []).append({"assessmentId": a.get("assessment_id"), "status": a.get("status"), "classId": a.get("class_id"), "className": a.get("class_name"), "confidence": a.get("confidence"), "modelName": a.get("model_name"), "modelDisplayName": a.get("model_display_name"), "modelVersion": a.get("model_version"), "errorCode": a.get("error_code"), "createdAt": a.get("created_at"), "completedAt": a.get("completed_at"), "imageUrl": image_url(a.get("image_path"))})
    items = [{"id": t["id"], "treeCode": t.get("tree_code"), "latitude": t.get("latitude"), "longitude": t.get("longitude"), "accuracyMeters": t.get("accuracy_meters"), "altitudeMeters": t.get("altitude_meters"), "locationCapturedAt": t.get("location_captured_at"), "imageUrl": image_url(t.get("image_path")), "assessments": by_tree.get(t["id"], [])} for t in trees]
    counts = {"completed": sum(a["status"] == "COMPLETED" for values in by_tree.values() for a in values), "uncertain": sum(a["status"] == "UNCERTAIN" for values in by_tree.values() for a in values), "failed": sum(a["status"] == "FAILED" for values in by_tree.values() for a in values)}
    audit.record(db, actor, "assessment_report.generate", f"Generated {scope} assessment report for {len(items)} tree(s)", "tree", None, {"scope": scope, "treeCount": len(items), "result": "success"})
    generated_by = {
        "displayName": actor.get("display_name") or actor.get("email") or "Unknown user",
        "email": actor.get("email"),
        "role": actor.get("role"),
    }
    return {"scope": scope, "generatedAt": datetime.now(timezone.utc), "generatedBy": generated_by,
            "treeCount": len(items), "assessmentCounts": counts, "items": items}


def area_count(db: Database, polygon: list[list[float]]) -> int:
    polygon = _validated_polygon(polygon)
    return sum(1 for t in db[TREES].find({"archived": {"$ne": True}}, {"_id": False, "latitude": 1, "longitude": 1})
               if isinstance(t.get("latitude"), (int, float)) and isinstance(t.get("longitude"), (int, float)) and _inside(t["longitude"], t["latitude"], polygon))
