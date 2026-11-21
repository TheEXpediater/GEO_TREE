"""Offline preflight for the exact DINOv2 ViT-S/14 training-worker cache."""

from __future__ import annotations

import hashlib
import io
import json
import logging

import numpy as np
import torch
from PIL import Image

from app.ai.config import load_ai_settings
from app.ai.features import Dinov2FeatureExtractor


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = load_ai_settings()
    if settings.model_name != "dinov2_vits14":
        raise SystemExit(f"Refusing preflight for unsupported architecture: {settings.model_name}")

    extractor = Dinov2FeatureExtractor(settings)
    extractor.load()
    image = Image.new("RGB", (448, 448), (91, 137, 73))
    encoded = io.BytesIO()
    image.save(encoded, format="JPEG")
    output = extractor.extract([encoded.getvalue()])
    if output.shape != (1, 384) or not np.isfinite(output).all():
        raise SystemExit(f"DINOv2 preflight produced invalid output: shape={output.shape}")

    cache = settings.resolved_model_cache_dir / "hub"
    source = cache / f"{settings.hub_repo.replace('/', '_')}_main"
    weights = cache / "checkpoints" / "dinov2_vits14_pretrain.pth"
    print(json.dumps({
        "status": "passed",
        "architecture": settings.model_name,
        "device": extractor.status()["device"],
        "torch": torch.__version__,
        "source": str(source),
        "hubconfSha256": sha256(source / "hubconf.py"),
        "weights": str(weights),
        "weightsBytes": weights.stat().st_size,
        "weightsSha256": sha256(weights),
        "cacheKey": extractor.cache_key,
        "outputShape": list(output.shape),
        "finite": bool(np.isfinite(output).all()),
    }, indent=2))


if __name__ == "__main__":
    main()
