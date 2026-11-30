import logging
from fastapi import APIRouter, HTTPException, FastAPI, status
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError

from src.schemas.task import TaskCreateIn, TaskCreateOut
from src.models.task import Task as TaskModel
from src.db.postgresql import DbSession

logger = logging.getLogger(__name__)
task_router = APIRouter(prefix="/tasks", tags=["tasks"])


@task_router.post("/", response_model=TaskCreateOut, status_code=status.HTTP_201_CREATED)
def create_new_task(data: TaskCreateIn, db: DbSession) -> TaskCreateOut:
    new_task = TaskModel(**data.model_dump())
    db.add(new_task)
    try:
        db.commit()
    except IntegrityError as exc:
        logger.error("create_task, IntegrityError: %s ", exc.orig)
        db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, 
                            detail="Was not able to create a new task") from exc

    db.refresh(new_task,attribute_names=["id", "created_at"])
    
    return TaskCreateOut(id=new_task.id, created_at=new_task.created_at)