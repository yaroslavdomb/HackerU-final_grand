import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from src.core.enums import Permissions
from src.core.security import get_current_user, require_permissions
from src.db.postgresql import DbSession
from src.models.user import User as UserModel
from src.schemas.task import (
    TaskChangeIn,
    TaskCreateIn,
    TaskCreateOut,
    TaskQueryParams,
    TaskReadOut,
    TasksReadOut,
)
from src.services.task import (
    TaskCreationError,
    TaskDeletionError,
    TaskEditionError,
    TaskNotFoundError,
    TaskService,
)

logger = logging.getLogger(__name__)
task_router = APIRouter(prefix="/api/v1/tasks", tags=["tasks"])


def get_task_service(db: DbSession) -> TaskService:
    return TaskService(db=db)


@task_router.post( "/", response_model=TaskCreateOut, status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permissions(Permissions.TASK_CREATE))])
def create_new_task(data: TaskCreateIn, service: TaskService = Depends(get_task_service)) -> TaskCreateOut:
    
    logger.debug("Start create_new_task router")
    
    try:
        return service.create_task(data)
    except TaskCreationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@task_router.patch("/{task_id}")
def change_task( task_id: int, data: TaskChangeIn, current_user: UserModel = Depends(get_current_user),
    service: TaskService = Depends(get_task_service)) -> None:
    
    logger.debug("Start change_task router")
    
    try:
        return service.change_task(data, task_id, current_user)
    except TaskNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except TaskEditionError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@task_router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task( task_id: int, mode: bool = True, current_user: UserModel = Depends(get_current_user),
    service: TaskService = Depends(get_task_service)) -> None:
    
    logger.info("Start delete_task router")
    
    try:
        return service.delete_task(task_id, mode, current_user)
    except TaskNotFoundError as exc:
        raise HTTPException( status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except TaskDeletionError as exc:
        raise HTTPException( status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@task_router.get("/", response_model=TasksReadOut)
def get_multiple_tasks(params: Annotated[TaskQueryParams, Depends()], current_user: UserModel = Depends(get_current_user), service: TaskService = Depends(get_task_service)) -> TasksReadOut:
    
    logger.debug("Start get_tasks router")
    
    return service.get_multiple_tasks(params, current_user)


@task_router.get("/{task_id}", response_model=TaskReadOut)
def get_single_task(task_id: int, current_user: UserModel = Depends(get_current_user),  service: TaskService = Depends(get_task_service)) -> TaskReadOut:
    
    logger.debug("Start get_single_task router")
    
    try:
        return service.get_single_task(task_id, current_user)
    except TaskNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc