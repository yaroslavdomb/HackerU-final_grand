from datetime import datetime
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator, TypeAdapter
from typing import Literal, Any
import json

from src.core.enums import TaskStatus
from src.schemas.page import PageInfo
from src.models.task import Task as TaskModel

RESERVED_QUERY_PARAMS = {
    "sort_by", "order", "limit", "offset", "search", "id", "owner", "created_at",
    "created_by", "started_at", "finished_at", "severity", "deadline", "status",
}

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
    status: TaskStatus | None = None

class TaskReadOut(TaskBase):
    id: int
    title: str | None 
    owner: int
    content: str | None
    created_at: datetime
    created_by: int
    started_at: datetime | None
    finished_at: datetime | None
    severity: int
    deadline: datetime | None
    status: TaskStatus

class TaskExportOut(StreamingResponse):
    media_type = "text/csv"

class TasksReadOut(TaskBase):
    tasks: list[TaskReadOut]
    page_info: PageInfo

class TaskFilterParams(TaskBase):
    sort_by: Literal["id", "title", "owner", "created_at", "created_by", "started_at", "finished_at", "severity", "deadline", "status"] = "id"
    search: str | None = Field(default=None, min_length=1, max_length=255)
    order: Literal["asc", "desc"] = "asc"

    id: int | None = Field(default=None, ge=0)
    owner: int | None = Field(default=None, ge=1)
    created_at: datetime | None = None
    created_by: int | None = Field(default=None, ge=1)
    started_at: datetime | None = None
    finished_at: datetime | None = None
    severity: int | None = Field(default=None, ge=0, lt=10)
    deadline: datetime | None = None
    status: TaskStatus | None = None

class TaskQueryParams(TaskFilterParams):
    limit: int = Field(default=1, ge=1, le=25)
    offset: int = Field(default=0, ge=0)