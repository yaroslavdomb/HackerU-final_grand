import logging
import math
from datetime import datetime, timezone
from fastapi import HTTPException, status
from sqlalchemy import asc, desc, func, or_, select, Select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from src.core.enums import EXTRA_CONDITION, Permissions, TaskStatus, UserLevel
from src.core.helper import to_utc
from src.core.security import ensure_user_permissions
from src.db.postgresql import PgSession
from src.models.task import Task as TaskModel
from src.models.user import User as UserModel
from src.schemas.page import PageInfo
from src.schemas.task import (
    TaskChangeIn,
    TaskCreateIn,
    TaskCreateOut,
    TaskQueryParams,
    TaskReadOut,
    TasksReadOut,
)

logger = logging.getLogger(__name__)


class TaskCreationError(Exception):
    pass


class TaskEditionError(Exception):
    pass


class TaskDeletionError(Exception):
    pass


class TaskNotFoundError(Exception):
    pass


class TaskService:
    def __init__(self, db: PgSession) -> None:
        self.db = db

    def create_task(self, data: TaskCreateIn, current_user: UserModel) -> TaskCreateOut:
        logger.debug("Start create_new_task service")
        needed_permissions = set()
        needed_permissions.add(Permissions.TASK_CREATE)
        ensure_user_permissions(current_user, needed_permissions)

        if data.status == TaskStatus.CANCELLED and current_user.lvl == UserLevel.SENIOR:
            logger.error(f"create_task, User {current_user.username} try to create a task with CANCELLED status!")
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                                detail="Has no enough permissions")
        new_task = TaskModel(**data.model_dump())
        self.db.add(new_task)
        try:
            self.db.commit()
        except IntegrityError as exc:
            logger.error(f"create_task, IntegrityError: {exc.orig}")
            self.db.rollback()
            raise TaskCreationError("Was not able to create a new task") from exc

        self.db.refresh(new_task, attribute_names=["id", "created_at"])
        return TaskCreateOut(id=new_task.id, created_at=new_task.created_at)

    def _check_permissions(self, data: TaskChangeIn, current_user: UserModel) -> None:
        needed_permissions = set()
        if data.started_at is not None:
            needed_permissions.add(Permissions.TASK_EDIT_STATUS)
        if data.finished_at is not None:
            needed_permissions.add(Permissions.TASK_EDIT_STATUS)
        if data.owner is not None:
            needed_permissions.add(Permissions.TASK_EDIT_OWNER)
        if data.title is not None:
            needed_permissions.add(Permissions.TASK_EDIT_CONTENT)
        if data.content is not None:
            needed_permissions.add(Permissions.TASK_EDIT_CONTENT)
        if data.severity is not None:
            needed_permissions.add(Permissions.TASK_EDIT_SEVERITY)
        if data.status is not None:
            needed_permissions.add(Permissions.TASK_EDIT_STATUS)
            extra_permission = EXTRA_CONDITION.get(data.status)
            if extra_permission is not None:
                needed_permissions.add(extra_permission)
        if data.deadline is not None:
            needed_permissions.add(Permissions.TASK_EDIT_DEADLINE)

        ensure_user_permissions(current_user, needed_permissions)

    def _validate_changes_and_update(self, task: TaskModel, data: TaskChangeIn) -> TaskModel:
        if data.started_at is not None:
            started_at = to_utc(data.started_at)
            if task.started_at is None:
                task.started_at = started_at
            else:
                logger.warning(f"change_task, task {task.id} already started")

        if data.finished_at is not None:
            finished_at = to_utc(data.finished_at)
            if finished_at < task.created_at:
                logger.error(f"Finished time ({finished_at}) before task creation({task.created_at})")
                raise TaskEditionError("Finished time before task creation")
            if task.started_at is None:
                now = datetime.now(timezone.utc)
                task.started_at = min(now, finished_at)
                logger.warning(f"change_task, task {task.id} marked as started!")
            elif finished_at < task.started_at:
                finished_at = task.started_at
            task.finished_at = finished_at

        if data.owner is not None:
            task.owner = data.owner

        if data.title is not None:
            task.title = data.title

        if data.content is not None:
            task.content = data.content

        if data.severity is not None:
            task.severity = data.severity

        if data.status is not None:
            task.status = data.status

        if data.deadline is not None:
            deadline = to_utc(data.deadline)
            if task.started_at is not None and deadline < task.started_at:
                logger.warning(f"change_task, task {task.id} deadline before started_at!")
                raise TaskEditionError(
                    "You try to set the deadline BEFORE the task was started!"
                )
            task.deadline = deadline

        return task


    def change_task(self, data: TaskChangeIn, task_id: int, current_user: UserModel) -> None:
        
        logger.debug("Start change_task service")

        self._check_permissions(data, current_user)

        task_to_update = self.db.get(TaskModel, task_id)
        if task_to_update is None:
            logger.warning(f"change_task, Task with id = {task_id} not found")
            raise TaskNotFoundError("Task not found")

        self._validate_changes_and_update(task_to_update, data)

        try:
            self.db.commit()
        except IntegrityError as exc:
            logger.error(f"change_task, IntegrityError: {exc.orig}")
            self.db.rollback()
            raise TaskEditionError("Was not able to update task") from exc


    def delete_task(self, task_id: int, current_user: UserModel) -> None:
        
        logger.debug("Start delete_task service")

        needed_permissions = {Permissions.TASK_DELETE}
        ensure_user_permissions(current_user, needed_permissions)

        stmt = select(TaskModel).where(TaskModel.id == task_id)
        task_found = self.db.scalar(stmt)
        if task_found is None:
            raise TaskNotFoundError("Task not found")

        try:
            self.db.delete(task_found)
            self.db.commit()
        except SQLAlchemyError as exc:
            logger.error(f"Failed to delete task {task_id}, hard mode")
            self.db.rollback()
            raise TaskDeletionError("Failed to delete task") from exc


    def _add_search_clause(self, stmt: Select, params: TaskQueryParams) -> Select:
        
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


    def _add_filter_clauses(self, stmt: Select, params: TaskQueryParams) -> Select:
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
    def _apply_task_sorting(self, stmt: Select, params: TaskQueryParams) -> Select:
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

    def _calculate_page_info(self, params: TaskQueryParams, total_records: int, items_count: int) -> PageInfo:
        page_size = params.limit
        if page_size <= 0:
            raise ValueError("limit must be greater than 0")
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

    def get_multiple_tasks( self, params: TaskQueryParams, current_user: UserModel,) -> TasksReadOut:
        
        logger.debug("Start get_multiple_tasks service")

        needed_permissions = {Permissions.TASK_READ}
        ensure_user_permissions(current_user, needed_permissions)

        stmt = select(TaskModel)
        if params.search:
            stmt = self._add_search_clause(stmt, params)
        stmt = self._add_filter_clauses(stmt, params)

        total_records = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        paged_stmt = self._apply_task_sorting(stmt, params).limit(params.limit).offset(params.offset)
        curr_page_tasks = self.db.scalars(paged_stmt).all()
        page = self._calculate_page_info(params, total_records, len(curr_page_tasks))

        return TasksReadOut(tasks=curr_page_tasks, page_info=page)


    def get_single_task(self, task_id: int, current_user: UserModel) -> TaskReadOut:
        logger.debug("Start get_single_task service")

        needed_permissions = {Permissions.TASK_READ}
        ensure_user_permissions(current_user, needed_permissions)

        stmt = select(TaskModel).where(TaskModel.id == task_id)
        result = self.db.scalars(stmt).first()
        if result is None:
            raise TaskNotFoundError("Task not found")

        return TaskReadOut.model_validate(result)