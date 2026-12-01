from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field

from src.core.enums import TaskStatus

class TaskBase (BaseModel):
    model_config = ConfigDict(from_attributes=True)

class TaskCreateIn(TaskBase):
    title: str = Field(default="Default title", max_length=40)
    owner: int = Field(ge=1)
    content: str
    created_by: int = Field(ge=1)
    severity: int = Field(default=0, ge=0, lt=10)
    deadline: datetime | None = None
    status: TaskStatus = TaskStatus.OPENED

class TaskCreateOut(TaskBase):
    id: int
    created_at: datetime

class TaskChangeIn (TaskBase):
    title: str | None = Field(default=None, max_length=40)
    owner: int | None = Field(default=None, ge=1)
    content: str | None = Field(default=None)
    started_at: datetime | None = Field(default=None)
    finished_at: datetime | None = Field(default=None) 
    severity: int | None = Field(default=None, ge=0, lt=10)
    deadline: datetime | None = Field(default=None)
    status: TaskStatus | None = Field(default=TaskStatus.OPENED)