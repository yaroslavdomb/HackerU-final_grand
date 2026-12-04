import logging
import math
from fastapi import APIRouter, HTTPException, status, Depends
from sqlalchemy.exc import IntegrityError
from datetime import datetime, timezone
from sqlalchemy import select, delete, Select, or_, func, asc, desc
from sqlalchemy.exc import SQLAlchemyError
from typing import Annotated

from src.schemas.task import TaskCreateIn, TaskCreateOut, TaskChangeIn, TaskReadOut, TaskQueryParams, RESERVED_QUERY_PARAMS
from src.models.task import Task as TaskModel
from src.models.user import User as UserModel
from src.core.security import require_permissions, get_current_user, ensure_user_permissions
from src.core.enums import Permissions
from src.schemas.page import PageInfo

from src.db.postgresql import DbSession
from src.core.helper import to_utc

logger = logging.getLogger(__name__)
task_router = APIRouter(prefix="/api/v1/tasks", tags=["tasks"])


@task_router.post("/", response_model=TaskCreateOut, status_code=status.HTTP_201_CREATED, 
                  dependencies=[Depends(require_permissions(Permissions.TASK_CREATE))])
def create_new_task(data: TaskCreateIn, db: DbSession) -> TaskCreateOut:
    logger.info("Start create_new_task")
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


@task_router.patch("/{task_id}/status")
def change_task (task_id: int, data: TaskChangeIn, db: DbSession, current_user: UserModel = Depends(get_current_user)) -> None:
    logger.info("Start change_task")
    
    detected_task = db.get(TaskModel, task_id)
    if detected_task is None:
        logger.warning("change_task, Task with id = %s not found", task_id)
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    need_perm = set()
    if data.started_at is not None:
        need_perm.add(Permissions.TASK_EDIT_STATUS)
        started_at = to_utc(data.started_at)
        if detected_task.started_at is None:
            detected_task.started_at = started_at
        else:
            logger.warning("change_task, task %s already started", task_id)

    if data.finished_at is not None:
        need_perm.add(Permissions.TASK_EDIT_STATUS)
        finished_at = to_utc(data.finished_at)
        if finished_at < detected_task.created_at:
            logger.error("Finished time (%s) before task creation(%s)", finished_at, detected_task.created_at)
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Finished time before task creation")
        if detected_task.started_at is None:            
            now = datetime.now(timezone.utc)
            detected_task.started_at = min(now, finished_at)
            logger.warning("change_task, task %s marked as started!", task_id)
        elif finished_at < detected_task.started_at:
            finished_at = detected_task.started_at
        detected_task.finished_at = finished_at

    if data.owner is not None:
        need_perm.add(Permissions.TASK_EDIT_OWNER)
        detected_task.owner = data.owner

    if data.title is not None:
        need_perm.add(Permissions.TASK_EDIT_CONTENT)
        detected_task.title = data.title

    if data.content is not None:
        need_perm.add(Permissions.TASK_EDIT_CONTENT)
        detected_task.content = data.content

    if data.severity is not None:
        need_perm.add(Permissions.TASK_EDIT_SEVERITY)
        detected_task.severity = data.severity

    if data.status is not None:
        need_perm.add(Permissions.TASK_EDIT_STATUS)
        detected_task.status = data.status

    if data.deadline is not None:
        need_perm.add(Permissions.TASK_EDIT_DEADLINE)
        deadline = to_utc(data.deadline)
        if detected_task.started_at is not None and deadline < detected_task.started_at:
            logger.warning("change_task, task %s deadline before started_at!", task_id)
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, 
                            detail="You try to set the deadline BEFORE the task was started!")
        detected_task.deadline = deadline

    ensure_user_permissions(current_user, need_perm)
    
    try:
        db.commit()
    except IntegrityError as exc:
        logger.error("change_task, IntegrityError: %s ", exc.orig)
        db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, 
                            detail="Was not able to update task") from exc


@task_router.delete("/{task_id}")
def delete_task (task_id: int, db: DbSession, hard_mode:bool=True, current_user: UserModel = Depends(get_current_user)) -> None:
    
    needed_permissions = {Permissions.TASK_DELETE}
    ensure_user_permissions(current_user, needed_permissions)
    
    if hard_mode:
        stmt = select(TaskModel).where(TaskModel.id == task_id)
        task_found = db.scalar(stmt)

        if task_found is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

        try:
          db.delete(task_found)
          db.commit()
        except SQLAlchemyError:
          logger.error(f"Failed to delete task {task_id}, hard mode")
          db.rollback()
          raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to delete task")

    else:
        stmt = delete(TaskModel).where(TaskModel.id == task_id)
        result = db.execute(stmt)
        try:            
            db.commit()
        except SQLAlchemyError:
            logger.error(f"Failed to delete task {task_id}, soft mode")
            db.rollback()
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to delete task")

        if result.rowcount == 0:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

def add_search_clause(stmt: Select, params: TaskQueryParams) -> Select:
    valid_search = params.search.strip()
    if not valid_search:
        return stmt

    pattern = f"%{valid_search}%"
    stmt = stmt.where(
        or_(
            TaskModel.title.ilike(pattern),
            TaskModel.content.ilike(pattern),
        )
    )
    return stmt

def add_filter_clauses(stmt: Select, params: TaskQueryParams) -> Select:
    
    if params.id is not None:
        stmt = stmt.where(TaskModel.id == params.id)

    if params.owner is not None:
        stmt = stmt.where(TaskModel.owner == params.owner)

    if params.created_at is not None:
        stmt = stmt.where(TaskModel.created_at == params.created_at)

    if params.created_by is not None:
        stmt = stmt.where(TaskModel.created_by == params.created_by)

    if params.started_at is not None:
        stmt = stmt.where(TaskModel.started_at == params.started_at)

    if params.finished_at is not None:
        stmt = stmt.where(TaskModel.finished_at == params.finished_at)

    if params.severity is not None:
        stmt = stmt.where(TaskModel.severity == params.severity)

    if params.deadline is not None:
        stmt = stmt.where(TaskModel.deadline == params.deadline)

    if params.status is not None:
        stmt = stmt.where(TaskModel.status == params.status)
    
    return stmt

# the creation of task will be the second ordering key
def apply_task_sorting(stmt: Select, params: TaskQueryParams) -> Select:
    sort_map = {
        "id": TaskModel.id,
        "title": TaskModel.title,
        "owner": TaskModel.owner,
        "created_at": TaskModel.created_at,
        "created_by": TaskModel.created_by,
        "started_at": TaskModel.started_at,
        "finished_at": TaskModel.finished_at,
        "severity": TaskModel.severity,
        "deadline": TaskModel.deadline,
        "status": TaskModel.status,
    }
    column = sort_map[params.sort_by]
    direction = desc(column) if params.order == "desc" else asc(column)
    return stmt.order_by(direction, TaskModel.created_at)

def calculate_page_info(params, total_records: int, items_count: int) -> PageInfo:
    page_size = params.limit
    curr_page = (params.offset // page_size) + 1
    total_pages = math.ceil(total_records / page_size)
    has_prev = params.offset > 0
    has_more = (params.offset + items_count) < total_records

    return PageInfo(
        has_more=has_more,
        has_prev=has_prev,
        page_size=page_size,
        curr_page=curr_page,
        total_records=total_records,
        total_pages=total_pages,
    )

@task_router.get ("/", response_model=TaskReadOut) 
def get_tasks(db: DbSession, params: Annotated [TaskQueryParams, Depends()],
              current_user: UserModel = Depends(get_current_user)) -> TaskReadOut:
    logger.debug("Start get_tasks")

    needed_permissions = {Permissions.TASK_READ}
    ensure_user_permissions(current_user, needed_permissions)
    
    stmt = select(TaskModel)
    if params.search:
        stmt = add_search_clause(stmt, params)
    stmt = add_filter_clauses(stmt, params)

    total_records = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    paged_stmt = apply_task_sorting(stmt, params).limit(params.limit).offset(params.offset)
    curr_page_tasks = db.scalars(paged_stmt).all()
    page = calculate_page_info(params,total_records, len(curr_page_tasks))

    return TaskReadOut(tasks=curr_page_tasks, page_info=page)
    
