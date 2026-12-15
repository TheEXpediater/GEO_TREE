"""Compare the Android bundled classifier head with the backend's active v20 artifact."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from pymongo import MongoClient

bundled = Path("/app/bundled_model")
head = json.loads((bundled / "classifier_head.json").read_text())
manifest = json.loads((bundled / "manifest.json").read_text())

db = MongoClient("mongodb://mongodb:27017")["geo_tree"]
active = db.ai_models.find_one({"active": True})
artifact = Path("/app/ai_data") / active["artifact_path"]
data = np.load(artifact)

print("backend active model_version:", active["model_version"])
print("backend artifact:", active["artifact_path"])
print("backend classes:", [c["name"] for c in active["class_mapping"]])
print("android manifest modelVersion:", manifest["modelVersion"])
print("android classOrder:", manifest["classOrder"])
print("android sourceArtifact.sha256:", manifest["sourceArtifact"]["sha256"])

diffs = []
print("android head keys:", list(head.keys()))
for key in ("weights", "bias", "mean", "scale"):
    value = head.get(key)
    if isinstance(value, list):
        arr = np.asarray(value, dtype=np.float64)
        match = None
        for name in data.files:
            try:
                candidate = np.asarray(data[name], dtype=np.float64)
            except (TypeError, ValueError):
                continue
            if candidate.shape == arr.shape and np.allclose(candidate, arr, atol=1e-6):
                match = name
                break
        diffs.append((key, arr.shape, match))
print("android head tensors:", [(k, s, bool(m)) for k, s, m in diffs])
print("all tensors matched backend artifact:", all(m for _, _, m in diffs))
