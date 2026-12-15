from typing import Literal

from pydantic import BaseModel, Field


class ExportRequest(BaseModel):
    tree_ids: list[str] = Field(alias="treeIds", min_length=1, max_length=500)
    # The Web Admin asks for the workbook explicitly; the ZIP default keeps older tools working.
    format: Literal["zip", "xlsx"] = "zip"


class CommitRequest(BaseModel):
    stage_token: str = Field(alias="stageToken", min_length=32, max_length=64)
    confirm: bool
    password: str = Field(min_length=1, max_length=200)


class CancelRequest(BaseModel):
    stage_token: str = Field(alias="stageToken", min_length=32, max_length=64)
