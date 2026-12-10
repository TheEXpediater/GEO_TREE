"""Local model console isolation, dataset, snapshot and real head-training tests."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import threading
import time
import zipfile
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.ai.config import AiSettings
from app.ai.head import fit_head
from app.core.config import Settings, local_mongo_uri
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
        # Training and APK endpoints are Super Admin only; the role is read from MongoDB per request.
        db.users.update_one({"email": "admin@gmail.com"}, {"$set": {"role": "SUPER_ADMIN"}})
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

    from app.core.auth.security import hash_password, verify_password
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
        assert account_after["role"] == account_before["role"] == "SUPER_ADMIN"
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
        console_db = db.client["geo_tree_model_console"]
        assert console_db.console_runs.count_documents({}) == 0
        valid = leaf_image(CLASS_COLORS["Healthy"], 201)
        first = client.post("/api/v1/local-model-console/dataset/upload", data={"label": "Healthy", "split": "train"},
                            files=[("files", ("nested\\leaf.png", valid, "image/png")),
                                   ("files", ("bad.bin", b"not an image", "application/octet-stream"))], headers=headers)
        assert first.status_code == 201
        body = first.json()
        assert len(body["uploaded"]) == 1 and body["uploaded"][0]["originalFilename"] == "leaf.png"
        assert body["rejected"][0]["code"] == "UNSUPPORTED_IMAGE"
        assert console_db.console_runs.count_documents({}) == 0
        duplicate = client.post("/api/v1/local-model-console/dataset/upload", data={"label": "Healthy", "split": "test"},
                                files=[("files", ("copy.png", valid, "image/png"))], headers=headers)
        assert duplicate.status_code == 201
        assert duplicate.json()["rejected"][0]["code"] == "DUPLICATE_IMAGE"
        assert console_db.console_runs.count_documents({}) == 0
        image_id = body["uploaded"][0]["id"]
        changed = client.patch(f"/api/v1/local-model-console/dataset/{image_id}",
                               json={"className": "Spotting", "split": "validation", "captureGroup": "session-1",
                                     "metadata": {"source": "camera"}}, headers=headers)
        assert changed.status_code == 200 and changed.json()["className"] == "Spotting"
        assert console_db.console_runs.count_documents({}) == 0
        assert client.get("/api/v1/local-model-console/dataset", params={"search": "session-1"}, headers=headers).json()["total"] == 1
        assert client.delete(f"/api/v1/local-model-console/dataset/{image_id}", headers=headers).status_code == 204
        assert console_db.console_runs.count_documents({}) == 0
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
        assert export_manifest["training"]["jobId"] == model_doc.get("trainingRunId")
        assert export_manifest["training"]["datasetVersion"] == model_doc["manifest"].get("datasetVersion")
        assert export_manifest["training"]["datasetSnapshotId"] == snapshot["id"]
        assert export_manifest["training"]["immutableSnapshotRecorded"] is True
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


def test_explicit_experimental_apk_build_preserves_unapproved_candidate(tmp_path, db, fake_extractor, monkeypatch):
    with _console_client(tmp_path, db, fake_extractor) as (client, headers):
        console = client.app.state.local_model_console
        artifact = console._path("models/model_v18.npz")
        artifact.parent.mkdir(parents=True, exist_ok=True)
        class_ids = {name: f"class-{index}" for index, name in enumerate(CLASS_NAMES)}
        head = fit_head(np.eye(3, 384, dtype=np.float32), list(class_ids.values()),
                        list(class_ids.values()), seed=42)
        head.save(artifact)
        digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
        console.db.console_models.insert_one({
            "version": 18, "status": "EVALUATED", "approved": False,
            "registrySource": "local_model_console", "trainingRunId": "run-v18",
            "manifest": {"artifactPath": "models/model_v18.npz", "artifactSha256": digest,
                         "architecture": "dinov2_vits14", "classOrder": list(CLASS_NAMES),
                         "classIds": class_ids, "preprocessing": {"embeddingModel": fake_extractor.cache_key},
                         "gate": {"status": "PASS"}},
        })
        standard = client.post("/api/v1/local-model-console/apk-builds", json={"modelVersion": 18}, headers=headers)
        assert standard.status_code == 409 and standard.json()["error"]["code"] == "CONSOLE_MODEL_NOT_APPROVED"

        monkeypatch.setattr(console, "_android_build_inputs", lambda: {
            "sourceSha256": "d" * 64, "versionCode": 16, "versionName": "0.8.5",
            "buildSettingsSha256": "e" * 64,
        })
        monkeypatch.setattr(console, "_write_android_export", lambda _model, **_kwargs: console.root)
        completed = threading.Event()
        def finish_without_builder(build_id, _version, _number, _source, experimental=False):
            assert experimental is True
            console._build_threads.pop(build_id, None)
            console._build_lock.release()
            completed.set()
        monkeypatch.setattr(console, "_run_build", finish_without_builder)

        experimental = client.post("/api/v1/local-model-console/apk-builds",
                                   json={"modelVersion": 18, "buildNumber": 19, "experimental": True},
                                   headers=headers)
        assert experimental.status_code == 202, experimental.text
        build = experimental.json()
        assert build["releaseStatus"] == "EXPERIMENTAL" and build["experimental"] is True
        assert build["modelVersion"] == 18 and build["buildNumber"] == 19 and build["versionCode"] == 35
        assert build["releaseVersion"] == "0.8.5+local.19.experimental.model.18"
        assert completed.wait(2)
        stored = console.db.console_models.find_one({"version": 18})
        assert stored["approved"] is False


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
            "result": {"apkPath": relative, "verifiedSha256": digest, "sha256": digest, "fileSize": artifact.stat().st_size, "modelVersion": 1},
        })
        assert client.get("/api/v1/local-model-console/apk-builds", headers=headers).json()["items"][0]["id"] == "a" * 32
        assert client.get(f"/api/v1/local-model-console/apk-builds/{'a' * 32}/download").status_code == 401
        downloaded = client.get(f"/api/v1/local-model-console/apk-builds/{'a' * 32}/download", headers=headers)
        assert downloaded.status_code == 200 and downloaded.content == b"APK test fixture"
        artifact.write_bytes(b"tampered")
        changed = client.get(f"/api/v1/local-model-console/apk-builds/{'a' * 32}/download", headers=headers)
        assert changed.status_code == 409 and changed.json()["error"]["code"] == "CONSOLE_BUILD_ARTIFACT_CHECKSUM"


def test_completed_admin_training_candidate_is_selectable_without_approval(tmp_path, db, fake_extractor):
    with _console_client(tmp_path, db, fake_extractor) as (client, _headers):
        console = client.app.state.local_model_console
        assert console is not None
        version = 16
        artifact = console._path(f"registry/models/v{version}/candidate.npz")
        artifact.parent.mkdir(parents=True)
        class_ids = ["healthy", "spotting", "mildew"]
        np.savez(artifact, class_ids=np.asarray(class_ids), weights=np.zeros((3, fake_extractor.dimension)),
                 bias=np.zeros(3), mean=np.zeros(fake_extractor.dimension), scale=np.ones(fake_extractor.dimension),
                 c=np.asarray(1.0))
        digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
        model_id, run_id = "source-model-v16", "completed-run-v16"
        db.ai_models.insert_one({"id": model_id, "model_version": version})
        db.ai_jobs.insert_one({"id": run_id, "model_version": version, "status": "COMPLETE"})
        console.db.console_models.insert_one({
            "version": version, "status": "READY", "approved": False, "registrySource": "geo_tree.ai_models",
            "sourceModelId": model_id, "sourceTrainingRunId": run_id, "createdAt": console._now(),
            "manifest": {
                "version": version, "architecture": "DINOv2 ViT-S/14", "modelDisplayName": "DINOv2 ViT-S/14",
                "classOrder": list(CLASS_NAMES), "classIds": dict(zip(CLASS_NAMES, class_ids)),
                "preprocessing": {"embeddingModel": fake_extractor.cache_key, "embeddingDimension": fake_extractor.dimension, "imageSize": 336},
                "artifactPath": artifact.relative_to(console.root).as_posix(), "artifactSha256": digest,
            },
        })

        item = next(row for row in console.models()["items"] if row["version"] == version)
        assert item["eligibleForApk"] is True
        assert item["releaseEligibility"] == "TRAINED_CANDIDATE"
        assert item["approved"] is False


def test_apk_cache_requires_matching_inputs_and_verified_model_artifact(tmp_path, db, fake_extractor, monkeypatch):
    with _console_client(tmp_path, db, fake_extractor) as (client, _headers):
        console = client.app.state.local_model_console
        model_bytes = b"candidate model artifact"
        model_path = console._path("models/model_v7.npz")
        model_path.parent.mkdir(parents=True, exist_ok=True)
        model_path.write_bytes(model_bytes)
        model_digest = hashlib.sha256(model_bytes).hexdigest()
        console.db.console_models.insert_one({
            "version": 7, "approved": True,
            "manifest": {"artifactPath": "models/model_v7.npz", "artifactSha256": model_digest,
                         "preprocessing": {"embeddingModel": fake_extractor.cache_key},
                         "classOrder": list(CLASS_NAMES)},
        })
        inputs = {"sourceSha256": "a" * 64, "versionCode": 14, "versionName": "0.8.3",
                  "buildSettingsSha256": "b" * 64}
        monkeypatch.setattr(console, "_android_build_inputs", lambda: dict(inputs))

        apk_relative = "builds/cache-test/model-v7.apk"
        apk_path = console._path(apk_relative)
        apk_path.parent.mkdir(parents=True, exist_ok=True)
        apk_path.write_bytes(b"verified model v7 apk")
        apk_digest = hashlib.sha256(apk_path.read_bytes()).hexdigest()
        stable = {"modelVersion": 7, "modelArtifactSha256": model_digest,
                  "androidSourceSha256": inputs["sourceSha256"], "baseVersionCode": inputs["versionCode"],
                  "baseVersionName": inputs["versionName"], "buildSettingsSha256": inputs["buildSettingsSha256"]}
        release_version, version_code = "0.8.3+local.7.model.7", 21
        cache_key = console._cache_key(stable, release_version, version_code)
        console.db.console_builds.insert_one({
            "id": "b" * 32, **stable, "cacheKey": cache_key, "modelVersion": 7,
            "status": "COMPLETE", "createdAt": console._now(),
            "result": {"modelVersion": 7, "apkPath": apk_relative, "apkVersion": release_version,
                       "versionCode": version_code, "verifiedSha256": apk_digest,
                       "sha256": apk_digest, "fileSize": apk_path.stat().st_size},
        })

        cached = console.cached_build(7)
        assert cached["id"] == "b" * 32 and cached["result"]["modelVersion"] == 7
        inputs["sourceSha256"] = "c" * 64
        assert console.cached_build(7) is None  # changed Android source cannot reuse the old APK
        inputs["sourceSha256"] = "a" * 64
        apk_path.write_bytes(b"tampered")
        assert console.cached_build(7) is None  # the persistent file is rechecked on every hit


def test_apk_build_duplicate_request_reuses_in_progress_build_and_failed_rows_retry(tmp_path, db, fake_extractor, monkeypatch):
    with _console_client(tmp_path, db, fake_extractor) as (client, _headers):
        console = client.app.state.local_model_console
        model_bytes = b"candidate model artifact"
        model_path = console._path("models/model_v8.npz")
        model_path.parent.mkdir(parents=True, exist_ok=True)
        model_path.write_bytes(model_bytes)
        model_digest = hashlib.sha256(model_bytes).hexdigest()
        console.db.console_models.insert_one({
            "version": 8, "approved": True,
            "manifest": {"artifactPath": "models/model_v8.npz", "artifactSha256": model_digest,
                         "preprocessing": {"embeddingModel": fake_extractor.cache_key},
                         "classOrder": list(CLASS_NAMES)},
        })
        inputs = {"sourceSha256": "d" * 64, "versionCode": 14, "versionName": "0.8.3",
                  "buildSettingsSha256": "e" * 64}
        monkeypatch.setattr(console, "_android_build_inputs", lambda: dict(inputs))
        monkeypatch.setattr(console, "_write_android_export", lambda _model, **_kwargs: console.root)
        entered, release = threading.Event(), threading.Event()

        def blocked_build(build_id, _version, _number, _source, _experimental=False):
            console.db.console_builds.update_one({"id": build_id}, {"$set": {"status": "RUNNING"}})
            entered.set()
            release.wait(3)
            console.db.console_builds.update_one({"id": build_id}, {"$set": {"status": "FAILED", "error": "fixture failure"}})
            console._build_threads.pop(build_id, None)
            console._build_lock.release()

        monkeypatch.setattr(console, "_run_build", blocked_build)
        first = console.build_model(8)
        assert entered.wait(2)
        first_thread = console._build_threads[first["id"]]
        second = console.build_model(8)
        assert first["id"] == second["id"]
        release.set()
        first_thread.join(2)
        assert console.get_build(first["id"])["status"] == "FAILED"

        retry_entered, retry_release = threading.Event(), threading.Event()

        def blocked_retry(build_id, _version, _number, _source, _experimental=False):
            console.db.console_builds.update_one({"id": build_id}, {"$set": {"status": "RUNNING"}})
            retry_entered.set()
            retry_release.wait(3)
            console.db.console_builds.update_one({"id": build_id}, {"$set": {"status": "FAILED", "error": "fixture retry failure"}})
            console._build_threads.pop(build_id, None)
            console._build_lock.release()

        monkeypatch.setattr(console, "_run_build", blocked_retry)
        retry = console.build_model(8)
        assert retry["id"] == first["id"]
        assert retry_entered.wait(2)
        assert console.db.console_builds.count_documents({"cacheKey": first["cacheKey"]}) == 1
        retry_thread = console._build_threads[first["id"]]
        retry_release.set()
        retry_thread.join(2)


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


def test_source_model_import_is_idempotent_persistent_and_marks_missing_artifacts(tmp_path, db, fake_extractor):
    with _console_client(tmp_path, db, fake_extractor) as (client, _headers):
        console = client.app.state.local_model_console
        assert console is not None
        data_root = console.settings.data_dir
        model_path = data_root / "models" / "model_v4.npz"
        model_path.parent.mkdir(parents=True, exist_ok=True)
        weights = np.zeros((3, fake_extractor.dimension))
        bias = np.zeros(3)
        mean = np.zeros(fake_extractor.dimension)
        scale = np.ones(fake_extractor.dimension)
        np.savez(model_path, class_ids=np.asarray(["healthy", "spotting", "mildew"]),
                 weights=weights, bias=bias, mean=mean, scale=scale, c=np.asarray(1.0))
        artifact_sha = hashlib.sha256(model_path.read_bytes()).hexdigest()
        head_path = console.bundled_model_dir / "classifier_head.json"
        head = json.loads(head_path.read_text(encoding="utf-8"))
        head["serverArtifactSha256"] = artifact_sha
        head_path.write_text(json.dumps(head), encoding="utf-8")
        bundle_manifest_path = console.bundled_model_dir / "manifest.json"
        bundle_manifest = json.loads(bundle_manifest_path.read_text(encoding="utf-8"))
        bundle_manifest["head"]["sha256"] = hashlib.sha256(head_path.read_bytes()).hexdigest()
        bundle_manifest_path.write_text(json.dumps(bundle_manifest), encoding="utf-8")

        class_ids = ["healthy", "spotting", "mildew"]
        db.ai_models.insert_one({
            "id": "model-four", "model_version": 4, "status": "READY", "active": False,
            "backbone_display_name": "DINOv2 ViT-S/14", "embedding_model": fake_extractor.cache_key,
            "embedding_dimension": fake_extractor.dimension,
            "class_mapping": [{"index": index, "class_id": class_id, "name": name}
                               for index, (class_id, name) in enumerate(zip(class_ids, CLASS_NAMES))],
            "artifact_path": "models/model_v4.npz", "job_id": "training-run-four", "dataset_version": 91,
            "metrics": {"samples": 12, "accuracy": 0.75}, "created_at": console._now(),
        })
        db.ai_models.insert_one({
            "id": "model-six", "model_version": 6, "status": "READY", "active": False,
            "backbone_display_name": "DINOv2 ViT-S/14", "embedding_model": fake_extractor.cache_key,
            "embedding_dimension": fake_extractor.dimension,
            "class_mapping": [{"index": index, "class_id": class_id, "name": name}
                               for index, (class_id, name) in enumerate(zip(class_ids, CLASS_NAMES))],
            "artifact_path": "models/model_v6.npz", "job_id": "training-run-six", "dataset_version": 92,
            "metrics": {"samples": 9}, "created_at": console._now(),
        })

        assert console.sync_source_models() == 2
        assert console.sync_source_models() == 2
        rows = list(console.db.console_models.find({}, {"_id": False}).sort("version", 1))
        assert [row["version"] for row in rows] == [4, 6]
        baseline, missing = rows
        assert baseline["isBundledBaseline"] is True
        assert baseline["releaseEligible"] is True
        assert baseline["approved"] is False
        assert baseline["manifest"]["artifactSha256"] == artifact_sha
        persisted = console.root / baseline["manifest"]["artifactPath"]
        assert persisted.is_file() and hashlib.sha256(persisted.read_bytes()).hexdigest() == artifact_sha
        assert baseline["sourceTrainingRunId"] == "training-run-four"
        assert baseline["sourceDatasetVersion"] == 91
        assert baseline["manifest"]["evaluation"] == {"samples": 12, "accuracy": 0.75}
        assert missing["artifactAvailable"] is False
        assert missing["manifest"]["artifactPath"] is None
        assert missing["releaseEligible"] is False

    # A fresh app lifespan over the same local DB and file roots models container recreation.
    with _console_client(tmp_path, db, fake_extractor) as (client, _headers):
        console = client.app.state.local_model_console
        assert console is not None
        row = console.db.console_models.find_one({"version": 4}, {"_id": False})
        assert row["artifactAvailable"] is True
        restarted_artifact = console.root / row["manifest"]["artifactPath"]
        assert restarted_artifact.is_file()
        assert hashlib.sha256(restarted_artifact.read_bytes()).hexdigest() == artifact_sha


def test_baseline_release_registration_verifies_checksum_and_builds_real_zip(tmp_path, db, fake_extractor):
    with _console_client(tmp_path, db, fake_extractor) as (client, headers):
        console = client.app.state.local_model_console
        assert console is not None
        model_sha = "c" * 64
        console.db.console_models.insert_one({"version": 15, "isBundledBaseline": True, "artifactSha256": model_sha})
        apk_path = console._path("releases/baseline/GEO-Tree-v0.8.5-model-v15.apk")
        apk_path.parent.mkdir(parents=True, exist_ok=True)
        head = {"modelVersion": 15, "serverArtifactSha256": model_sha, "classes": []}
        head_bytes = json.dumps(head).encode("utf-8")
        manifest_bytes = json.dumps({"head": {"sha256": hashlib.sha256(head_bytes).hexdigest()}}).encode("utf-8")
        with zipfile.ZipFile(apk_path, "w") as archive:
            archive.writestr("assets/leaf_model/classifier_head.json", head_bytes)
            archive.writestr("assets/leaf_model/manifest.json", manifest_bytes)
            archive.writestr("AndroidManifest.xml", b"test APK manifest placeholder")

        console._register_baseline_release()
        release = console.db.console_releases.find_one({"releaseType": "BASELINE"}, {"_id": False})
        assert release["status"] == "READY"
        assert release["modelVersion"] == 15
        assert release["modelArtifactSha256"] == model_sha
        assert release["apkSha256"] == hashlib.sha256(apk_path.read_bytes()).hexdigest()
        assert release["buildConfigFingerprint"]
        assert release["zipPath"] and release["zipSha256"]
        zip_path = console.root / release["zipPath"]
        with zipfile.ZipFile(zip_path) as archive:
            assert archive.testzip() is None
            assert {"GEO-Tree-v0.8.5-model-v15.apk", "release-manifest.json", "SHA256SUMS.txt"}.issubset(archive.namelist())
            assert release["apkSha256"] in archive.read("SHA256SUMS.txt").decode()
            archive_manifest = json.loads(archive.read("release-manifest.json"))
            assert archive_manifest["buildConfigFingerprint"] == release["buildConfigFingerprint"]
        assert client.get(f"/api/v1/local-model-console/releases/{release['id']}/download", headers=headers).status_code == 200
        downloaded_zip = client.get(f"/api/v1/local-model-console/releases/{release['id']}/download-zip", headers=headers)
        assert downloaded_zip.status_code == 200
        assert hashlib.sha256(downloaded_zip.content).hexdigest() == release["zipSha256"]
