from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class RescheduleRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    due_at: datetime = Field(alias="dueAt")
