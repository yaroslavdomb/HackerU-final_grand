from datetime import datetime, timezone
from pydantic import BaseModel, ConfigDict, Field


class TaskBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str = Field(default="Default title", max_length=40)
    owner: int = Field(ge=1)
    content: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    created_by: int = Field(ge=1)
    started_at: datetime | None = None
    finished_at: datetime | None = None
    severity: int = Field(default=0, ge=0, lt=10)
    deadline: datetime

class TaskCreateIn(TaskBase):
    pass

class TaskCreateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime