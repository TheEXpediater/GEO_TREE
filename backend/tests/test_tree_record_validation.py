"""Section 3.4.10 — tree record validation and duplicate detection.

The API tests exercise the real registration path (``POST /api/v1/trees/sync``), which is the
path both the field app and offline synchronization use; the unit tests pin the module's own
rules. Every test uses the in-memory database from ``conftest``.
"""

import uuid

from app.modules.tree_record_validation import service
from tests.conftest import iso, tree_payload

SYNC = "/api/v1/trees/sync"
DEFAULT = {"latitude": 15.1449, "longitude": 120.5887}


def sync(client, headers, payload):
    return client.post(SYNC, json=payload, headers=headers)


def code_of(response) -> str:
    return response.json()["error"]["code"]


# Accepted records --------------------------------------------------------------------------------
def test_new_tree_id_and_new_coordinates_is_accepted(client, auth_headers, db):
    payload = tree_payload(tree_code="GEO-TAM-101", **DEFAULT)
    response = sync(client, auth_headers, payload)
    assert response.status_code == 200, response.text
    assert response.json()["result"] == "created"
    assert db.trees.count_documents({}) == 1


def test_different_tree_id_and_different_coordinates_is_accepted(client, auth_headers, db):
    payload = tree_payload(tree_code="GEO-TAM-101", **DEFAULT)
    sync(client, auth_headers, payload)
    other = tree_payload(tree_code="GEO-TAM-102", latitude=15.2000, longitude=120.6000)
    response = sync(client, auth_headers, other)
    assert response.status_code == 200, response.text
    assert db.trees.count_documents({}) == 2


def test_different_tree_id_at_the_same_coordinates_is_accepted(client, auth_headers, db):
    """Coordinates alone never make a duplicate: only the Tree ID and the pair together do."""
    sync(client, auth_headers, tree_payload(tree_code="GEO-TAM-101", **DEFAULT))
    response = sync(client, auth_headers, tree_payload(tree_code="GEO-TAM-102", **DEFAULT))
    assert response.status_code == 200, response.text
    assert db.trees.count_documents({}) == 2


def test_valid_negative_and_zero_coordinates_are_accepted(client, auth_headers, db):
    response = sync(client, auth_headers, tree_payload(tree_code="GEO-TAM-103", latitude=-0.0, longitude=0.0))
    assert response.status_code == 200, response.text
    negative = sync(client, auth_headers, tree_payload(tree_code="GEO-TAM-104", latitude=-15.1449, longitude=-120.5887))
    assert negative.status_code == 200, negative.text
    assert db.trees.count_documents({}) == 2


# Duplicates --------------------------------------------------------------------------------------
def test_same_tree_id_and_same_coordinates_is_a_duplicate_record(client, auth_headers, db):
    first = tree_payload(tree_code="GEO-TAM-201", **DEFAULT)
    sync(client, auth_headers, first)
    response = sync(client, auth_headers, tree_payload(tree_code="geo-tam-201", **DEFAULT))
    assert response.status_code == 409
    body = response.json()["error"]
    assert body["code"] == "DUPLICATE_TREE_RECORD"
    assert body["details"]["existing_id"] == first["id"]
    assert "already registered" in body["message"]
    assert db.trees.count_documents({}) == 1


def test_duplicate_never_overwrites_the_existing_record(client, auth_headers, db):
    first = tree_payload(tree_code="GEO-TAM-202", **DEFAULT)
    sync(client, auth_headers, first)
    before = db.trees.find_one({"id": first["id"]})
    response = sync(client, auth_headers, tree_payload(tree_code="GEO-TAM-202", **DEFAULT, notes="overwrite?"))
    assert response.status_code == 409
    after = db.trees.find_one({"id": first["id"]})
    assert after["notes"] == before["notes"] and after["server_version"] == before["server_version"]


def test_existing_tree_id_at_other_coordinates_is_a_duplicate_id(client, auth_headers, db):
    first = tree_payload(tree_code="GEO-TAM-203", **DEFAULT)
    sync(client, auth_headers, first)
    response = sync(client, auth_headers, tree_payload(tree_code="GEO-TAM-203", latitude=15.9000, longitude=120.9000))
    assert response.status_code == 409
    body = response.json()["error"]
    assert body["code"] == "DUPLICATE_TREE_ID"
    assert body["details"]["existing_id"] == first["id"]
    assert db.trees.count_documents({}) == 1


def test_two_duplicate_records_in_one_batch_keep_only_the_first(client, auth_headers, db):
    batch = [
        tree_payload(tree_code="GEO-TAM-204", **DEFAULT),
        tree_payload(tree_code="GEO-TAM-204", **DEFAULT),
    ]
    statuses = [sync(client, auth_headers, payload).status_code for payload in batch]
    assert statuses == [200, 409]
    assert db.trees.count_documents({}) == 1


def test_nearby_but_not_identical_coordinates_are_not_a_duplicate(client, auth_headers, db):
    """No proximity radius: a few metres apart is a different coordinate pair."""
    sync(client, auth_headers, tree_payload(tree_code="GEO-TAM-205", **DEFAULT))
    response = sync(client, auth_headers, tree_payload(tree_code="GEO-TAM-206", latitude=15.1449001, longitude=120.5887001))
    assert response.status_code == 200, response.text


# Updates and resynchronization ---------------------------------------------------------------
def test_editing_a_record_without_changing_identity_or_location_is_accepted(client, auth_headers, db):
    payload = tree_payload(tree_code="GEO-TAM-301", **DEFAULT)
    sync(client, auth_headers, payload)
    response = sync(client, auth_headers, {**payload, "notes": "shaded side", "updated_at": iso(minute=30)})
    assert response.status_code == 200, response.text
    assert response.json()["result"] == "updated"
    assert response.json()["tree"]["notes"] == "shaded side"
    assert db.trees.count_documents({}) == 1


def test_resynchronizing_the_same_record_stays_idempotent(client, auth_headers, db):
    payload = tree_payload(tree_code="GEO-TAM-302", **DEFAULT)
    first = sync(client, auth_headers, payload).json()
    second = sync(client, auth_headers, payload)
    assert second.status_code == 200
    assert second.json()["result"] == "unchanged"
    assert second.json()["tree"]["server_version"] == first["tree"]["server_version"]
    assert db.trees.count_documents({}) == 1


def test_renaming_a_tree_onto_a_free_code_is_accepted(client, auth_headers, db):
    payload = tree_payload(tree_code="GEO-TAM-303", **DEFAULT)
    sync(client, auth_headers, payload)
    response = sync(client, auth_headers, {**payload, "tree_code": "GEO-TAM-304", "updated_at": iso(minute=30)})
    assert response.status_code == 200, response.text
    assert response.json()["tree"]["tree_code"] == "GEO-TAM-304"


# Web admin edit path (Module 3.4.2 reuse) -----------------------------------------------------
def test_web_admin_edit_cannot_reuse_another_tree_id(client, auth_headers, db):
    first = tree_payload(tree_code="GEO-TAM-401", **DEFAULT)
    second = tree_payload(tree_code="GEO-TAM-402", latitude=15.3000, longitude=120.7000)
    for payload in (first, second):
        assert sync(client, auth_headers, payload).status_code == 200
    # The edited tree keeps its own GPS coordinates, so the Tree ID alone collides.
    response = client.patch(f"/api/v1/admin/trees/{second['id']}", json={"treeCode": "geo-tam-401"}, headers=auth_headers)
    assert response.status_code == 409
    assert code_of(response) == "DUPLICATE_TREE_ID"
    assert db.trees.find_one({"id": second["id"]})["tree_code"] == "GEO-TAM-402"


def test_web_admin_edit_keeping_its_own_code_is_accepted(client, auth_headers):
    payload = tree_payload(tree_code="GEO-TAM-403", **DEFAULT)
    sync(client, auth_headers, payload)
    response = client.patch(f"/api/v1/admin/trees/{payload['id']}", json={"treeCode": "geo-tam-403", "age": 9}, headers=auth_headers)
    assert response.status_code == 200, response.text
    assert response.json()["treeCode"] == "GEO-TAM-403" and response.json()["age"] == 9


# The module's own rules ---------------------------------------------------------------------
def candidate(**overrides) -> service.TreeRecordCandidate:
    values = {"tree_code": "GEO-TAM-001", "latitude": 15.1449, "longitude": 120.5887}
    values.update(overrides)
    return service.TreeRecordCandidate(**values)


def test_missing_tree_id_and_coordinates_are_field_specific_errors():
    problems = service.validate_record(service.TreeRecordCandidate(tree_code="  ", latitude=None, longitude=None))
    assert set(problems) == {"tree_code", "latitude", "longitude"}


def test_out_of_range_and_non_numeric_coordinates_are_rejected():
    assert "latitude" in service.validate_record(candidate(latitude=90.5))
    assert "latitude" in service.validate_record(candidate(latitude=-90.5))
    assert "longitude" in service.validate_record(candidate(longitude=180.5))
    assert "longitude" in service.validate_record(candidate(longitude=-180.5))
    assert "latitude" in service.validate_record(candidate(latitude="15.1449"))
    assert "longitude" in service.validate_record(candidate(longitude=float("nan")))


def test_boundary_and_negative_coordinates_are_valid():
    assert service.validate_record(candidate(latitude=0.0, longitude=0.0)) == {}
    assert service.validate_record(candidate(latitude=-90.0, longitude=180.0)) == {}
    assert service.validate_record(candidate(latitude=90.0, longitude=-180.0)) == {}


def test_own_record_is_excluded_from_the_duplicate_check(db):
    from app.repositories import tree_repository

    tree_id = str(uuid.uuid4())
    tree_repository.insert(db, {
        "id": tree_id, "tree_code": "GEO-TAM-001", "tree_code_normalized": "GEO-TAM-001",
        "latitude": 15.1449, "longitude": 120.5887, "server_version": 1,
    })
    service.ensure_savable(db, candidate(record_id=tree_id))  # does not raise
    duplicate = service.find_duplicate(db, candidate(record_id=str(uuid.uuid4())))
    assert duplicate is not None and duplicate[0] == service.DUPLICATE_TREE_RECORD


def test_exact_duplicate_detection_does_not_round_coordinates(db):
    from app.repositories import tree_repository

    tree_repository.insert(db, {
        "id": str(uuid.uuid4()), "tree_code": "GEO-TAM-002", "tree_code_normalized": "GEO-TAM-002",
        "latitude": 15.1449, "longitude": 120.5887, "server_version": 1,
    })
    assert service.find_duplicate(db, candidate(tree_code="GEO-TAM-002"))[0] == service.DUPLICATE_TREE_RECORD
    assert service.find_duplicate(db, candidate(tree_code="GEO-TAM-002", latitude=15.14491))[0] == service.DUPLICATE_TREE_ID
