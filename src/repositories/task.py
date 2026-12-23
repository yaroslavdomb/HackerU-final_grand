from collections.abc import Iterator, Sequence
from typing import Any

from sqlalchemy import Select, asc, desc, func, insert, or_, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from src.core.helper import escaping
from src.models.task import Task as TaskModel
from src.schemas.task import TaskFilterParams, TaskQueryParams


class TaskRepository:
    """Data access to the `tasks` table.

    Builds the search, filter and sorting clauses of task queries.
    On a failed commit the session is rolled back and the original
    SQLAlchemy error is raised again; the services turn it into their own errors.

    Args:
        session: PostgreSQL session.
    """
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_id(self, task_id: int) -> TaskModel | None:
        return self.session.get(TaskModel, task_id)

    def list_by_owner(self, user_id: int) -> Sequence[TaskModel]:
        return self.session.scalars(select(TaskModel).where(TaskModel.owner == user_id)).all()

    def list_by_creator(self, user_id: int) -> Sequence[TaskModel]:
        return self.session.scalars(select(TaskModel).where(TaskModel.created_by == user_id)).all()

    def create(self, task: TaskModel) -> TaskModel:
        self.session.add(task)
        try:
            self.session.commit()
        except IntegrityError:
            self.session.rollback()
            raise
        self.session.refresh(task, attribute_names=["id", "created_at"])
        return task

    def bulk_insert(self, rows: list[dict[str, Any]], batch_size: int) -> None:
        """Inserts the rows in batches in one transaction: all rows are saved or none."""
        try:
            for start in range(0, len(rows), batch_size):
                self.session.execute(insert(TaskModel), rows[start:start + batch_size])
            self.session.commit()
        except IntegrityError:
            self.session.rollback()
            raise

    def save(self) -> None:
        """Commits the changes made to the loaded tasks."""
        try:
            self.session.commit()
        except SQLAlchemyError:
            self.session.rollback()
            raise

    def delete(self, task: TaskModel) -> None:
        try:
            self.session.delete(task)
            self.session.commit()
        except SQLAlchemyError:
            self.session.rollback()
            raise

    def get_page(self, params: TaskQueryParams) -> tuple[Sequence[TaskModel], int]:
        """Returns the tasks of the requested page and the total number of found tasks."""
        stmt = self._build_filtered_query(params)
        total_records = self.session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        paged_stmt = self._apply_sorting(stmt, params).limit(params.limit).offset(params.offset)
        return self.session.scalars(paged_stmt).all(), total_records

    def stream(self, params: TaskFilterParams, batch_size: int) -> Iterator[Sequence[TaskModel]]:
        """Reads the found tasks from the database in batches; the session is
        cleared after each batch."""
        stmt = self._apply_sorting(self._build_filtered_query(params), params)
        stmt = stmt.execution_options(yield_per=batch_size)
        for batch in self.session.scalars(stmt).partitions():
            yield batch
            self.session.expunge_all()

    def _build_filtered_query(self, params: TaskFilterParams) -> Select[TaskModel]:
        stmt = select(TaskModel)
        if params.search:
            stmt = self._add_search_clause(stmt, params)
        return self._add_filter_clauses(stmt, params)

    def _add_search_clause(self, stmt: Select[TaskModel], params: TaskFilterParams) -> Select[TaskModel]:
        if params.search is None:
            return stmt
        trimmed_search = params.search.strip()
        if not trimmed_search:
            return stmt

        safe_search = escaping(trimmed_search)
        pattern = f"%{safe_search}%"
        return stmt.where(
            or_(
                TaskModel.title.ilike(pattern),
                TaskModel.content.ilike(pattern),
            )
        )

    def _add_filter_clauses(self, stmt: Select[TaskModel], params: TaskFilterParams) -> Select[TaskModel]:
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
    def _apply_sorting(self, stmt: Select[TaskModel], params: TaskFilterParams) -> Select[TaskModel]:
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
