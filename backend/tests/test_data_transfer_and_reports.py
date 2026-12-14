import io
import csv
import hashlib
import json
import zipfile
import uuid

from mongomock.gridfs import enable_gridfs_integration
from tests.test_leaf_assessments import assessment, create_tree, sync
from app.schemas.tree import TreeOut
from app.schemas.leaf_assessment import LeafAssessmentOut

enable_gridfs_integration()


def test_export_and_report_keep_multiple_historical_assessments(client, db, auth_headers):
    tree_id = create_tree(client, auth_headers, tree_code="EXPORT-001")
    second_id = create_tree(client, auth_headers, tree_code="EXPORT-002")
    sync(client, auth_headers, assessment(tree_id))
    sync(client, auth_headers, assessment(tree_id))
    sync(client, auth_headers, assessment(second_id))
    result = client.post("/api/v1/admin/assessment-reports/preview", headers=auth_headers,
                         json={"scope": "individual", "treeIds": [tree_id]})
    assert result.status_code == 200 and len(result.json()["items"][0]["assessments"]) == 2
    group = client.post("/api/v1/admin/assessment-reports/preview", headers=auth_headers,
                        json={"scope": "selected", "treeIds": [tree_id, second_id]})
    assert group.status_code == 200 and group.json()["treeCount"] == 2
    assert {len(x["assessments"]) for x in group.json()["items"]} == {1, 2}
    exported = client.post("/api/v1/admin/data-transfer/exports/trees", headers=auth_headers,
                           json={"treeIds": [tree_id, second_id]})
    assert exported.status_code == 200
    with zipfile.ZipFile(io.BytesIO(exported.content)) as archive:
        assert {"manifest.json", "trees.csv", "assessments.csv", "activity_logs.csv"}.issubset(archive.namelist())
        assert len(archive.read("trees.csv").splitlines()) == 3
        assert len(archive.read("assessments.csv").splitlines()) == 4
    assert db.audit_log.count_documents({"action": "data_transfer.export"}) == 1


def test_import_validation_is_read_only_and_apply_requires_superadmin(client, db, auth_headers):
    tree_id = create_tree(client, auth_headers, tree_code="IMPORT-001")
    exported = client.post("/api/v1/admin/data-transfer/exports/trees", headers=auth_headers,
                           json={"treeIds": [tree_id]}).content
    validation = client.post("/api/v1/admin/data-transfer/imports/validate", headers=auth_headers,
                             files={"file": ("data.zip", exported, "application/zip")})
    assert validation.status_code == 200, validation.text
    assert validation.json()["counts"]["duplicate"] == 1
    # The validated original stage is a duplicate; applying it cannot overwrite the existing record.
    response = client.post("/api/v1/admin/data-transfer/imports/commit", headers=auth_headers,
                           json={"stageToken": validation.json()["stageToken"], "confirm": True, "password": "admin123"})
    assert response.status_code == 403
    assert db.trees.count_documents({"id": tree_id}) == 1
    db.users.update_one({"email": "admin@gmail.com"}, {"$set": {"role": "SUPER_ADMIN"}})
    rejected = client.post("/api/v1/admin/data-transfer/imports/commit", headers=auth_headers,
                           json={"stageToken": validation.json()["stageToken"], "confirm": True, "password": "wrong"})
    assert rejected.status_code == 403 and rejected.json()["error"]["code"] == "INCORRECT_PASSWORD"
    response = client.post("/api/v1/admin/data-transfer/imports/commit", headers=auth_headers,
                           json={"stageToken": validation.json()["stageToken"], "confirm": True, "password": "admin123"})
    assert response.status_code == 200 and response.json()["skipped"] == 1
    assert db.trees.count_documents({"id": tree_id}) == 1


def test_cancelled_stage_removes_persistent_package(client, db, auth_headers):
    tree_id = create_tree(client, auth_headers, tree_code="CANCEL-001")
    exported = client.post("/api/v1/admin/data-transfer/exports/trees", headers=auth_headers,
                           json={"treeIds": [tree_id]}).content
    validation = client.post("/api/v1/admin/data-transfer/imports/validate", headers=auth_headers,
                             files={"file": ("data.zip", exported, "application/zip")})
    token = validation.json()["stageToken"]
    assert db.data_transfer_stages.count_documents({}) == 1
    cancelled = client.post("/api/v1/admin/data-transfer/imports/cancel", headers=auth_headers,
                            json={"stageToken": token})
    assert cancelled.status_code == 200 and db.data_transfer_stages.count_documents({}) == 0
    assert db.data_transfer_stages.files.count_documents({}) == 0


def test_import_new_tree_and_assessments_round_trips_types_and_sync_feeds(client, db, auth_headers):
    source_id = create_tree(client, auth_headers, tree_code="ROUNDTRIP-001", notes="=SUM(1,1)")
    sync(client, auth_headers, assessment(source_id))
    sync(client, auth_headers, assessment(source_id))
    package = client.post("/api/v1/admin/data-transfer/exports/trees", headers=auth_headers,
                          json={"treeIds": [source_id]}).content
    tree_id, tree_code = str(uuid.uuid4()), "ROUNDTRIP-IMPORTED"
    rebuilt = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(package)) as source, zipfile.ZipFile(rebuilt, "w", zipfile.ZIP_DEFLATED) as target:
        manifest = json.loads(source.read("manifest.json"))
        contents = {name: source.read(name) for name in source.namelist() if name != "manifest.json"}
        for name in ("trees.csv", "assessments.csv", "activity_logs.csv"):
            rows = list(csv.DictReader(io.StringIO(contents[name].decode("utf-8-sig"))))
            for row in rows:
                if name == "trees.csv": row.update(id=tree_id, tree_code=tree_code, tree_code_normalized=tree_code)
                elif name == "assessments.csv": row.update(assessment_id=str(uuid.uuid4()), tree_id=tree_id)
                elif row.get("target_type") == "tree": row["target_id"] = tree_id
            output = io.StringIO(newline="")
            writer = csv.DictWriter(output, fieldnames=rows[0].keys() if rows else next(csv.reader(io.StringIO(contents[name].decode("utf-8-sig")))))
            writer.writeheader(); writer.writerows(rows)
            contents[name] = output.getvalue().encode("utf-8-sig")
        manifest["treeIds"] = [tree_id]
        for name, blob in contents.items(): manifest["tables"][name]["sha256"] = hashlib.sha256(blob).hexdigest()
        target.writestr("manifest.json", json.dumps(manifest).encode())
        for name, blob in contents.items(): target.writestr(name, blob)
    db.users.update_one({"email": "admin@gmail.com"}, {"$set": {"role": "SUPER_ADMIN"}})
    validated = client.post("/api/v1/admin/data-transfer/imports/validate", headers=auth_headers,
                            files={"file": ("roundtrip.zip", rebuilt.getvalue(), "application/zip")})
    assert validated.status_code == 200, validated.text
    applied = client.post("/api/v1/admin/data-transfer/imports/commit", headers=auth_headers,
                          json={"stageToken": validated.json()["stageToken"], "confirm": True, "password": "admin123"})
    assert applied.status_code == 200, applied.text
    tree = db.trees.find_one({"id": tree_id})
    assessments = list(db.leaf_assessments.find({"tree_id": tree_id}))
    assert isinstance(tree["latitude"], float) and isinstance(tree["accuracy_meters"], float)
    assert tree["notes"] == "=SUM(1,1)"  # spreadsheet-safe CSV escaping reverses on controlled import
    assert isinstance(tree["server_version"], int) and tree["server_updated_at"] is not None
    assert tree["location_captured_at"].isoformat().startswith("2026-")
    assert len(assessments) == 2 and all(isinstance(a["confidence"], float) and isinstance(a["server_version"], int) for a in assessments)
    assert client.get(f"/api/v1/trees/{tree_id}", headers=auth_headers).status_code == 200
    assert any(x["id"] == tree_id for x in client.get("/api/v1/trees/changes?after_version=0", headers=auth_headers).json()["items"])
    assert len(client.get(f"/api/v1/trees/{tree_id}/leaf-assessments", headers=auth_headers).json()["items"]) == 2
    changes = client.get("/api/v1/leaf-assessments/changes?after_version=0", headers=auth_headers).json()["items"]
    imported_assessment_ids = {a["assessment_id"] for a in assessments}
    assert {x["assessment_id"] for x in changes} >= imported_assessment_ids
    assert all(x["tree_id"] == tree_id for x in changes if x["assessment_id"] in imported_assessment_ids)
    TreeOut.from_document(tree)
    for document in assessments: LeafAssessmentOut.from_document(document)


def test_area_and_campus_reports_use_real_active_records_and_saved_history(client, db, auth_headers):
    tree_id = create_tree(client, auth_headers, tree_code="AREA-001")
    sync(client, auth_headers, assessment(tree_id))
    polygon = [[120.58, 15.13], [120.60, 15.13], [120.60, 15.16], [120.58, 15.16], [120.58, 15.13]]
    count = client.post("/api/v1/admin/assessment-reports/area/count", headers=auth_headers,
                        json={"scope": "area", "polygon": polygon})
    assert count.status_code == 200 and count.json()["treeCount"] == 1
    area = client.post("/api/v1/admin/assessment-reports/preview", headers=auth_headers,
                       json={"scope": "area", "polygon": polygon})
    assert area.status_code == 200 and area.json()["items"][0]["id"] == tree_id
    assert area.json()["items"][0]["assessments"][0]["className"] == "Spotting"
    campus = client.post("/api/v1/admin/assessment-reports/preview", headers=auth_headers,
                         json={"scope": "campus"})
    assert campus.status_code == 200 and campus.json()["treeCount"] == 1
