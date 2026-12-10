"""Request and manifest contracts for Module 3.4.12 (Backup & Restore).

The manifest is written into every backup ZIP and re-read before a restore. It is deliberately
strict about the format version and the required components: an unknown or incomplete archive is
rejected instead of being guessed at.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class RestoreRequest(BaseModel):
    """Restore is destructive, so the client must repeat the confirmation explicitly."""

    confirm: bool = False


class ManifestMedia(BaseModel):
    path: str
    files: int = 0
    bytes: int = 0


class ManifestDatabase(BaseModel):
    name: str
    archive: str
    collections: list[dict[str, Any]] = Field(default_factory=list)


class BackupManifest(BaseModel):
    """The archived manifest; unknown extra keys are tolerated for forward compatibility."""

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    format_version: int = Field(alias="formatVersion")
    backup_id: str = Field(alias="backupId")
    backup_name: str = Field(alias="backupName")
    created_at: str = Field(alias="createdAt")
    database: ManifestDatabase
    media: dict[str, ManifestMedia]
    ai_runtime: ManifestMedia | None = Field(default=None, alias="aiRuntime")
    components: list[str]
    counts: dict[str, int] = Field(default_factory=dict)
