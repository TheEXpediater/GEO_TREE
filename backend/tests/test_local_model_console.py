"""Local model console isolation, dataset, snapshot and real head-training tests."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import threading
import time
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.ai.config import AiSettings
from app.config import Settings, local_mongo_uri
from app.local_model_console import CLASS_NAMES, LocalModelConsole, assign_stratified_group_splits
from app.main import create_app
from tests.conftest import CLASS_COLORS, FakeExtractor, leaf_image


@contextmanager
def _console_client(tmp_path, db, fake_extractor: FakeExtractor, login_password: str = "admin123"):
    model_dir = tmp_path / "bundled"
    model_dir.mkdir(exist_ok=True)
    settings = AiSettings(enabled=True, data_dir=tmp_path / "ai", min_images_per_class=3,
                          worker_enabled=False, preload_backbone=False)
    app_settings = replace(
        Settings(
            environment="development", jwt_secret="geo-tree-test-secret-at-least-32-bytes-long",
            upload_dir=tmp_path / "uploads", ai=settings,
        ),
        local_model_console_enabled=True,
        local_model_console_data_dir=tmp_path / "console-data",
        bundled_model_dir=model_dir,
        code_revision="test-revision",
    )
    with TestClient(create_app(settings=app_settings, database=db, feature_extractor=fake_extractor)) as client:
        login = client.post("/api/v1/auth/login", json={"email": "admin@gmail.com", "password": login_password})
        assert login.status_code == 200
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        class_list = client.get("/api/v1/admin/classifiers", headers=headers).json()["items"]
        classes = {row["name"]: row["id"] for row in class_list}
        console: LocalModelConsole = client.app.state.local_model_console
        assert console is not None
        assert client.get("/api/v1/local-model-console/capabilities", headers=headers).json() == {"enabled": True}
        head_path = model_dir / "classifier_head.json"
        head_path.write_text(json.dumps({
            "formatVersion": 1, "modelVersion": 4, "embeddingModel": fake_extractor.cache_key,
            "embeddingDimension": 384,
            "classes": [{"index": i, "classId": classes[name], "name": name} for i, name in enumerate(CLASS_NAMES)],
            "weights": np.zeros((3, 384)).tolist(), "bias": [0.0, 0.0, 0.0],
            "mean": np.zeros(384).tolist(), "scale": np.ones(384).tolist(),
        }), encoding="utf-8")
        backbone_path = model_dir / "dinov2_vits14_336.onnx"
        backbone_path.write_bytes(b"test-only fake Android backbone")
        (model_dir / "manifest.json").write_text(json.dumps({
            "formatVersion": 1, "model": "dinov2_vits14", "modelDisplayName": "DINOv2 ViT-S/14",
            "embeddingModel": fake_extractor.cache_key, "embeddingDimension": 384,
            "preprocessing": {"version": 1, "imageSize": 336, "resizeShortSide": 384,
                              "resample": "pillow-bicubic", "crop": "center", "layout": "NCHW",
                              "mean": [0.485, 0.456, 0.406], "std": [0.229, 0.224, 0.225]},
            "backbone": {"file": backbone_path.name, "sha256": hashlib.sha256(backbone_path.read_bytes()).hexdigest()},
            "head": {"file": "classifier_head.json", "sha256": hashlib.sha256(head_path.read_bytes()).hexdigest()},
        }), encoding="utf-8")
        yield client, headers


def _add(client: TestClient, headers: dict, label: str, split: str, group: str, seed: int):
    response = client.post(
        "/api/v1/local-model-console/dataset/upload",
        data={"label": label, "split": split, "capture_group": group, "source": "test fixture"},
        files=[("files", (f"{label}-{group}-{seed}.png", leaf_image(CLASS_COLORS[label], seed), "image/png"))],
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


def _fill(client: TestClient, headers: dict):
    rows = []
    seed = 10000
    for label in CLASS_NAMES:
        for split, groups in (("train", ("train-a", "train-b")), ("validation", ("validation-a",)),
                              ("test", ("test-a", "test-b"))):
            for group in groups:
                rows.extend(_add(client, headers, label, split, f"{label}-{group}", seed)["uploaded"])
                seed += 1
    return rows


def test_local_database_guard_rejects_atlas_and_accepts_only_local_mongo():
    assert local_mongo_uri("mongodb://localhost:27018")
    assert local_mongo_uri("mongodb://mongodb:27017")
    assert not local_mongo_uri("mongodb+srv://cluster.example.net/geo_tree")
    assert not local_mongo_uri("mongodb://192.168.1.10:27017/geo_tree")


def test_console_router_is_not_mounted_for_production_atlas_configuration(tmp_path, db, fake_extractor):
    ai_settings = AiSettings(enabled=True, data_dir=tmp_path / "ai", worker_enabled=False, preload_backbone=False)
    settings = Settings(environment="production", mongo_uri="mongodb+srv://atlas.example.net/geo_tree",
                         jwt_secret="geo-tree-test-secret-at-least-32-bytes-long", ai=ai_settings,
                         local_model_console_enabled=True, local_model_console_database="geo_tree_model_console",
                         local_model_console_data_dir=tmp_path / "console-data", bundled_model_dir=tmp_path / "bundle")
    with TestClient(create_app(settings=settings, database=db, feature_extractor=fake_extractor)) as client:
        assert client.app.state.local_model_console is None
        assert client.get("/api/v1/local-model-console/status").status_code == 404


def test_local_admin_password_recovery_authenticates_and_survives_app_restart(tmp_path, fake_extractor):
    import mongomock

    from app.auth.security import hash_password, verify_password
    from scripts.reset_local_admin_password import reset_existing_local_admin_password

    db = mongomock.MongoClient(tz_aware=True)["geo_tree"]
    new_password = "local-recovery-pass-2026"
    with _console_client(tmp_path, db, fake_extractor) as (client, _headers):
        account_before = db.users.find_one({"email": "admin@gmail.com"})
        unrelated = {"email": "keep@example.test", "password_hash": hash_password("unrelated-secret"),
                     "display_name": "Keep", "role": "FIELD_TESTER"}
        db.users.insert_one(unrelated)
        unrelated_before = db.users.find_one({"email": unrelated["email"]})

        assert client.get("/api/v1/local-model-console/status").status_code == 401
        assert client.post("/api/v1/auth/login", json={"email": "admin@gmail.com", "password": "wrong-password"}).status_code == 401
        assert reset_existing_local_admin_password(db, "ADMIN@GMAIL.COM", new_password) == "admin@gmail.com"

        account_after = db.users.find_one({"email": "admin@gmail.com"})
        assert account_after["role"] == account_before["role"] == "ADMIN"
        assert account_after["display_name"] == account_before["display_name"]
        assert account_after["password_hash"] != account_before["password_hash"]
        assert account_after["password_hash"].startswith("$2")
        assert verify_password(new_password, account_after["password_hash"])
        assert db.users.find_one({"email": unrelated["email"]}) == unrelated_before
        assert db.users.count_documents({"email": "admin@gmail.com"}) == 1

        assert client.post("/api/v1/auth/login", json={"email": "admin@gmail.com", "password": "admin123"}).status_code == 401
        login = client.post("/api/v1/auth/login", json={"email": "admin@gmail.com", "password": new_password})
        assert login.status_code == 200
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        assert client.get("/api/v1/auth/me", headers=headers).status_code == 200
        assert client.get("/api/v1/local-model-console/status", headers=headers).status_code == 200

    # A fresh app lifespan over the same persistent database models a backend/Docker restart.
    with _console_client(tmp_path, db, fake_extractor, login_password=new_password) as (client, headers):
        assert client.get("/api/v1/auth/me", headers=headers).status_code == 200
        assert client.get("/api/v1/local-model-console/status", headers=headers).status_code == 200


def test_stratified_split_keeps_capture_groups_together_and_is_deterministic():
    rows = [{"id": f"{label}-{i}", "className": label, "sha256": f"sha-{label}-{i}", "captureGroup": f"g{i // 2}"}
            for label in CLASS_NAMES for i in range(12)]
    first = assign_stratified_group_splits(rows, seed=33)
    assert first == assign_stratified_group_splits(rows, seed=33)
    assert first != assign_stratified_group_splits(rows, seed=34)
    for label in CLASS_NAMES:
        assert {first[f"{label}-{i}"] for i in range(12)} == {"train", "validation", "test"}
        assert all(first[f"{label}-{i}"] == first[f"{label}-{i + 1}"] for i in range(0, 12, 2))
    with pytest.raises(ValueError, match="at least 4 distinct"):
        assign_stratified_group_splits([{"id": str(i), "className": "Healthy", "sha256": str(i)} for i in range(2)])


def test_dataset_upload_validation_duplicate_metadata_edit_and_delete(tmp_path, db, fake_extractor):
    with _console_client(tmp_path, db, fake_extractor) as (client, headers):
        status = client.get("/api/v1/local-model-console/status", headers=headers)
        assert status.status_code == 200
        bundled = status.json()["models"]["bundledAndroidModel"]
        assert bundled["version"] == 4 and bundled["inputShape"] == [1, 3, 336, 336]
        assert bundled["backboneSha256"] and bundled["compatible"] is True
        valid = leaf_image(CLASS_COLORS["Healthy"], 201)
        first = client.post("/api/v1/local-model-console/dataset/upload", data={"label": "Healthy", "split": "train"},
                            files=[("files", ("nested\\leaf.png", valid, "image/png")),
                                   ("files", ("bad.bin", b"not an image", "application/octet-stream"))], headers=headers)
        assert first.status_code == 201
        body = first.json()
        assert len(body["uploaded"]) == 1 and body["uploaded"][0]["originalFilename"] == "leaf.png"
        assert body["rejected"][0]["code"] == "UNSUPPORTED_IMAGE"
        duplicate = client.post("/api/v1/local-model-console/dataset/upload", data={"label": "Healthy", "split": "test"},
                                files=[("files", ("copy.png", valid, "image/png"))], headers=headers)
        assert duplicate.status_code == 201
        assert duplicate.json()["rejected"][0]["code"] == "DUPLICATE_IMAGE"
        image_id = body["uploaded"][0]["id"]
        changed = client.patch(f"/api/v1/local-model-console/dataset/{image_id}",
                               json={"className": "Spotting", "split": "validation", "captureGroup": "session-1",
                                     "metadata": {"source": "camera"}}, headers=headers)
        assert changed.status_code == 200 and changed.json()["className"] == "Spotting"
        assert client.get("/api/v1/local-model-console/dataset", params={"search": "session-1"}, headers=headers).json()["total"] == 1
        assert client.delete(f"/api/v1/local-model-console/dataset/{image_id}", headers=headers).status_code == 204
        assert client.get(f"/api/v1/local-model-console/dataset/{image_id}/file", headers=headers).status_code == 404


def test_dataset_snapshot_rejects_group_leakage_and_freezes_source_images(tmp_path, db, fake_extractor):
    with _console_client(tmp_path, db, fake_extractor) as (client, headers):
        image = _add(client, headers, "Healthy", "train", "shared-capture", 301)["uploaded"][0]
        leaked = _add(client, headers, "Healthy", "test", "shared-capture", 302)["uploaded"][0]
        bad = client.post("/api/v1/local-model-console/snapshots", json={}, headers=headers)
        assert bad.status_code == 409 and bad.json()["error"]["code"] == "SPLIT_LEAKAGE"
        client.delete(f"/api/v1/local-model-console/dataset/{image['id']}", headers=headers)
        client.delete(f"/api/v1/local-model-console/dataset/{leaked['id']}", headers=headers)
        _fill(client, headers)
        created = client.post("/api/v1/local-model-console/snapshots", json={}, headers=headers)
        assert created.status_code == 201, created.text
        snapshot = created.json()
        assert snapshot["immutable"] is True and snapshot["sourceCount"] == 15
        source_image = client.get("/api/v1/local-model-console/dataset", headers=headers).json()["items"][0]
        client.delete(f"/api/v1/local-model-console/dataset/{source_image['id']}", headers=headers)
        stored = db.client["geo_tree_model_console"].console_snapshots.find_one({"id": snapshot["id"]})
        assert stored["immutable"] is True and len(stored["members"]) == 15
        assert all((tmp_path / "console-data" / member["storedPath"]).is_file() for member in stored["members"])


def test_training_evaluates_candidate_registers_checksum_and_approves_only_compatible_model(tmp_path, db, fake_extractor):
    with _console_client(tmp_path, db, fake_extractor) as (client, headers):
        _fill(client, headers)
        snapshot = client.post("/api/v1/local-model-console/snapshots", json={}, headers=headers).json()
        queued = client.post("/api/v1/local-model-console/training-runs", json={"snapshotId": snapshot["id"], "seed": 42}, headers=headers)
        assert queued.status_code == 202
        run_id = queued.json()["id"]
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            result = client.get(f"/api/v1/local-model-console/training-runs/{run_id}", headers=headers).json()
            if result["status"] not in {"QUEUED", "RUNNING"}:
                break
            time.sleep(0.02)
        assert result["status"] == "COMPLETE", result
        assert result["validationMetrics"]["samples"] == 3
        assert result["testMetrics"]["samples"] == 6
        assert result["testMetrics"]["correct"] <= 6
        assert result["gate"]["status"] == "PASS"
        assert result["manifest"]["datasetSnapshotId"] == snapshot["id"]
        assert result["manifest"]["codeRevision"] == "test-revision"
        approved = client.post(f"/api/v1/local-model-console/models/{result['modelVersion']}/approve", json={}, headers=headers)
        assert approved.status_code == 200 and approved.json()["approved"] is True
        unavailable = client.post("/api/v1/local-model-console/apk-builds", json={"modelVersion": result["modelVersion"]}, headers=headers)
        assert unavailable.status_code == 503 and unavailable.json()["error"]["code"] == "APK_BUILDER_UNAVAILABLE"
        registry = client.get("/api/v1/local-model-console/models", headers=headers).json()
        assert registry["approvedVersion"] == result["modelVersion"]
        console = client.app.state.local_model_console
        model_doc = db.client["geo_tree_model_console"].console_models.find_one({"version": result["modelVersion"]}, {"_id": False})
        snapshot_doc = db.client["geo_tree_model_console"].console_snapshots.find_one({"id": snapshot["id"]}, {"_id": False})
        test_members = [member for member in snapshot_doc["members"] if member["split"] == "test"]
        test_features = {member["imageId"]: fake_extractor.extract([
            (tmp_path / "console-data" / member["storedPath"]).read_bytes()
        ])[0] for member in test_members}
        baseline = console._score_bundled(test_members, test_features, snapshot_doc["classIds"])
        assert baseline["source"] == "currently approved local candidate" and baseline["comparable"] is True
        assert baseline["metrics"]["samples"] == len(test_members)
        export_dir = console._write_android_export(model_doc)
        export_manifest = json.loads((export_dir / "manifest.json").read_text(encoding="utf-8"))
        assert "evaluation" not in export_manifest and "exportParity" not in export_manifest
        assert hashlib.sha256((export_dir / "classifier_head.json").read_bytes()).hexdigest() == export_manifest["head"]["sha256"]
        assert (export_dir / "dinov2_vits14_336.onnx").read_bytes() == b"test-only fake Android backbone"

        builder_path = Path(__file__).resolve().parents[2] / "tools" / "local_model_console" / "apk_builder.py"
        spec = importlib.util.spec_from_file_location("geo_tree_local_apk_builder_test", builder_path)
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        source_model_dir = tmp_path / "repo" / "android" / "app" / "src" / "main" / "assets" / "leaf_model"
        source_model_dir.mkdir(parents=True)
        for filename in ("manifest.json", "classifier_head.json", "dinov2_vits14_336.onnx"):
            (source_model_dir / filename).write_bytes((console.bundled_model_dir / filename).read_bytes())
        builder.MODEL_DATA = tmp_path / "console-data"
        builder.SOURCE = tmp_path / "repo"
        validated_dir, validated_manifest, _ = builder._validate_export(result["modelVersion"])
        assert validated_dir == export_dir and validated_manifest["head"]["sha256"] == export_manifest["head"]["sha256"]
        gradle_file = source_model_dir.parents[3] / "build.gradle.kts"
        gradle_file.write_text('android {\n    defaultConfig {\n        versionCode = 14\n        versionName = "0.8.3"\n    }\n}\n', encoding="utf-8")
        assert builder._app_base_version(tmp_path / "repo") == (14, "0.8.3")
        builder._set_app_version(tmp_path / "repo", 15, "0.8.3+local.1.model.1")
        assert builder._app_base_version(tmp_path / "repo") == (15, "0.8.3+local.1.model.1")

        artifact = tmp_path / "console-data" / result["manifest"]["artifactPath"]
        artifact.write_bytes(b"tampered")
        reject = client.post(f"/api/v1/local-model-console/models/{result['modelVersion']}/approve", json={}, headers=headers)
        assert reject.status_code == 409 and reject.json()["error"]["code"] == "CONSOLE_MODEL_CHECKSUM"


def test_apk_build_history_download_checksum_and_approval_requirement(tmp_path, db, fake_extractor):
    with _console_client(tmp_path, db, fake_extractor) as (client, headers):
        blocked = client.post("/api/v1/local-model-console/apk-builds", json={"modelVersion": 1}, headers=headers)
        assert blocked.status_code == 409 and blocked.json()["error"]["code"] == "CONSOLE_MODEL_NOT_APPROVED"
        console = client.app.state.local_model_console
        relative = "builds/test-build/GEO_Tree-test.apk"
        artifact = tmp_path / "console-data" / relative
        artifact.parent.mkdir(parents=True)
        artifact.write_bytes(b"APK test fixture")
        digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
        db.client["geo_tree_model_console"].console_builds.insert_one({
            "id": "a" * 32, "modelVersion": 1, "buildNumber": 1, "status": "COMPLETE",
            "createdAt": console._now(), "logs": ["build complete"],
            "result": {"apkPath": relative, "verifiedSha256": digest, "sha256": digest, "fileSize": artifact.stat().st_size},
        })
        assert client.get("/api/v1/local-model-console/apk-builds", headers=headers).json()["items"][0]["id"] == "a" * 32
        assert client.get(f"/api/v1/local-model-console/apk-builds/{'a' * 32}/download").status_code == 401
        downloaded = client.get(f"/api/v1/local-model-console/apk-builds/{'a' * 32}/download", headers=headers)
        assert downloaded.status_code == 200 and downloaded.content == b"APK test fixture"
        artifact.write_bytes(b"tampered")
        changed = client.get(f"/api/v1/local-model-console/apk-builds/{'a' * 32}/download", headers=headers)
        assert changed.status_code == 409 and changed.json()["error"]["code"] == "CONSOLE_BUILD_ARTIFACT_CHECKSUM"


def test_run_cancellation_stops_before_model_registration(tmp_path, db, fake_extractor):
    class BlockingExtractor:
        model_name = fake_extractor.model_name
        display_name = fake_extractor.display_name
        dimension = fake_extractor.dimension
        cache_key = fake_extractor.cache_key

        def __init__(self):
            self.started = threading.Event()
            self.release = threading.Event()

        def extract(self, images):
            self.started.set()
            self.release.wait(3)
            return fake_extractor.extract(images)

        def status(self):
            return fake_extractor.status()

    with _console_client(tmp_path, db, fake_extractor) as (client, headers):
        _fill(client, headers)
        snapshot = client.post("/api/v1/local-model-console/snapshots", json={}, headers=headers).json()
        blocked = BlockingExtractor()
        client.app.state.local_model_console.extractor = blocked
        queued = client.post("/api/v1/local-model-console/training-runs", json={"snapshotId": snapshot["id"]}, headers=headers).json()
        assert blocked.started.wait(2)
        client.post(f"/api/v1/local-model-console/training-runs/{queued['id']}/cancel", json={}, headers=headers)
        blocked.release.set()
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            result = client.get(f"/api/v1/local-model-console/training-runs/{queued['id']}", headers=headers).json()
            if result["status"] == "CANCELLED":
                break
            time.sleep(0.02)
        assert result["status"] == "CANCELLED"
        assert db.client["geo_tree_model_console"].console_models.count_documents({}) == 0
