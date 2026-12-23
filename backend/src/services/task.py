import csv
import io
import logging
import math
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

from fastapi import HTTPException, status
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from src.core.config import settings
from src.core.enums import EXTRA_CONDITION, Permissions, TaskStatus, UserLevel
from src.core.helper import to_utc
from src.core.security import ensure_user_permissions
from src.db.mongo import MongoDb
from src.db.postgresql import PgSession
from src.models.task import Task as TaskModel
from src.models.user import User as UserModel
from src.repositories.action_log import ActionLogRepository
from src.repositories.task import TaskRepository
from src.schemas.page import PageInfo
from src.schemas.task import (
    TaskChangeIn,
    TaskCreateIn,
    TaskCreateOut,
    TaskFilterParams,
    TaskQueryParams,
    TaskReadOut,
    TasksReadOut,
)
from src.schemas.user import ActionLogOut

logger = logging.getLogger(__name__)

IMPORT_MAX_FILE_SIZE = settings.IMPORT_MAX_FILE_SIZE_MB * 1024 * 1024


class TaskCreationError(Exception):
    """The database rejected a new task, for example an unknown owner;
    the router answers 400."""


class TaskImportError(Exception):
    """The import file is invalid (extension, encoding, columns or rows)
    or the database rejected the rows; the router answers 400."""


class TaskImportTooLargeError(TaskImportError):
    """The import file is larger than IMPORT_MAX_FILE_SIZE_MB; the router answers 413."""


class TaskEditionError(Exception):
    """The change is not valid, for example the finish time is before the
    creation time or the deadline is before the start, or the database
    rejected the update; the router answers 400."""


class TaskDeletionError(Exception):
    """The database failed to delete the task; the router answers 400."""


class TaskNotFoundError(Exception):
    """There is no task with the requested id; the router answers 404."""


class TaskService:
    """Business logic of tasks stored in PostgreSQL.

    Every operation first checks the permissions of the current user.
    Supported operations:
        - create a task; the creator is the current user;
        - read one task or a page of tasks with search, filters and sorting;
        - partial update, where each changed field needs its own permission;
        - delete a task;
        - import tasks from a CSV file: all rows are validated first and
          inserted in batches in one transaction, so either all rows are
          saved or none;
        - export tasks to CSV as a stream read from the database in batches;
        - read the history of task changes (PATCH records) from the MongoDB audit log.

    Args:
        db: PostgreSQL session.
        mongo_db: MongoDB database.
    """
    def __init__(self, db: PgSession, mongo_db: MongoDb) -> None:
        self.tasks = TaskRepository(db)
        self.action_logs = ActionLogRepository(mongo_db)

    def create_task(self, data: TaskCreateIn, current_user: UserModel) -> TaskCreateOut:
        logger.debug("Start create_new_task service")
        needed_permissions = set()
        needed_permissions.add(Permissions.TASK_CREATE)
        ensure_user_permissions(current_user, needed_permissions)

        if data.status == TaskStatus.CANCELLED and current_user.lvl == UserLevel.SENIOR:
            logger.error(f"create_task, User {current_user.username} try to create a task with CANCELLED status!")
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                                detail="Has no enough permissions")
        new_task = TaskModel(**data.model_dump(), created_by=current_user.id)
        try:
            self.tasks.create(new_task)
        except IntegrityError as exc:
            logger.error(f"create_task, IntegrityError: {exc.orig}")
            raise TaskCreationError("Was not able to create a new task") from exc

        return TaskCreateOut(id=new_task.id, created_at=new_task.created_at)

    def _parse_import_file(self, filename: str | None, content: bytes) -> list[TaskCreateIn]:
        extension = Path(filename or "").suffix.lower()
        if extension not in settings.IMPORT_ALLOWED_EXTENSIONS:
            logger.error(f"import_tasks, wrong file extension: '{filename}'")
            raise TaskImportError(f"Allowed file types: {', '.join(settings.IMPORT_ALLOWED_EXTENSIONS)}")

        if len(content) > IMPORT_MAX_FILE_SIZE:
            logger.error(f"import_tasks, file '{filename}' exceeds size limit")
            raise TaskImportTooLargeError(f"File size exceeds {settings.IMPORT_MAX_FILE_SIZE_MB} MB")

        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            logger.error(f"import_tasks, file '{filename}' is not UTF-8")
            raise TaskImportError("File must be UTF-8 encoded") from exc

        if not text.strip():
            raise TaskImportError("File is empty")

        reader = csv.DictReader(io.StringIO(text))

        if not reader.fieldnames:
            raise TaskImportError("File has no header row")
        reader.fieldnames = [name.strip() for name in reader.fieldnames]

        allowed_fields = set(TaskCreateIn.model_fields)
        required_fields = {name for name, field in TaskCreateIn.model_fields.items() if field.is_required()}
        unknown_fields = set(reader.fieldnames) - allowed_fields
        if unknown_fields:
            raise TaskImportError(f"Unknown columns: {', '.join(sorted(unknown_fields))}")
        missing_fields = required_fields - set(reader.fieldnames)
        if missing_fields:
            raise TaskImportError(f"Missing required columns: {', '.join(sorted(missing_fields))}")

        tasks: list[TaskCreateIn] = []
        errors: list[str] = []
        try:
            for row in reader:
                if None in row:
                    errors.append(f"line {reader.line_num}: too many values")
                    continue
                values = {key: value.strip() for key, value in row.items() if value is not None and value.strip()}
                if not values:
                    continue
                try:
                    tasks.append(TaskCreateIn.model_validate(values))
                except ValidationError as exc:
                    details = "; ".join(f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in exc.errors())
                    errors.append(f"line {reader.line_num}: {details}")
        except csv.Error as exc:
            logger.error(f"import_tasks, broken file format: {exc}")
            raise TaskImportError(f"Broken file format: {exc}") from exc

        if errors:
            logger.error(f"import_tasks, {len(errors)} invalid rows in '{filename}'")
            raise TaskImportError(" | ".join(errors[:settings.IMPORT_MAX_REPORTED_ERRORS]))

        if not tasks:
            raise TaskImportError("File contains no tasks")

        return tasks

    def import_tasks(self, filename: str | None, content: bytes, current_user: UserModel) -> None:
        logger.debug("Start import_tasks service")
        ensure_user_permissions(current_user, {Permissions.TASK_IMPORT})

        tasks = self._parse_import_file(filename, content)

        extra_permissions = {EXTRA_CONDITION[task.status] for task in tasks if task.status in EXTRA_CONDITION}
        if extra_permissions:
            ensure_user_permissions(current_user, extra_permissions)

        rows = [{**task.model_dump(exclude_none=True), "created_by": current_user.id} for task in tasks]
        try:
            self.tasks.bulk_insert(rows, settings.IMPORT_BATCH_SIZE)
        except IntegrityError as exc:
            logger.error(f"import_tasks, IntegrityError: {exc.orig}")
            raise TaskImportError("Was not able to import tasks") from exc

        logger.info(f"import_tasks, user {current_user.username} imported {len(rows)} tasks")

    def export_tasks(self, params: TaskFilterParams, current_user: UserModel) -> Iterator[str]:
        logger.debug("Start export_tasks service")
        ensure_user_permissions(current_user, {Permissions.TASK_EXPORT})
        logger.info(f"export_tasks, user {current_user.username} started export")
        return self._generate_export_csv(params)

    def _generate_export_csv(self, params: TaskFilterParams) -> Iterator[str]:
        columns = list(TaskReadOut.model_fields)
        buffer = io.StringIO()
        writer = csv.writer(buffer)

        writer.writerow(columns)
        yield buffer.getvalue()

        exported = 0
        for batch in self.tasks.stream(params, settings.EXPORT_BATCH_SIZE):
            buffer.seek(0)
            buffer.truncate(0)
            for task in batch:
                writer.writerow([self._to_csv_value(getattr(task, column)) for column in columns])
            yield buffer.getvalue()

            exported += len(batch)

        logger.info(f"export_tasks, {exported} tasks exported")

    @staticmethod
    def _to_csv_value(value: object) -> object:
        if value is None:
            return ""
        if isinstance(value, datetime):
            return value.isoformat()
        return value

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
                now = datetime.now(UTC)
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

        task_to_update = self.tasks.get_by_id(task_id)
        if task_to_update is None:
            logger.warning(f"change_task, Task with id = {task_id} not found")
            raise TaskNotFoundError("Task not found")

        self._validate_changes_and_update(task_to_update, data)

        try:
            self.tasks.save()
        except IntegrityError as exc:
            logger.error(f"change_task, IntegrityError: {exc.orig}")
            raise TaskEditionError("Was not able to update task") from exc


    def delete_task(self, task_id: int, current_user: UserModel) -> None:
        
        logger.debug("Start delete_task service")

        needed_permissions = {Permissions.TASK_DELETE}
        ensure_user_permissions(current_user, needed_permissions)

        task_found = self.tasks.get_by_id(task_id)
        if task_found is None:
            raise TaskNotFoundError("Task not found")

        try:
            self.tasks.delete(task_found)
        except SQLAlchemyError as exc:
            logger.error(f"Failed to delete task {task_id}, hard mode")
            raise TaskDeletionError("Failed to delete task") from exc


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

        curr_page_tasks, total_records = self.tasks.get_page(params)
        page = self._calculate_page_info(params, total_records, len(curr_page_tasks))

        return TasksReadOut(tasks=curr_page_tasks, page_info=page)


    def get_single_task(self, task_id: int, current_user: UserModel) -> TaskReadOut:
        logger.debug("Start get_single_task service")

        needed_permissions = {Permissions.TASK_READ}
        ensure_user_permissions(current_user, needed_permissions)

        result = self.tasks.get_by_id(task_id)
        if result is None:
            raise TaskNotFoundError("Task not found")

        return TaskReadOut.model_validate(result)


    def get_task_changes(self, task_id: int) -> list[ActionLogOut]:
        logger.debug("Start get_task_changes service")

        if self.tasks.get_by_id(task_id) is None:
            logger.warning(f"get_task_changes, Task with id = {task_id} not found")
            raise TaskNotFoundError("Task not found")

        records = self.action_logs.find_task_changes(task_id)

        return [ActionLogOut.model_validate(doc) for doc in records]