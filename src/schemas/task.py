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
    """Base of task schemas; can be built directly from Task ORM objects."""
    model_config = ConfigDict(from_attributes=True)

class TaskCreateIn(TaskBase):
    """Request body for creating a task; also the row format of CSV import.

    created_by:   AUTOFILLED from get current_user!

    Attributes:
        title:        Title of the task
        owner:        Id of a user who responsible currently for the task.
        content:      Task description.
        severity:     Importance from 0 to 9.
        deadline:     Optional due time.
        status:       Initial status, "opened" by default.        
    """
    title: str = Field(default="Default title", max_length=40)
    owner: int = Field(ge=1)
    content: str
    severity: int = Field(default=0, ge=0, lt=10)
    deadline: datetime | None = None
    status: TaskStatus = TaskStatus.OPENED

class TaskCreateOut(TaskBase):
    """Response to task creation: id and creation time of the new task."""
    id: int
    created_at: datetime

class TaskChangeIn (TaskBase):
    """Request body for a partial task update (PATCH).

    Only fields that are not None are changed
    Each changed field requires its own permission
    Setting the status to CLOSED or CANCELLED requires an extra permitions
    """
    title: str | None = Field(default=None, max_length=40)
    owner: int | None = Field(default=None, ge=1)
    content: str | None = Field(default=None)
    started_at: datetime | None = Field(default=None)
    finished_at: datetime | None = Field(default=None) 
    severity: int | None = Field(default=None, ge=0, lt=10)
    deadline: datetime | None = Field(default=None)
    status: TaskStatus | None = None

class TaskReadOut(TaskBase):
    """Output object for read single task

    Its fields also define the columns and their order in CSV export.
    """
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
    """Output object for export"""
    media_type = "text/csv"

class TasksReadOut(TaskBase):
    """Output object (page) for read many tasks"""
    tasks: list[TaskReadOut]
    page_info: PageInfo

class TaskFilterParams(TaskBase):
    """Query parameters for searching, filtering and sorting tasks.

    Used by the task list and by export.

    Attributes:
        sort_by:  Field to sort by; creation time is always the second key.
        search:   Case-insensitive text searched in title and content.
        order:    Sorting in "asc" or "desc" order.
        
        A lot of optional filters:
          - id 
          - owner
          - created_at
          - created_by
          - started_at
          - finished_at,
          - severity
          - deadline
          - status: 
    """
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
    """Task list parameters: search, filters and sorting plus pagination.

    Attributes:
        limit:    Page size, from 1 to 25.
        offset:   Number of records to skip.
    """
    limit: int = Field(default=1, ge=1, le=25)
    offset: int = Field(default=0, ge=0)