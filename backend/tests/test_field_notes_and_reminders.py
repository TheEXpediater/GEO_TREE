"""Modules 3.4.16 and 3.4.17: suggested checklists, notes, completion records and reminders."""

from datetime import datetime, timedelta, timezone

from mongomock.gridfs import enable_gridfs_integration

from tests.test_leaf_assessments import assessment, create_tree, sync

enable_gridfs_integration()


def maintenance(client, headers, tree_id):
    response = client.get(f"/api/v1/maintenance/trees/{tree_id}", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def test_disease_assessment_suggests_exactly_one_checklist(client, db, auth_headers):
    tree_id = create_tree(client, auth_headers, tree_code="NOTE-001")
    payload = assessment(tree_id)
    assert sync(client, auth_headers, payload).json()["result"] == "created"
    summary = maintenance(client, auth_headers, tree_id)
    assert len(summary["plans"]) == 1
    plan = summary["plans"][0]
    assert plan["source"] == "assessment" and plan["assessmentId"] == payload["assessment_id"]
    assert plan["assessmentClass"] == "Spotting"
    assert [item["title"] for item in plan["items"]] == [
        "Watering", "Pruning", "Cleaning", "Fertilization", "Follow-up inspection", "Leaf reassessment",
    ]
    assert plan["counts"]["pending"] == 6 and plan["counts"]["completed"] == 0
    # Suggested items are attributed to the system, not to the administrator who generated nothing.
    assert plan["createdBy"] == "system:assessment"
    assert all(item["status"] == "PENDING" and item["completedBy"] is None for item in plan["items"])
    # A retried sync is "unchanged" and must not add a second checklist.
    assert sync(client, auth_headers, payload).json()["result"] == "unchanged"
    assert len(maintenance(client, auth_headers, tree_id)["plans"]) == 1


def test_healthy_assessment_creates_no_suggested_checklist(client, db, auth_headers):
    tree_id = create_tree(client, auth_headers, tree_code="NOTE-002")
    payload = assessment(tree_id, class_id="class-healthy", class_name="Healthy")
    assert sync(client, auth_headers, payload).status_code == 200
    assert maintenance(client, auth_headers, tree_id)["plans"] == []


def test_schedule_completion_note_and_reminder_flow(client, db, auth_headers):
    tree_id = create_tree(client, auth_headers, tree_code="NOTE-003")
    sync(client, auth_headers, assessment(tree_id))
    plan = maintenance(client, auth_headers, tree_id)["plans"][0]
    task = plan["items"][4]  # Follow-up inspection
    due = (datetime.now(timezone.utc) + timedelta(days=2)).replace(microsecond=0)

    scheduled = client.patch(f"/api/v1/maintenance/plans/{plan['id']}/items/{task['taskId']}", headers=auth_headers,
                             json={"scheduledFor": due.isoformat()})
    assert scheduled.status_code == 200, scheduled.text
    item = next(row for row in scheduled.json()["items"] if row["taskId"] == task["taskId"])
    assert item["scheduledFor"].startswith(due.strftime("%Y-%m-%dT%H:%M"))

    completed = client.patch(f"/api/v1/maintenance/plans/{plan['id']}/items/{task['taskId']}", headers=auth_headers,
                             json={"status": "COMPLETED", "completionNote": "Inspected with the field team."})
    assert completed.status_code == 200, completed.text
    item = next(row for row in completed.json()["items"] if row["taskId"] == task["taskId"])
    assert item["status"] == "COMPLETED" and item["completedBy"] == "admin@gmail.com"
    assert item["completedAt"] is not None
    assert item["completionNote"] == "Inspected with the field team."
    assert item["status"] in [entry["action"].split(":")[1] for entry in item["history"]]

    note = client.post(f"/api/v1/maintenance/trees/{tree_id}/notes", headers=auth_headers,
                       json={"content": "Lower branches show new leaf spots."})
    assert note.status_code == 201, note.text
    assert note.json()["authorEmail"] == "admin@gmail.com"
    edited = client.patch(f"/api/v1/maintenance/notes/{note.json()['id']}", headers=auth_headers,
                          json={"content": "Lower branches show new leaf spots after rain."})
    assert edited.status_code == 200 and edited.json()["content"].endswith("after rain.")

    reminders = client.get("/api/v1/reminders", headers=auth_headers)
    assert reminders.status_code == 200, reminders.text
    assert {"SCHEDULED_INSPECTION", "PENDING_ASSESSMENT", "INCOMPLETE_TREE_RECORD", "MAINTENANCE_FOLLOW_UP"}.issubset(reminders.json()["counts"])
    target = next(row for row in reminders.json()["items"]
                  if row["treeId"] == tree_id and row["category"] == "MAINTENANCE_FOLLOW_UP")
    assert target["scheduled"] is False, "a follow-up with no scheduled activity must not carry a date"
    cancelled = client.post(f"/api/v1/reminders/{target['id']}/cancel", headers=auth_headers)
    assert cancelled.status_code == 200, cancelled.text
    remaining = client.get("/api/v1/reminders", headers=auth_headers).json()["items"]
    assert all(row["id"] != target["id"] for row in remaining)


def test_rescheduling_a_task_reminder_updates_the_checklist_schedule(client, db, auth_headers):
    tree_id = create_tree(client, auth_headers, tree_code="NOTE-004")
    sync(client, auth_headers, assessment(tree_id))
    plan = maintenance(client, auth_headers, tree_id)["plans"][0]
    task = plan["items"][0]
    first = (datetime.now(timezone.utc) + timedelta(days=1)).replace(microsecond=0)
    client.patch(f"/api/v1/maintenance/plans/{plan['id']}/items/{task['taskId']}", headers=auth_headers,
                 json={"scheduledFor": first.isoformat()})
    reminder_id = f"MAINTENANCE_FOLLOW_UP:maintenance_task:{task['taskId']}"
    assert any(row["id"] == reminder_id for row in client.get("/api/v1/reminders", headers=auth_headers).json()["items"])
    second = first + timedelta(days=5)
    moved = client.post(f"/api/v1/reminders/{reminder_id}/reschedule", headers=auth_headers,
                        json={"dueAt": second.isoformat()})
    assert moved.status_code == 200, moved.text
    stored = next(row for row in maintenance(client, auth_headers, tree_id)["plans"][0]["items"] if row["taskId"] == task["taskId"])
    assert stored["scheduledFor"].startswith(second.strftime("%Y-%m-%dT%H:%M"))
