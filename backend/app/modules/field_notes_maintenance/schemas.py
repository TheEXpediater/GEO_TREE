from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class _Aliased(BaseModel):
    model_config = ConfigDict(populate_by_name=True)


class NoteCreate(_Aliased):
    content: str = Field(min_length=1, max_length=4000)
    related_assessment_id: str | None = Field(default=None, alias="relatedAssessmentId", max_length=64)
    related_plan_id: str | None = Field(default=None, alias="relatedPlanId", max_length=64)
    # Set by the Android outbox so a retried offline note is stored once.
    mobile_sync_id: str | None = Field(default=None, alias="mobileSyncId", max_length=80)


class NoteUpdate(_Aliased):
    content: str = Field(min_length=1, max_length=4000)


class ChecklistItemInput(_Aliased):
    title: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    scheduled_for: datetime | None = Field(default=None, alias="scheduledFor")


class PlanCreate(_Aliased):
    title: str | None = Field(default=None, max_length=120)
    assessment_id: str | None = Field(default=None, alias="assessmentId", max_length=64)
    items: list[ChecklistItemInput] = Field(default_factory=list, max_length=30)


class ItemCreate(ChecklistItemInput):
    pass


class ItemUpdate(_Aliased):
    title: str | None = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    status: str | None = Field(default=None, max_length=20)
    scheduled_for: datetime | None = Field(default=None, alias="scheduledFor")
    clear_schedule: bool = Field(default=False, alias="clearSchedule")
    completion_note: str | None = Field(default=None, alias="completionNote", max_length=1000)
