import logging
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from src.core.config import settings
from src.core.enums import Permissions
from src.core.security import ensure_user_permissions, get_current_user
from src.db.mongo import MongoDb
from src.db.postgresql import PgSession
from src.models.user import User as UserModel
from src.schemas.task import (
    TaskChangeIn,
    TaskCreateIn,
    TaskCreateOut,
    TaskExportOut,
    TaskFilterParams,
    TaskQueryParams,
    TaskReadOut,
    TasksReadOut,
)
from src.schemas.user import ActionLogOut
from src.services.task import (
    IMPORT_MAX_FILE_SIZE,
    TaskCreationError,
    TaskDeletionError,
    TaskEditionError,
    TaskImportError,
    TaskImportTooLargeError,
    TaskNotFoundError,
    TaskService,
)

logger = logging.getLogger(__name__)
task_router = APIRouter(prefix="/api/v1/tasks", tags=["tasks"])


def get_task_service(db: PgSession, mongo_db: MongoDb) -> TaskService:
    return TaskService(db=db, mongo_db=mongo_db)


@task_router.post( "/", 
                  response_model=TaskCreateOut, 
                  status_code=status.HTTP_201_CREATED)
def create_new_task(
    data: TaskCreateIn,
    current_user: Annotated[UserModel, Depends(get_current_user)],
    service: Annotated[TaskService, Depends(get_task_service)]) -> TaskCreateOut:

    logger.debug("Start create_new_task router")
    try:
        return service.create_task(data, current_user)
    except TaskCreationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@task_router.post("/import", status_code=status.HTTP_204_NO_CONTENT)
def import_tasks(
    file: Annotated[UploadFile, File()],
    current_user: Annotated[UserModel, Depends(get_current_user)],
    service: Annotated[TaskService, Depends(get_task_service)]) -> None:

    logger.debug("Start import_tasks router")
    content = file.file.read(IMPORT_MAX_FILE_SIZE + 1)
    try:
        service.import_tasks(file.filename, content, current_user)
    except TaskImportTooLargeError as exc:
        raise HTTPException(status_code=status.HTTP_413_CONTENT_TOO_LARGE, detail=str(exc)) from exc
    except TaskImportError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@task_router.get("/export", response_class=TaskExportOut)
def export_tasks(
    params: Annotated[TaskFilterParams, Depends()],
    current_user: Annotated[UserModel, Depends(get_current_user)],
    service: Annotated[TaskService, Depends(get_task_service)]) -> TaskExportOut:

    logger.debug("Start export_tasks router")
    content = service.export_tasks(params, current_user)
    return TaskExportOut(
        content,
        headers={"Content-Disposition": f'attachment; filename="{settings.EXPORT_FILE_NAME}"'},
    )


@task_router.patch("/{task_id}")
def change_task( task_id: int, 
                data: TaskChangeIn, 
                current_user: Annotated[UserModel, Depends(get_current_user)],
                service: Annotated[TaskService, Depends(get_task_service)]) -> None:
    logger.debug("Start change_task router")
    try:
        return service.change_task(data, task_id, current_user)
    except TaskNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except TaskEditionError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@task_router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task( task_id: int, current_user: Annotated[UserModel, Depends(get_current_user)],
    service: Annotated[TaskService, Depends(get_task_service)]) -> None:
    
    logger.info("Start delete_task router")
    
    try:
        return service.delete_task(task_id, current_user)
    except TaskNotFoundError as exc:
        raise HTTPException( status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except TaskDeletionError as exc:
        raise HTTPException( status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@task_router.get("/", response_model=TasksReadOut)
def get_multiple_tasks(params: Annotated[TaskQueryParams, Depends()], current_user: Annotated[UserModel, Depends(get_current_user)], service: Annotated[TaskService, Depends(get_task_service)]) -> TasksReadOut:
    
    logger.debug("Start get_tasks router")
    
    return service.get_multiple_tasks(params, current_user)


@task_router.get("/{task_id}/changes", response_model=list[ActionLogOut])
def get_task_changes(task_id: int, current_user: Annotated[UserModel, Depends(get_current_user)], service: Annotated[TaskService, Depends(get_task_service)]) -> list[ActionLogOut]:

    logger.debug("Start get_task_changes router")

    needed_permissions = {Permissions.TASK_CHANGES}
    ensure_user_permissions(current_user, needed_permissions)

    try:
        return service.get_task_changes(task_id)
    except TaskNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@task_router.get("/{task_id}", response_model=TaskReadOut)
def get_single_task(task_id: int, current_user: Annotated[UserModel, Depends(get_current_user)],  service: Annotated[TaskService, Depends(get_task_service)]) -> TaskReadOut:
    
    logger.debug("Start get_single_task router")
    
    try:
        return service.get_single_task(task_id, current_user)
    except TaskNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc