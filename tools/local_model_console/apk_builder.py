"""Internal Docker service for fixed, allowlisted GEO Tree release APK builds."""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import threading
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

MODEL_DATA = Path(os.environ.get("MODEL_DATA_DIR", "/model_data")).resolve()
SOURCE = Path(os.environ.get("SOURCE_DIR", "/source")).resolve()
WORKSPACE = Path(os.environ.get("WORKSPACE_DIR", "/workspace")).resolve()
ANDROID_HOME = Path(os.environ.get("ANDROID_HOME", "/opt/android-sdk")).resolve()
EXPECTED_SIGNER = os.environ.get("EXPECTED_RELEASE_SIGNER_SHA256", "").lower().replace(":", "")
SIGNING_PROPERTIES = Path("/signing/geotree-distribution-signing.properties")
BUILD_TOOLS = ANDROID_HOME / "build-tools" / "35.0.0"
APK_ANALYZER = ANDROID_HOME / "cmdline-tools" / "latest" / "bin" / "apkanalyzer"
_BUILD_LOCK = threading.Lock()
_FINGERPRINT_LOCK = threading.Lock()
_FINGERPRINT_CACHE: tuple[str, dict[str, Any]] | None = None
CANONICAL_CLASSES = ["Healthy", "Spotting", "Powdery Mildew"]


class BuildFailure(RuntimeError):
    pass


def _sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def source_fingerprint() -> dict[str, Any]:
    """Fingerprint every checked-in Android/Gradle input used by the isolated release build."""
    excluded = {"build", ".gradle", ".kotlin", ".git", ".externalNativeBuild", "captures"}
    files = []
    for root_name in ("android", "gradle"):
        root = SOURCE / root_name
        if not root.is_dir():
            raise BuildFailure(f"Gradle input directory {root_name} is missing.")
        for current, directories, filenames in os.walk(root):
            directories[:] = sorted(directory for directory in directories if directory not in excluded)
            files.extend(Path(current) / filename for filename in filenames)
    files.extend(SOURCE / name for name in ("gradlew", "gradle.properties", "settings.gradle.kts", "build.gradle.kts"))
    files = sorted(files, key=lambda item: item.relative_to(SOURCE).as_posix())
    stat_digest = hashlib.sha256()
    for path in files:
        relative = path.relative_to(SOURCE).as_posix().encode("utf-8")
        stat = path.stat()
        stat_digest.update(len(relative).to_bytes(4, "big"))
        stat_digest.update(relative)
        stat_digest.update(stat.st_size.to_bytes(8, "big"))
        stat_digest.update(stat.st_mtime_ns.to_bytes(8, "big"))
    signature = stat_digest.hexdigest()
    global _FINGERPRINT_CACHE
    with _FINGERPRINT_LOCK:
        if _FINGERPRINT_CACHE and _FINGERPRINT_CACHE[0] == signature:
            return dict(_FINGERPRINT_CACHE[1])
        digest = hashlib.sha256()
        with ThreadPoolExecutor(max_workers=8) as workers:
            checksums = workers.map(_sha, files)
            for path, checksum in zip(files, checksums):
                relative = path.relative_to(SOURCE).as_posix().encode("utf-8")
                digest.update(len(relative).to_bytes(4, "big"))
                digest.update(relative)
                digest.update(bytes.fromhex(checksum))
    build_file = SOURCE / "android" / "app" / "build.gradle.kts"
    default_config = re.search(r"defaultConfig\s*\{(?P<body>[^}]+)\}", build_file.read_text(encoding="utf-8"), flags=re.DOTALL)
    if not default_config:
        raise BuildFailure("The Android Gradle project does not declare a parseable defaultConfig block.")
    code = re.search(r"\bversionCode\s*=\s*(\d+)", default_config.group("body"))
    name = re.search(r'\bversionName\s*=\s*"([^"\r\n]+)"', default_config.group("body"))
    if not code or not name:
        raise BuildFailure("The Android Gradle project does not declare a parseable app version.")
    result = {"sourceSha256": digest.hexdigest(), "versionCode": int(code.group(1)), "versionName": name.group(1)}
    _FINGERPRINT_CACHE = (signature, result)
    return dict(result)


def _json(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BuildFailure(f"Missing or unreadable model file: {path.name}.") from exc


def _validate_export(model_version: int, experimental: bool = False,
                     build_number: int | None = None) -> tuple[Path, dict[str, Any], dict[str, Any]]:
    export_name = f"export_v{model_version}_experimental_{build_number}" if experimental else f"export_v{model_version}"
    asset_dir = (MODEL_DATA / "builds" / export_name).resolve()
    if not asset_dir.is_relative_to(MODEL_DATA) or not asset_dir.is_dir():
        raise BuildFailure("The approved model Android asset export is missing.")
    manifest = _json(asset_dir / "manifest.json")
    if experimental and (manifest.get("releaseStatus") != "EXPERIMENTAL"
                         or manifest.get("releaseBuildNumber") != build_number):
        raise BuildFailure("The experimental export is not labeled for this exact release build number.")
    if not experimental and manifest.get("releaseStatus") == "EXPERIMENTAL":
        raise BuildFailure("An experimental model export cannot be packaged as a standard release.")
    head = _json(asset_dir / "classifier_head.json")
    original_dir = SOURCE / "android" / "app" / "src" / "main" / "assets" / "leaf_model"
    original = _json(original_dir / "manifest.json")
    if manifest.get("embeddingModel") != original.get("embeddingModel"):
        raise BuildFailure("Candidate preprocessing does not match the Android model loader.")
    if (original.get("model") != "dinov2_vits14"
            or manifest.get("architecture") not in {"DINOv2 ViT-S/14", "dinov2_vits14"}
            or int(manifest.get("modelVersion", -1)) != model_version):
        raise BuildFailure(f"Candidate architecture or model version is invalid (embedding={manifest.get('embeddingModel')!r}, architecture={manifest.get('architecture')!r}, manifestVersion={manifest.get('modelVersion')!r}, selectedVersion={model_version}).")
    if manifest.get("embeddingDimension") != original.get("embeddingDimension"):
        raise BuildFailure("Candidate feature dimensions do not match the Android model loader.")
    if head.get("embeddingModel") != manifest.get("embeddingModel") or head.get("embeddingDimension") != manifest.get("embeddingDimension"):
        raise BuildFailure("Candidate classifier head preprocessing metadata does not match the Android backbone.")
    if [item.get("name") for item in head.get("classes", [])] != CANONICAL_CLASSES:
        raise BuildFailure("Candidate class order differs from the Android class order.")
    if int(head.get("modelVersion", -1)) != model_version:
        raise BuildFailure("Candidate model version does not match the selected registry version.")
    for key in ("manifest.json", "classifier_head.json", "dinov2_vits14_336.onnx"):
        if not (asset_dir / key).is_file():
            raise BuildFailure(f"Candidate asset {key} is missing.")
    if _sha(asset_dir / "classifier_head.json") != manifest.get("head", {}).get("sha256"):
        raise BuildFailure("Candidate classifier head checksum does not match its manifest.")
    candidate_artifact_sha = manifest.get("sourceArtifact", {}).get("sha256")
    if (not re.fullmatch(r"[0-9a-f]{64}", str(candidate_artifact_sha or ""))
            or head.get("serverArtifactSha256") != candidate_artifact_sha):
        raise BuildFailure("Bundled classifier head does not identify the exact registered candidate artifact.")
    try:
        weight_rows = head["weights"]
        dimension = int(manifest["embeddingDimension"])
        if (len(weight_rows) != len(CANONICAL_CLASSES) or any(len(row) != dimension for row in weight_rows)
                or len(head["bias"]) != len(CANONICAL_CLASSES)
                or len(head["mean"]) != dimension or len(head["scale"]) != dimension
                or not all(math.isfinite(float(value)) for array in (weight_rows, head["bias"], head["mean"], head["scale"]) for row in (array if isinstance(array[0], list) else [array]) for value in row)):
            raise BuildFailure("Bundled classifier head has invalid shapes or non-finite values.")
    except (KeyError, TypeError, ValueError, IndexError) as exc:
        raise BuildFailure("Bundled classifier head has invalid shapes or non-finite values.") from exc
    original_backbone = original.get("backbone", {})
    candidate_backbone = manifest.get("backbone", {})
    backbone_path = asset_dir / str(candidate_backbone.get("file", ""))
    original_backbone_path = original_dir / str(original_backbone.get("file", ""))
    if not backbone_path.is_file() or not original_backbone_path.is_file():
        raise BuildFailure("The bundled DINOv2 ONNX backbone is missing.")
    if _sha(backbone_path) != original_backbone.get("sha256") or _sha(backbone_path) != _sha(original_backbone_path):
        raise BuildFailure("Candidate Android bundle changed the known-good DINOv2 backbone.")
    if _sha(original_dir / "classifier_head.json") != original.get("head", {}).get("sha256"):
        raise BuildFailure("The checked-in Android model is not internally checksum-valid.")
    return asset_dir, manifest, head


def _copy_source(work: Path) -> Path:
    repo = work / "repo"
    repo.mkdir()
    for name in ("android", "gradle"):
        source = SOURCE / name
        if not source.is_dir():
            raise BuildFailure(f"Gradle input directory {name} is missing.")
        shutil.copytree(source, repo / name, ignore=shutil.ignore_patterns("build", ".gradle", ".kotlin", "captures", ".externalNativeBuild"))
    for name in ("gradlew", "gradle.properties", "settings.gradle.kts", "build.gradle.kts"):
        source = SOURCE / name
        if not source.is_file():
            raise BuildFailure(f"Gradle input {name} is missing.")
        shutil.copy2(source, repo / name)
    (repo / "gradlew").chmod(0o755)
    return repo


def _app_base_version(repo: Path) -> tuple[int, str]:
    text = (repo / "android" / "app" / "build.gradle.kts").read_text(encoding="utf-8")
    default_config = re.search(r"defaultConfig\s*\{(?P<body>[^}]+)\}", text, flags=re.DOTALL)
    if not default_config:
        raise BuildFailure("The Android Gradle project does not declare a parseable defaultConfig block.")
    code = re.search(r"\bversionCode\s*=\s*(\d+)", default_config.group("body"))
    name = re.search(r'\bversionName\s*=\s*"([^"\r\n]+)"', default_config.group("body"))
    if not code or not name:
        raise BuildFailure("The Android Gradle project does not declare a parseable app version.")
    return int(code.group(1)), name.group(1)


def _set_app_version(repo: Path, version_code: int, version_name: str) -> None:
    gradle_file = repo / "android" / "app" / "build.gradle.kts"
    text = gradle_file.read_text(encoding="utf-8")
    text, code_count = re.subn(r"(?m)^(\s*versionCode\s*=\s*)\d+\s*$", rf"\g<1>{version_code}", text, count=1)
    text, name_count = re.subn(r'(?m)^(\s*versionName\s*=\s*)"[^"\r\n]+"\s*$',
                               lambda match: f'{match.group(1)}"{version_name}"', text, count=1)
    if code_count != 1 or name_count != 1:
        raise BuildFailure("The isolated Gradle copy could not receive its unique package version values.")
    gradle_file.write_text(text, encoding="utf-8")


def _create_signing_properties(output: Path) -> None:
    if not SIGNING_PROPERTIES.is_file():
        raise BuildFailure("The existing distribution signing properties are not mounted. Configure GEO_TREE_SIGNING_DIR to the external GeoTreeSigning folder.")
    result = subprocess.run(
        ["java", "-cp", "/opt/builder", "RewriteSigning", str(SIGNING_PROPERTIES), str(output), "/signing"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=20,
    )
    if result.returncode != 0:
        raise BuildFailure("The existing distribution keystore could not be mapped into the local APK builder. Check the external signing directory.")


def build(model_version: int, build_number: int, expected_source_sha256: str,
          experimental: bool = False) -> dict[str, Any]:
    if not _BUILD_LOCK.acquire(blocking=False):
        raise BuildFailure("Another APK build is already running.")
    try:
        source = source_fingerprint()
        if source["sourceSha256"] != expected_source_sha256:
            raise BuildFailure("Android source/build inputs changed after cache validation; refresh and prepare again.")
        asset_dir, candidate_manifest, candidate_head = _validate_export(model_version, experimental, build_number)
        build_id = uuid.uuid4().hex
        WORKSPACE.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=f"model-v{model_version}-", dir=WORKSPACE) as temp:
            work = Path(temp)
            repo = _copy_source(work)
            base_code, base_name = _app_base_version(repo)
            version_code = base_code + build_number
            release_marker = ".experimental" if experimental else ""
            version_name = f"{base_name}+local.{build_number}{release_marker}.model.{model_version}"
            _set_app_version(repo, version_code, version_name)
            target_model_dir = repo / "android" / "app" / "src" / "main" / "assets" / "leaf_model"
            shutil.copytree(asset_dir, target_model_dir, dirs_exist_ok=True)
            signing = work / "geotree-signing.properties"
            _create_signing_properties(signing)
            log_path = MODEL_DATA / "builds" / f"build_{build_id}.log"
            log_path.parent.mkdir(parents=True, exist_ok=True)
            command = [
                "bash", "./gradlew", ":android:app:verifyReleaseBaseUrl", ":android:app:assembleRelease",
                "--no-daemon", "--console=plain", f"-Pgeotree.signingProperties={signing}",
            ]
            environment = os.environ.copy()
            environment["ANDROID_HOME"] = str(ANDROID_HOME)
            environment["ANDROID_SDK_ROOT"] = str(ANDROID_HOME)
            environment["GRADLE_USER_HOME"] = "/root/.gradle"
            try:
                result = subprocess.run(command, cwd=repo, env=environment, stdout=subprocess.PIPE,
                                        stderr=subprocess.STDOUT, text=True, timeout=3600)
            except subprocess.TimeoutExpired as exc:
                captured = exc.stdout or ""
                if isinstance(captured, bytes):
                    captured = captured.decode("utf-8", "replace")
                log_path.write_text(
                    f"Gradle release build timed out after {exc.timeout} seconds.\n"
                    f"Command: {' '.join(command)}\n\n{captured}",
                    encoding="utf-8",
                )
                raise BuildFailure(
                    f"Gradle release build timed out after {exc.timeout} seconds. See local build log {log_path.name}."
                ) from exc
            log_text = result.stdout or ""
            log_path.write_text(log_text, encoding="utf-8")
            if result.returncode != 0:
                raise BuildFailure(f"Gradle release build failed (exit {result.returncode}). See local build log {log_path.name}.")

            generated_config = list((repo / "android" / "app" / "build").rglob("BuildConfig.java"))
            if not any("https://geo-tree.onrender.com" in path.read_text(encoding="utf-8", errors="replace") for path in generated_config):
                raise BuildFailure("The release APK did not compile with the preserved Render production API URL.")
            apk = repo / "android" / "app" / "build" / "outputs" / "apk" / "release" / "app-release.apk"
            if not apk.is_file() or apk.stat().st_size < 1024:
                raise BuildFailure("Gradle completed without a usable release APK.")
            with zipfile.ZipFile(apk) as archive:
                if archive.testzip() is not None:
                    raise BuildFailure("The generated APK failed ZIP integrity validation.")
                required = {"AndroidManifest.xml", "assets/leaf_model/manifest.json", "assets/leaf_model/classifier_head.json", "assets/leaf_model/dinov2_vits14_336.onnx"}
                missing = required - set(archive.namelist())
                if missing:
                    raise BuildFailure(f"APK is missing required model/app assets: {', '.join(sorted(missing))}.")
                bundled_manifest = json.loads(archive.read("assets/leaf_model/manifest.json"))
                bundled_head_bytes = archive.read("assets/leaf_model/classifier_head.json")
                if hashlib.sha256(bundled_head_bytes).hexdigest() != bundled_manifest.get("head", {}).get("sha256"):
                    raise BuildFailure("The APK's bundled classifier head failed checksum validation.")
                if json.loads(bundled_head_bytes).get("modelVersion") != model_version:
                    raise BuildFailure("The APK contains a different model version than the selected candidate.")
            app_id = subprocess.run([str(APK_ANALYZER), "manifest", "application-id", str(apk)],
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=30)
            if app_id.returncode != 0 or app_id.stdout.strip() != "com.geotree.app":
                raise BuildFailure("The generated APK application ID does not match the existing Android app.")
            apk_signer = subprocess.run([str(BUILD_TOOLS / "apksigner"), "verify", "--print-certs", str(apk)],
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=30)
            if apk_signer.returncode != 0:
                raise BuildFailure("The release APK signature did not verify.")
            cert = re.search(r"Signer #1 certificate SHA-256 digest:\s*([0-9a-fA-F:]+)", apk_signer.stdout)
            signer_sha = cert.group(1).lower().replace(":", "") if cert else ""
            if not EXPECTED_SIGNER or signer_sha != EXPECTED_SIGNER:
                raise BuildFailure("The APK signer does not match the existing GEO Tree distribution certificate.")
            version_code_result = subprocess.run([str(APK_ANALYZER), "manifest", "version-code", str(apk)],
                                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=30)
            if version_code_result.returncode != 0 or version_code_result.stdout.strip() != str(version_code):
                raise BuildFailure("APK version code validation failed.")
            version_name_result = subprocess.run([str(APK_ANALYZER), "manifest", "version-name", str(apk)],
                                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=30)
            if version_name_result.returncode != 0 or version_name_result.stdout.strip() != version_name:
                raise BuildFailure("APK version name validation failed.")

            output_name = f"GEO_Tree-v{version_name}-model-v{model_version}.apk"
            output_name = re.sub(r"[^A-Za-z0-9.+_-]", "_", output_name)
            output_rel = f"builds/{build_id}/{output_name}"
            output_path = (MODEL_DATA / output_rel).resolve()
            if not output_path.is_relative_to(MODEL_DATA):
                raise BuildFailure("APK output path escaped local model storage.")
            output_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(apk, output_path)
            digest = _sha(output_path)
            log_tail = "\n".join(log_text.splitlines()[-240:])
            return {"success": True, "buildId": build_id, "modelVersion": model_version,
                    "experimental": experimental,
                    "variant": "release", "apkVersion": version_name, "versionCode": version_code,
                    "apkPath": output_rel, "fileSize": output_path.stat().st_size, "sha256": digest,
                    "signerSha256": signer_sha, "applicationId": app_id.stdout.strip(),
                    "releaseBaseUrl": "https://geo-tree.onrender.com", "logPath": f"builds/build_{build_id}.log",
                    "logs": log_tail, "candidateManifestSha256": _sha(asset_dir / "manifest.json"),
                    "candidateHeadSha256": _sha(asset_dir / "classifier_head.json"),
                    "androidSourceSha256": source["sourceSha256"],
                    "modelArchitecture": candidate_manifest.get("modelDisplayName"),
                    "classOrder": [item.get("name") for item in candidate_head.get("classes", [])]}
    finally:
        _BUILD_LOCK.release()


class Handler(BaseHTTPRequestHandler):
    server_version = "GeoTreeLocalApkBuilder/1"

    def _send(self, status: int, value: dict[str, Any]) -> None:
        payload = json.dumps(value).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/health":
            self._send(200, {"status": "ok"})
        elif self.path == "/fingerprint":
            try:
                self._send(200, source_fingerprint())
            except Exception as exc:  # noqa: BLE001 - return an actionable build-service error
                self._send(503, {"error": str(exc)[:500]})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        if self.path != "/build":
            self._send(404, {"error": "not found"})
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size < 2 or size > 1024:
                raise BuildFailure("Invalid build request size.")
            request = json.loads(self.rfile.read(size))
            version = request.get("modelVersion")
            build_number = request.get("buildNumber")
            expected_source = request.get("expectedSourceSha256")
            experimental = request.get("experimental", False)
            if not isinstance(version, int) or isinstance(version, bool) or version < 1:
                raise BuildFailure("Invalid model version.")
            if not isinstance(build_number, int) or isinstance(build_number, bool) or build_number < 1:
                raise BuildFailure("Invalid local build number.")
            if not isinstance(expected_source, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_source):
                raise BuildFailure("Invalid Android source fingerprint.")
            if not isinstance(experimental, bool):
                raise BuildFailure("Invalid experimental release flag.")
            self._send(200, build(version, build_number, expected_source, experimental=experimental))
        except BuildFailure as exc:
            self._send(409, {"success": False, "error": str(exc)})
        except subprocess.TimeoutExpired as exc:
            command = " ".join(str(part) for part in (exc.cmd if isinstance(exc.cmd, (list, tuple)) else [exc.cmd]))
            stage = "Gradle release build" if "gradlew" in command else "APK verification command"
            self._send(504, {"success": False, "error": f"{stage} timed out after {exc.timeout} seconds."})
        except Exception as exc:  # noqa: BLE001 - keep internal errors useful to the local admin
            self._send(500, {"success": False, "error": f"Local APK build failed: {exc}"})

    def log_message(self, format: str, *args: Any) -> None:
        print(f"apk-builder: {format % args}", flush=True)


if __name__ == "__main__":
    def _warm_fingerprint() -> None:
        try:
            source_fingerprint()
        except Exception as exc:  # noqa: BLE001 - health and build endpoints remain available
            print(f"apk-builder: Android source fingerprint warm-up failed: {exc}", flush=True)

    threading.Thread(target=_warm_fingerprint, name="android-source-fingerprint", daemon=True).start()
    ThreadingHTTPServer(("0.0.0.0", 8020), Handler).serve_forever()
