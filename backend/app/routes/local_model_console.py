"""Local model-development API. This router is mounted only for a local MongoDB configuration."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from fastapi.responses import FileResponse, Response
from starlette.concurrency import run_in_threadpool

from app.auth.dependencies import require_admin
from app.errors import ApiError

router = APIRouter(prefix="/api/v1/local-model-console", tags=["local model console"], dependencies=[Depends(require_admin)])


def _console(request: Request) -> Any:
    console = getattr(request.app.state, "local_model_console", None)
    if console is None:
        raise ApiError(404, "LOCAL_CONSOLE_DISABLED", "The local model console is not enabled for this server.")
    return console


@router.get("/status")
def status(console: Any = Depends(_console)) -> dict[str, Any]:
    return console.status()


@router.get("/capabilities")
def capabilities(console: Any = Depends(_console)) -> dict[str, bool]:
    return {"enabled": console is not None}


@router.get("/dataset")
def list_dataset(label: str | None = None, split: str | None = None, search: str | None = Query(default=None, max_length=120),
                 console: Any = Depends(_console)) -> dict[str, Any]:
    return console.dataset(label, split, search)


@router.post("/dataset/upload", status_code=201)
async def upload_dataset_images(
    label: str = Form(...), split: str = Form("train"), capture_group: str | None = Form(default=None),
    source: str | None = Form(default=None), captured_at: str | None = Form(default=None), notes: str | None = Form(default=None),
    files: list[UploadFile] = File(...), console: Any = Depends(_console),
) -> dict[str, Any]:
    if len(files) > console.settings.max_files_per_upload:
        raise ApiError(413, "UPLOAD_BATCH_TOO_LARGE", f"Upload no more than {console.settings.max_files_per_upload} images at a time.")
    payload = []
    for upload in files:
        payload.append((upload.filename, await upload.read(console.max_image_bytes + 1)))
    metadata = {key: value for key, value in {"source": source, "capturedAt": captured_at, "notes": notes}.items() if value is not None}
    return await run_in_threadpool(console.add_images, label, split, capture_group, metadata, payload)


@router.patch("/dataset/{image_id}")
def update_dataset_image(image_id: str, body: dict[str, Any], console: Any = Depends(_console)) -> dict[str, Any]:
    return console.update_image(image_id, body)


@router.delete("/dataset/{image_id}", status_code=204)
def delete_dataset_image(image_id: str, console: Any = Depends(_console)) -> Response:
    console.delete_image(image_id)
    return Response(status_code=204)


@router.get("/dataset/{image_id}/thumbnail")
def dataset_thumbnail(image_id: str, console: Any = Depends(_console)) -> FileResponse:
    path, media_type = console.image_file(image_id, True)
    return FileResponse(path, media_type=media_type)


@router.get("/dataset/{image_id}/file")
def dataset_image(image_id: str, console: Any = Depends(_console)) -> FileResponse:
    path, media_type = console.image_file(image_id, False)
    return FileResponse(path, media_type=media_type)


@router.post("/snapshots", status_code=201)
def create_snapshot(console: Any = Depends(_console)) -> dict[str, Any]:
    return console.create_snapshot()


@router.post("/dataset/stratified-split")
def create_stratified_split(body: dict[str, Any], console: Any = Depends(_console)) -> dict[str, Any]:
    seed = body.get("seed", 42)
    if not isinstance(seed, int) or isinstance(seed, bool):
        raise ApiError(422, "INVALID_SPLIT_SEED", "Seed must be an integer.")
    return console.create_stratified_split(seed)


@router.get("/snapshots")
def list_snapshots(console: Any = Depends(_console)) -> dict[str, Any]:
    return console.list_snapshots()


@router.post("/training-runs", status_code=202)
def start_training(body: dict[str, Any], console: Any = Depends(_console)) -> dict[str, Any]:
    snapshot_id = str(body.get("snapshotId", ""))
    seed = body.get("seed", 42)
    if not isinstance(seed, int) or isinstance(seed, bool):
        raise ApiError(422, "INVALID_TRAINING_SEED", "Seed must be an integer.")
    return console.start_training(snapshot_id, seed)


@router.get("/training-runs")
def list_runs(console: Any = Depends(_console)) -> dict[str, Any]:
    return console.list_runs()


@router.get("/training-runs/{run_id}")
def get_run(run_id: str, console: Any = Depends(_console)) -> dict[str, Any]:
    return console.get_run(run_id)


@router.post("/training-runs/{run_id}/cancel")
def cancel_run(run_id: str, console: Any = Depends(_console)) -> dict[str, Any]:
    return console.cancel_run(run_id)


@router.get("/models")
def models(console: Any = Depends(_console)) -> dict[str, Any]:
    return console.models()


@router.post("/models/{version}/approve")
def approve_model(version: int, console: Any = Depends(_console)) -> dict[str, Any]:
    return console.approve_model(version)


@router.post("/apk-builds", status_code=202)
def build_apk(body: dict[str, Any], console: Any = Depends(_console)) -> dict[str, Any]:
    version = body.get("modelVersion")
    if not isinstance(version, int) or isinstance(version, bool):
        raise ApiError(422, "INVALID_MODEL_VERSION", "Choose an integer model version.")
    return console.build_model(version)


@router.get("/apk-builds")
def list_apk_builds(console: Any = Depends(_console)) -> dict[str, Any]:
    return console.list_builds()


@router.get("/apk-builds/{build_id}")
def get_apk_build(build_id: str, console: Any = Depends(_console)) -> dict[str, Any]:
    return console.get_build(build_id)


@router.get("/apk-builds/{build_id}/download")
def download_apk(build_id: str, console: Any = Depends(_console)) -> FileResponse:
    path, media_type = console.apk_file(build_id)
    return FileResponse(path, media_type=media_type, filename=path.name)
