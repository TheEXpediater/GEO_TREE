"""Request and manifest contracts for Module 3.4.12 (Backup & Restore).

The manifest is written into every backup ZIP and re-read before a restore. It is deliberately
strict about the format version and the required components: an unknown or incomplete archive is
rejected instead of being guessed at.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ProtectedActionRequest(BaseModel):
    """A sensitive backup operation re-authenticated with the actor's current password.

    The password travels in the request body only, is never logged or persisted, and is verified
    against the authenticated actor's stored hash before the service is called.
    """

    password: str = Field(default="", max_length=200)


class CreateBackupRequest(ProtectedActionRequest):
    """Omitted components keep the original behaviour: a complete archive of all components.

    The service validates the list (non-empty, known identifiers, no duplicates) before any
    archive work starts, so an invalid selection never produces a partial or misleading backup.
    """

    components: list[str] | None = Field(default=None, max_length=8)


class DownloadBackupRequest(ProtectedActionRequest):
    pass


class DeleteBackupRequest(ProtectedActionRequest):
    pass


class RestoreRequest(ProtectedActionRequest):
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
    """The archived manifest; unknown extra keys are tolerated for forward compatibility.

    ``components`` is the authoritative list of what the archive actually contains. A partial
    archive omits the database/media/AI sections it was not asked to capture.
    """

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    format_version: int = Field(alias="formatVersion")
    backup_id: str = Field(alias="backupId")
    backup_name: str = Field(alias="backupName")
    created_at: str = Field(alias="createdAt")
    database: ManifestDatabase | None = None
    media: dict[str, ManifestMedia] = Field(default_factory=dict)
    ai_runtime: ManifestMedia | None = Field(default=None, alias="aiRuntime")
    components: list[str]
    counts: dict[str, int] = Field(default_factory=dict)
