"""Marker colours for the three canonical leaf-assessment conditions.

These are **not** general tree tags (``tag_repository``): a tag is web-managed tree metadata a
person assigns; a condition colour only picks how a map marker is drawn for the category the
tree's *latest leaf assessment* already produced. The category itself is always derived from the
assessment history — nothing here assigns, renames or classifies a tree.

Exactly three documents exist. Their class keys and names are fixed; only ``color_key`` changes.
The hex value is resolved from :data:`PALETTE` on read, so web, Android and the backend can never
disagree about what "orange" is.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pymongo import ASCENDING
from pymongo.database import Database

from app.database.mongo import CONDITION_STYLES

#: (stable class key, fixed display name, default colour key) — mirrors the classifier classes.
CANONICAL_CONDITIONS: tuple[tuple[str, str, str], ...] = (
    ("healthy", "Healthy", "leaf"),
    ("spotting", "Spotting", "orange"),
    ("powdery_mildew", "Powdery Mildew", "white"),
)

CONDITION_KEYS: tuple[str, ...] = tuple(key for key, _, _ in CANONICAL_CONDITIONS)

#: Map-safe colours. ``outline`` keeps a marker visible on light and dark tiles; white needs a dark
#: ring (a white ring on white would vanish on a light basemap).
PALETTE: dict[str, dict[str, str]] = {
    "forest": {"label": "Deep forest", "hex": "#1F3D2B", "outline": "#FFFFFF"},
    "moss": {"label": "Moss", "hex": "#5E7A3A", "outline": "#FFFFFF"},
    "leaf": {"label": "Leaf green", "hex": "#2E7D4F", "outline": "#FFFFFF"},
    "olive": {"label": "Olive", "hex": "#7C8C3B", "outline": "#FFFFFF"},
    "orange": {"label": "Orange", "hex": "#E07A1F", "outline": "#FFFFFF"},
    "clay": {"label": "Clay", "hex": "#A65A32", "outline": "#FFFFFF"},
    "amber": {"label": "Amber", "hex": "#C98512", "outline": "#FFFFFF"},
    "sky": {"label": "Sky", "hex": "#2C6280", "outline": "#FFFFFF"},
    "berry": {"label": "Berry", "hex": "#8A3B5C", "outline": "#FFFFFF"},
    "stone": {"label": "Stone", "hex": "#5C605A", "outline": "#FFFFFF"},
    "white": {"label": "White", "hex": "#FFFFFF", "outline": "#1F3D2B"},
}

DEFAULT_COLOR = {key: colour for key, _, colour in CANONICAL_CONDITIONS}
DEFAULT_NAME = {key: name for key, name, _ in CANONICAL_CONDITIONS}

_PROJECTION = {"_id": False}


def seed(db: Database) -> None:
    """Insert the three defaults when missing. An Admin's saved colour is never touched."""
    now = datetime.now(timezone.utc)
    for key, name, colour in CANONICAL_CONDITIONS:
        db[CONDITION_STYLES].update_one(
            {"class_key": key},
            {"$setOnInsert": {"class_key": key, "name": name, "color_key": colour,
                              "created_at": now, "updated_at": now, "updated_by": None}},
            upsert=True,
        )


def list_all(db: Database) -> list[dict[str, Any]]:
    documents = list(db[CONDITION_STYLES].find({}, _PROJECTION))
    order = {key: index for index, key in enumerate(CONDITION_KEYS)}
    return sorted(documents, key=lambda doc: order.get(doc.get("class_key"), len(order)))


def find(db: Database, class_key: str) -> dict[str, Any] | None:
    return db[CONDITION_STYLES].find_one({"class_key": class_key}, _PROJECTION)


def update_color(db: Database, class_key: str, color_key: str, actor_email: str | None) -> dict[str, Any] | None:
    return db[CONDITION_STYLES].find_one_and_update(
        {"class_key": class_key},
        {"$set": {"color_key": color_key, "updated_at": datetime.now(timezone.utc), "updated_by": actor_email}},
        projection=_PROJECTION,
        return_document=True,
    )


def color_of(document: dict[str, Any]) -> str:
    """The stored colour, or the canonical default when the value is unknown (never guess another)."""
    stored = document.get("color_key")
    if isinstance(stored, str) and stored in PALETTE:
        return stored
    return DEFAULT_COLOR.get(document.get("class_key", ""), "stone")


def view(document: dict[str, Any]) -> dict[str, Any]:
    key = document.get("class_key")
    color_key = color_of(document)
    entry = PALETTE[color_key]
    return {
        "classKey": key,
        "name": document.get("name") or DEFAULT_NAME.get(key, ""),
        "colorKey": color_key,
        "hexColor": entry["hex"],
        "outlineHex": entry["outline"],
        "updatedAt": document.get("updated_at"),
    }


def palette_view() -> list[dict[str, str]]:
    return [{"key": key, "label": entry["label"], "hex": entry["hex"], "outlineHex": entry["outline"]}
            for key, entry in PALETTE.items()]


def ensure_index(db: Database) -> None:
    db[CONDITION_STYLES].create_index([("class_key", ASCENDING)], unique=True, name="uniq_condition_class")
