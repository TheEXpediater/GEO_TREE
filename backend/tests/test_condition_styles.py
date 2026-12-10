"""The three fixed leaf-condition marker colours (Module 3.4.9).

These settings only choose marker colours: the tree's category is derived from its latest leaf
assessment. General tree tags (``/admin/tags``) must stay untouched.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.core.auth import roles
from app.core.auth.security import hash_password
from app.database.mongo import CONDITION_STYLES
from app.modules.map_filtering import condition_style_repository

FIELD_PASSWORD = "field-tester-pass-1"


def field_headers(client, db) -> dict[str, str]:
    db.users.insert_one({
        "email": "tester@example.com",
        "password_hash": hash_password(FIELD_PASSWORD),
        "display_name": "tester",
        "role": roles.FIELD_TESTER,
        "created_at": datetime.now(timezone.utc),
    })
    response = client.post("/api/v1/auth/login", json={"email": "tester@example.com", "password": FIELD_PASSWORD})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def styles(client, headers) -> dict[str, dict]:
    response = client.get("/api/v1/condition-styles", headers=headers)
    assert response.status_code == 200, response.text
    return {item["classKey"]: item for item in response.json()["items"]}


# Defaults and seeding --------------------------------------------------------------------------
def test_the_three_canonical_conditions_are_created_with_map_safe_defaults(client, auth_headers):
    items = styles(client, auth_headers)
    assert list(items) == ["healthy", "spotting", "powdery_mildew"]
    assert [items[key]["name"] for key in items] == ["Healthy", "Spotting", "Powdery Mildew"]
    assert items["healthy"]["colorKey"] == "leaf" and items["healthy"]["hexColor"] == "#2E7D4F"
    assert items["spotting"]["colorKey"] == "orange" and items["spotting"]["hexColor"] == "#E07A1F"
    # White needs a dark outline to stay visible on light map tiles.
    assert items["powdery_mildew"]["colorKey"] == "white" and items["powdery_mildew"]["hexColor"] == "#FFFFFF"
    assert items["powdery_mildew"]["outlineHex"] == "#1F3D2B"
    assert all(item["updatedAt"] for item in items.values())


def test_seeding_is_idempotent_and_never_duplicates(client, auth_headers, db):
    before = styles(client, auth_headers)
    condition_style_repository.seed(db)
    condition_style_repository.seed(db)
    assert db[CONDITION_STYLES].count_documents({}) == 3
    assert styles(client, auth_headers) == before


def test_a_saved_colour_is_not_overwritten_by_reseeding(client, auth_headers, db):
    response = client.patch("/api/v1/admin/condition-styles/spotting", json={"colorKey": "berry"}, headers=auth_headers)
    assert response.status_code == 200, response.text
    condition_style_repository.seed(db)
    client.app.state.db  # same database; restarting seeds nothing new
    assert styles(client, auth_headers)["spotting"]["colorKey"] == "berry"


def test_a_missing_default_is_filled_without_touching_the_others(client, auth_headers, db):
    db[CONDITION_STYLES].delete_one({"class_key": "spotting"})
    client.patch("/api/v1/admin/condition-styles/healthy", json={"colorKey": "olive"}, headers=auth_headers)
    items = styles(client, auth_headers)
    assert items["spotting"]["colorKey"] == "orange"
    assert items["healthy"]["colorKey"] == "olive"


# Updates ----------------------------------------------------------------------------------------
def test_admin_can_change_a_marker_colour(client, auth_headers):
    response = client.patch("/api/v1/admin/condition-styles/healthy", json={"colorKey": "forest"}, headers=auth_headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body == {**body, "classKey": "healthy", "name": "Healthy", "colorKey": "forest", "hexColor": "#1F3D2B"}
    assert styles(client, auth_headers)["healthy"]["colorKey"] == "forest"


def test_a_colour_change_is_audited(client, auth_headers, db):
    client.patch("/api/v1/admin/condition-styles/powdery_mildew", json={"colorKey": "stone"}, headers=auth_headers)
    entry = db.audit_log.find_one({"action": "condition_style.update"})
    assert entry is not None
    assert entry["target_id"] == "powdery_mildew"
    assert entry["details"] == {"from": "white", "to": "stone"}


def test_an_unchanged_colour_creates_no_audit_entry(client, auth_headers, db):
    response = client.patch("/api/v1/admin/condition-styles/spotting", json={"colorKey": "orange"}, headers=auth_headers)
    assert response.status_code == 200
    assert db.audit_log.count_documents({"action": "condition_style.update"}) == 0


@pytest.mark.parametrize("color", ["chartreuse", "", "ORANGE", "#FF0000"])
def test_unsupported_colours_are_rejected(client, auth_headers, color):
    response = client.patch("/api/v1/admin/condition-styles/healthy", json={"colorKey": color}, headers=auth_headers)
    assert response.status_code == 422, color
    assert styles(client, auth_headers)["healthy"]["colorKey"] == "leaf"


def test_class_identity_and_name_cannot_be_changed(client, auth_headers):
    for body in ({"colorKey": "leaf", "name": "Rust"}, {"colorKey": "leaf", "classKey": "healthy"}):
        response = client.patch("/api/v1/admin/condition-styles/healthy", json=body, headers=auth_headers)
        assert response.status_code == 422
    assert styles(client, auth_headers)["healthy"]["name"] == "Healthy"


def test_unknown_conditions_and_creation_are_refused(client, auth_headers):
    assert client.patch("/api/v1/admin/condition-styles/rust", json={"colorKey": "leaf"}, headers=auth_headers).status_code == 404
    # No create route exists; the three conditions are fixed.
    assert client.post("/api/v1/admin/condition-styles", json={"colorKey": "leaf"}, headers=auth_headers).status_code == 404
    assert client.delete("/api/v1/admin/condition-styles/healthy", headers=auth_headers).status_code == 405


# Authorization ----------------------------------------------------------------------------------
def test_field_testers_can_read_the_conditions(client, db):
    items = styles(client, field_headers(client, db))
    assert set(items) == {"healthy", "spotting", "powdery_mildew"}
    assert items["spotting"]["hexColor"].startswith("#")


def test_field_testers_cannot_change_a_colour(client, auth_headers, db):
    headers = field_headers(client, db)
    response = client.patch("/api/v1/admin/condition-styles/healthy", json={"colorKey": "clay"}, headers=headers)
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "ADMIN_REQUIRED"
    assert styles(client, auth_headers)["healthy"]["colorKey"] == "leaf"


def test_reading_requires_a_session(client):
    assert client.get("/api/v1/condition-styles").status_code == 401


# Legacy general tags stay independent -------------------------------------------------------------
def test_general_tree_tags_are_preserved(client, auth_headers, db):
    tag = {"id": "tag-1", "name": "North Block", "slug": "north-block", "color": "clay", "description": None,
           "created_at": datetime.now(timezone.utc), "updated_at": datetime.now(timezone.utc)}
    db.tags.insert_one(dict(tag))
    db.trees.insert_one({"id": "tree-1", "tree_code": "GEO-TAM-001", "tree_code_normalized": "GEO-TAM-001",
                         "tag_ids": ["tag-1"]})
    client.patch("/api/v1/admin/condition-styles/healthy", json={"colorKey": "sky"}, headers=auth_headers)

    stored = {key: value for key, value in db.tags.find_one({"id": "tag-1"}).items() if key != "_id"}
    # mongomock stores timestamps at millisecond precision; the fields themselves must be untouched.
    assert {key: value for key, value in stored.items() if not key.endswith("_at")} == \
        {key: value for key, value in tag.items() if not key.endswith("_at")}
    assert db.trees.find_one({"id": "tree-1"})["tag_ids"] == ["tag-1"]
    assert db.tags.count_documents({}) == 1
