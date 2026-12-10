"""Tree record validation and duplicate detection (paper section 3.4.10).

This module owns the checks that must pass *before* a tree record is inserted or before an
existing record's identity is changed. It has no routes of its own: the tree registration
module (3.4.2) calls :func:`ensure_savable` from the sync and web-admin paths.

Duplicate rules, using the fields the application already stores:

``tree_code`` (normalized ``tree_code_normalized``, the Tree ID the field team types) and the
``latitude`` / ``longitude`` pair.

* ``DUPLICATE_TREE_RECORD`` — the same Tree ID **and** the same coordinate pair already exist.
  Rejected: this is the record being registered twice.
* ``DUPLICATE_TREE_ID`` — the Tree ID already belongs to a different record at other
  coordinates. Rejected: a Tree ID stays unique, and the existing tree is never overwritten.

Comparison is exact on the stored values: coordinates are compared as a pair of floats, with no
proximity radius, no rounding, and no tolerance. Only the record's own stored ``id`` is excluded,
so legitimately re-sending or editing a record is never reported as its own duplicate.

Completeness and coordinate-range checks are repeated here (field-specific 422 errors) so any
caller of this module gets the same answer; the request schemas still reject the same problems at
the API boundary.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any

from pymongo.database import Database

from app.core.errors import ApiError
from app.repositories import tree_repository

DUPLICATE_TREE_RECORD = "DUPLICATE_TREE_RECORD"
DUPLICATE_TREE_ID = "DUPLICATE_TREE_ID"
VALIDATION_ERROR = "VALIDATION_ERROR"

DUPLICATE_RECORD_MESSAGE = (
    "This Tree ID and location are already registered. "
    "Please check and edit the Tree ID or GPS coordinates before saving."
)
DUPLICATE_ID_MESSAGE = (
    "This Tree ID is already registered to another tree. "
    "Enter a different Tree ID before saving; the existing record was not changed."
)

LATITUDE_MIN, LATITUDE_MAX = -90.0, 90.0
LONGITUDE_MIN, LONGITUDE_MAX = -180.0, 180.0
TREE_CODE_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$"


@dataclass(frozen=True)
class TreeRecordCandidate:
    """The identity and location of a record about to be saved.

    ``record_id`` is the stored database identifier of the record being updated, or ``None`` for a
    new record. It is excluded from the duplicate checks so an edit is not compared with itself.
    """

    tree_code: str | None
    latitude: Any = None
    longitude: Any = None
    record_id: str | None = None


def normalize_tree_code(value: str | None) -> str:
    """Same normalization the request schemas apply: trimmed and upper-cased."""
    return (value or "").strip().upper()


def _as_float(value: Any) -> float | None:
    """A finite float for real numbers only (bools are not coordinates)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _check_coordinate(value: Any, minimum: float, maximum: float, label: str) -> str | None:
    if value is None:
        return f"{label} is required."
    number = _as_float(value)
    if number is None:
        return f"{label} must be a number."
    if number < minimum or number > maximum:
        return f"{label} must be between {minimum:g} and {maximum:g}."
    return None


def validate_record(candidate: TreeRecordCandidate) -> dict[str, str]:
    """Field-specific problems with the record, keyed by the request field name. Empty when valid."""
    problems: dict[str, str] = {}

    code = normalize_tree_code(candidate.tree_code)
    if not code:
        problems["tree_code"] = "Tree ID is required."
    elif not re.match(TREE_CODE_PATTERN, code):
        problems["tree_code"] = "Use letters, numbers and dashes, e.g. GEO-TAM-003 (max 40)."

    for field, value, minimum, maximum, label in (
        ("latitude", candidate.latitude, LATITUDE_MIN, LATITUDE_MAX, "Latitude"),
        ("longitude", candidate.longitude, LONGITUDE_MIN, LONGITUDE_MAX, "Longitude"),
    ):
        problem = _check_coordinate(value, minimum, maximum, label)
        if problem is not None:
            problems[field] = problem
    return problems


def ensure_valid_record(candidate: TreeRecordCandidate) -> None:
    """Raises the API's standard 422 ``VALIDATION_ERROR`` with one entry per bad field."""
    problems = validate_record(candidate)
    if not problems:
        return
    raise ApiError(
        422,
        VALIDATION_ERROR,
        "Tree record validation failed.",
        {"errors": [{"field": field, "message": message} for field, message in problems.items()]},
    )


def _same_coordinates(holder: dict[str, Any], candidate: TreeRecordCandidate) -> bool:
    """Exact pair comparison of the stored and incoming values; never a proximity test."""
    stored_latitude = _as_float(holder.get("latitude"))
    stored_longitude = _as_float(holder.get("longitude"))
    latitude = _as_float(candidate.latitude)
    longitude = _as_float(candidate.longitude)
    if None in (stored_latitude, stored_longitude, latitude, longitude):
        return False
    return stored_latitude == latitude and stored_longitude == longitude


def find_duplicate(db: Database, candidate: TreeRecordCandidate) -> tuple[str, dict[str, Any]] | None:
    """The duplicate rule that applies, or ``None`` when the record may be saved.

    Returns ``(code, existing_document)`` where ``code`` is one of the module's duplicate errors.
    """
    code = normalize_tree_code(candidate.tree_code)
    if not code:
        return None
    holder = tree_repository.find_by_code_excluding(db, code, candidate.record_id)
    if holder is None:
        return None
    rule = DUPLICATE_TREE_RECORD if _same_coordinates(holder, candidate) else DUPLICATE_TREE_ID
    return rule, holder


def duplicate_error(rule: str, holder: dict[str, Any], candidate: TreeRecordCandidate) -> ApiError:
    """The 409 response for a duplicate. Nothing is written and there is no override."""
    message = DUPLICATE_RECORD_MESSAGE if rule == DUPLICATE_TREE_RECORD else DUPLICATE_ID_MESSAGE
    return ApiError(
        409,
        rule,
        message,
        {
            "tree_code": normalize_tree_code(candidate.tree_code),
            "existing_id": holder["id"],
            "latitude": candidate.latitude,
            "longitude": candidate.longitude,
        },
    )


def ensure_savable(db: Database, candidate: TreeRecordCandidate) -> None:
    """Full pre-save gate: valid record, then no duplicate. Raises before any database write."""
    ensure_valid_record(candidate)
    duplicate = find_duplicate(db, candidate)
    if duplicate is not None:
        rule, holder = duplicate
        raise duplicate_error(rule, holder, candidate)
