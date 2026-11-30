from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class TaskCreateIn(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    title: str = Field(default="Default title", max_length=40)
    owner: int = Field(ge=1)
    content: str
    created_by: int = Field(ge=1)
    severity: int = Field(default=0, ge=0, lt=10)
    deadline: datetime | None = None

class TaskCreateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime


class TaskChangeIn (BaseModel):
    model_config = ConfigDict(from_attributes=True)

    title: str | None = Field(default=None, max_length=40)
    owner: int | None = Field(default=None, ge=1)
    content: str | None = Field(default=None)
    started_at: datetime | None = Field(default=None)
    finished_at: datetime | None = Field(default=None) 
    severity: int | None = Field(default=None, ge=0, lt=10)
    deadline: datetime | None = Field(default=None)