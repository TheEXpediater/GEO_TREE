from pydantic import BaseModel, Field


class ReportRequest(BaseModel):
    scope: str = Field(pattern="^(individual|selected|area|campus)$")
    tree_ids: list[str] = Field(default_factory=list, alias="treeIds", max_length=500)
    polygon: list[list[float]] | None = None
