from __future__ import annotations

import importlib.util
from pathlib import Path


def _builder_module():
    builder_path = Path(__file__).resolve().parents[2] / "tools" / "local_model_console" / "apk_builder.py"
    spec = importlib.util.spec_from_file_location("geo_tree_apk_builder_fingerprint_test", builder_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_android_source_fingerprint_is_cached_and_invalidates_changed_inputs(tmp_path, monkeypatch):
    builder = _builder_module()
    source = tmp_path / "source"
    (source / "android" / "app").mkdir(parents=True)
    (source / "gradle").mkdir()
    (source / "android" / "app" / "build.gradle.kts").write_text(
        'android { defaultConfig { versionCode = 16; versionName = "0.8.5" } }', encoding="utf-8"
    )
    (source / "android" / "app" / "src.kt").write_text("first", encoding="utf-8")
    (source / "android" / "build").mkdir()
    (source / "android" / "build" / "large-output.bin").write_bytes(b"generated build output")
    for name in ("gradlew", "gradle.properties", "settings.gradle.kts", "build.gradle.kts"):
        (source / name).write_text(name, encoding="utf-8")
    (source / "gradle" / "wrapper.properties").write_text("wrapper", encoding="utf-8")
    monkeypatch.setattr(builder, "SOURCE", source)
    monkeypatch.setattr(builder, "_FINGERPRINT_CACHE", None)

    first = builder.source_fingerprint()
    assert first["versionName"] == "0.8.5" and first["versionCode"] == 16
    original_sha = builder._sha
    monkeypatch.setattr(builder, "_sha", lambda _path: (_ for _ in ()).throw(AssertionError("cache missed")))
    assert builder.source_fingerprint() == first
    (source / "android" / "build" / "large-output.bin").write_bytes(b"changed generated output")
    assert builder.source_fingerprint() == first

    monkeypatch.setattr(builder, "_sha", original_sha)
    (source / "android" / "app" / "src.kt").write_text("changed source", encoding="utf-8")
    changed = builder.source_fingerprint()
    assert changed["sourceSha256"] != first["sourceSha256"]
