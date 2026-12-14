from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from typing import Any
from unittest.mock import MagicMock, Mock

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from src.core.config import settings
from src.core.enums import TaskStatus, UserLevel
from src.models.task import Task
from src.models.user import User
from src.schemas.task import TaskChangeIn, TaskCreateIn, TaskFilterParams, TaskQueryParams, TaskReadOut
from src.services.task import (
    TaskCreationError,
    TaskDeletionError,
    TaskEditionError,
    TaskImportError,
    TaskImportTooLargeError,
    TaskNotFoundError,
    TaskService,
)

MakeUser = Callable[..., User]
MakeTask = Callable[..., Task]

INTEGRITY_ERROR = IntegrityError("statement", {}, Exception("constraint violated"))


@pytest.fixture
def service(db: Mock, mongo_db: MagicMock) -> TaskService:
    return TaskService(db=db, mongo_db=mongo_db)


@pytest.fixture
def import_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """Import limits that do not depend on the .env file."""
    monkeypatch.setattr(settings, "IMPORT_ALLOWED_EXTENSIONS", [".csv"])
    monkeypatch.setattr(settings, "IMPORT_BATCH_SIZE", 2)
    monkeypatch.setattr(settings, "IMPORT_MAX_REPORTED_ERRORS", 10)
    monkeypatch.setattr("src.services.task.IMPORT_MAX_FILE_SIZE", 1000)


# ---------- create ----------

def test_create_task(service: TaskService, db: Mock, make_user: MakeUser) -> None:
    def fake_refresh(task: Task, attribute_names: list[str]) -> None:
        task.id = 10
        task.created_at = datetime.now(timezone.utc)

    db.refresh.side_effect = fake_refresh
    result = service.create_task(TaskCreateIn(title="New", owner=2, content="Text"), make_user(UserLevel.TLEAD))

    saved_task = db.add.call_args.args[0]
    assert result.id == 10
    assert saved_task.title == "New"
    assert saved_task.owner == 2
    assert saved_task.created_by == 1
    db.commit.assert_called_once()


def test_create_task_forbidden(service: TaskService, db: Mock, make_user: MakeUser) -> None:
    with pytest.raises(HTTPException) as exc:
        service.create_task(TaskCreateIn(owner=1, content="Text"), make_user(UserLevel.MIDDLE))

    assert exc.value.status_code == 403
    db.add.assert_not_called()


def test_create_cancelled_task_by_senior_forbidden(service: TaskService, db: Mock, make_user: MakeUser) -> None:
    data = TaskCreateIn(owner=1, content="Text", status=TaskStatus.CANCELLED)

    with pytest.raises(HTTPException) as exc:
        service.create_task(data, make_user(UserLevel.SENIOR))

    assert exc.value.status_code == 403
    db.add.assert_not_called()


def test_create_task_db_error(service: TaskService, db: Mock, make_user: MakeUser) -> None:
    db.commit.side_effect = INTEGRITY_ERROR

    with pytest.raises(TaskCreationError):
        service.create_task(TaskCreateIn(owner=999, content="Text"), make_user(UserLevel.TLEAD))

    db.rollback.assert_called_once()


# ---------- read ----------

def test_get_single_task(service: TaskService, db: Mock, make_user: MakeUser, make_task: MakeTask) -> None:
    db.scalars.return_value.first.return_value = make_task(id=5)

    assert service.get_single_task(5, make_user()).id == 5


def test_get_single_task_not_found(service: TaskService, db: Mock, make_user: MakeUser) -> None:
    db.scalars.return_value.first.return_value = None

    with pytest.raises(TaskNotFoundError):
        service.get_single_task(999, make_user())


def test_get_single_task_forbidden(service: TaskService, db: Mock, make_user: MakeUser) -> None:
    # Admin has no TASK_READ permission
    with pytest.raises(HTTPException) as exc:
        service.get_single_task(1, make_user(UserLevel.ADMIN))

    assert exc.value.status_code == 403
    db.scalars.assert_not_called()


def test_get_multiple_tasks(service: TaskService, db: Mock, make_user: MakeUser, make_task: MakeTask) -> None:
    # 5 tasks in total, the second page of 2 tasks is requested
    db.scalar.return_value = 5
    db.scalars.return_value.all.return_value = [make_task(id=3), make_task(id=4)]
    result = service.get_multiple_tasks(TaskQueryParams(limit=2, offset=2), make_user())

    assert [task.id for task in result.tasks] == [3, 4]
    assert result.page_info.total_records == 5
    assert result.page_info.total_pages == 3
    assert result.page_info.curr_page == 2
    assert result.page_info.has_prev is True
    assert result.page_info.has_more is True


def test_get_multiple_tasks_empty(service: TaskService, db: Mock, make_user: MakeUser) -> None:
    db.scalar.return_value = 0
    db.scalars.return_value.all.return_value = []
    result = service.get_multiple_tasks(TaskQueryParams(limit=10), make_user())

    assert result.tasks == []
    assert result.page_info.total_pages == 0
    assert result.page_info.has_prev is False
    assert result.page_info.has_more is False


# ---------- change ----------

def test_change_task(service: TaskService, db: Mock, make_user: MakeUser, make_task: MakeTask) -> None:
    task = make_task()
    db.get.return_value = task
    service.change_task(TaskChangeIn(title="New title"), 1, make_user(UserLevel.JUNIOR))

    assert task.title == "New title"
    assert task.content == "Some content"
    db.commit.assert_called_once()


@pytest.mark.parametrize(
    ("lvl", "changes"),
    [
        (UserLevel.JUNIOR, {"status": TaskStatus.IN_PROGRESS}),
        (UserLevel.JUNIOR, {"severity": 5}),
        (UserLevel.MIDDLE, {"owner": 2}),
        (UserLevel.MIDDLE, {"deadline": datetime(2026, 2, 1, tzinfo=timezone.utc)}),
        (UserLevel.MIDDLE, {"status": TaskStatus.CLOSED}),
        (UserLevel.SENIOR, {"status": TaskStatus.CANCELLED}),
    ],
)
def test_change_task_forbidden(
    service: TaskService, db: Mock, make_user: MakeUser, lvl: UserLevel, changes: dict[str, Any]
) -> None:
    with pytest.raises(HTTPException) as exc:
        service.change_task(TaskChangeIn(**changes), 1, make_user(lvl))

    assert exc.value.status_code == 403
    db.commit.assert_not_called()


def test_change_task_not_found(service: TaskService, db: Mock, make_user: MakeUser) -> None:
    db.get.return_value = None

    with pytest.raises(TaskNotFoundError):
        service.change_task(TaskChangeIn(title="New title"), 999, make_user())


def test_change_started_at_only_once(
    service: TaskService, db: Mock, make_user: MakeUser, make_task: MakeTask
) -> None:
    started_at = datetime(2026, 1, 2, tzinfo=timezone.utc)
    task = make_task(started_at=started_at)
    db.get.return_value = task
    service.change_task(TaskChangeIn(started_at=started_at + timedelta(days=1)), 1, make_user(UserLevel.MIDDLE))

    assert task.started_at == started_at


def test_finish_not_started_task(service: TaskService, db: Mock, make_user: MakeUser, make_task: MakeTask) -> None:
    # started_at is filled automatically
    task = make_task()
    db.get.return_value = task
    finished_at = task.created_at + timedelta(days=1)
    service.change_task(TaskChangeIn(finished_at=finished_at), 1, make_user(UserLevel.MIDDLE))

    assert task.started_at == finished_at
    assert task.finished_at == finished_at


def test_finish_before_creation(service: TaskService, db: Mock, make_user: MakeUser, make_task: MakeTask) -> None:
    task = make_task()
    db.get.return_value = task

    with pytest.raises(TaskEditionError):
        service.change_task(
            TaskChangeIn(finished_at=task.created_at - timedelta(days=1)), 1, make_user(UserLevel.MIDDLE)
        )

    db.commit.assert_not_called()


def test_deadline_before_start(service: TaskService, db: Mock, make_user: MakeUser, make_task: MakeTask) -> None:
    started_at = datetime(2026, 1, 5, tzinfo=timezone.utc)
    db.get.return_value = make_task(started_at=started_at)

    with pytest.raises(TaskEditionError):
        service.change_task(
            TaskChangeIn(deadline=started_at - timedelta(days=1)), 1, make_user(UserLevel.SENIOR)
        )

    db.commit.assert_not_called()


def test_change_task_db_error(service: TaskService, db: Mock, make_user: MakeUser, make_task: MakeTask) -> None:
    db.get.return_value = make_task()
    db.commit.side_effect = INTEGRITY_ERROR

    with pytest.raises(TaskEditionError):
        service.change_task(TaskChangeIn(owner=999), 1, make_user(UserLevel.SENIOR))

    db.rollback.assert_called_once()


# ---------- delete ----------

def test_delete_task(service: TaskService, db: Mock, make_user: MakeUser, make_task: MakeTask) -> None:
    task = make_task()
    db.scalar.return_value = task
    service.delete_task(1, make_user(UserLevel.TLEAD))

    db.delete.assert_called_once_with(task)
    db.commit.assert_called_once()


def test_delete_task_not_found(service: TaskService, db: Mock, make_user: MakeUser) -> None:
    db.scalar.return_value = None

    with pytest.raises(TaskNotFoundError):
        service.delete_task(999, make_user(UserLevel.TLEAD))

    db.delete.assert_not_called()


def test_delete_task_forbidden(service: TaskService, db: Mock, make_user: MakeUser) -> None:
    with pytest.raises(HTTPException) as exc:
        service.delete_task(1, make_user(UserLevel.SENIOR))

    assert exc.value.status_code == 403
    db.delete.assert_not_called()


def test_delete_task_db_error(service: TaskService, db: Mock, make_user: MakeUser, make_task: MakeTask) -> None:
    db.scalar.return_value = make_task()
    db.commit.side_effect = SQLAlchemyError("connection lost")

    with pytest.raises(TaskDeletionError):
        service.delete_task(1, make_user(UserLevel.TLEAD))

    db.rollback.assert_called_once()


# ---------- import ----------

@pytest.mark.usefixtures("import_settings")
def test_import_tasks(service: TaskService, db: Mock, make_user: MakeUser) -> None:
    content = b"title,owner,content\nFirst,1,Text 1\nSecond,2,Text 2\nThird,3,Text 3\n"
    service.import_tasks("tasks.csv", content, make_user(UserLevel.MIDDLE))

    # 3 rows with batch size 2 are saved by 2 inserts in one transaction
    rows = [row for call in db.execute.call_args_list for row in call.args[1]]
    assert db.execute.call_count == 2
    assert [row["title"] for row in rows] == ["First", "Second", "Third"]
    assert all(row["created_by"] == 1 for row in rows)
    db.commit.assert_called_once()


@pytest.mark.usefixtures("import_settings")
@pytest.mark.parametrize(
    ("filename", "content"),
    [
        pytest.param("tasks.txt", b"owner,content\n1,Text\n", id="wrong extension"),
        pytest.param("tasks.csv", b"", id="empty file"),
        pytest.param("tasks.csv", b"owner,content\n", id="no tasks"),
        pytest.param("tasks.csv", b"owner,content\n1,\xff\xfe\n", id="not UTF-8"),
        pytest.param("tasks.csv", b"title,owner\nFirst,1\n", id="missing column"),
        pytest.param("tasks.csv", b"owner,content,color\n1,Text,red\n", id="unknown column"),
        pytest.param("tasks.csv", b"owner,content\n1,Text,extra\n", id="too many values"),
        pytest.param("tasks.csv", b"owner,content\n1,Text\nabc,Text\n", id="invalid row"),
    ],
)
def test_import_invalid_file(
    service: TaskService, db: Mock, make_user: MakeUser, filename: str, content: bytes
) -> None:
    with pytest.raises(TaskImportError):
        service.import_tasks(filename, content, make_user(UserLevel.MIDDLE))

    db.execute.assert_not_called()
    db.commit.assert_not_called()


@pytest.mark.usefixtures("import_settings")
def test_import_too_large_file(service: TaskService, db: Mock, make_user: MakeUser) -> None:
    with pytest.raises(TaskImportTooLargeError):
        service.import_tasks("tasks.csv", b"a" * 1001, make_user(UserLevel.MIDDLE))

    db.execute.assert_not_called()


def test_import_tasks_forbidden(service: TaskService, db: Mock, make_user: MakeUser) -> None:
    with pytest.raises(HTTPException) as exc:
        service.import_tasks("tasks.csv", b"owner,content\n1,Text\n", make_user(UserLevel.JUNIOR))

    assert exc.value.status_code == 403
    db.execute.assert_not_called()


@pytest.mark.usefixtures("import_settings")
def test_import_closed_task_forbidden(service: TaskService, db: Mock, make_user: MakeUser) -> None:
    # Middle may import tasks but may not close them
    with pytest.raises(HTTPException) as exc:
        service.import_tasks("tasks.csv", b"owner,content,status\n1,Text,closed\n", make_user(UserLevel.MIDDLE))

    assert exc.value.status_code == 403
    db.execute.assert_not_called()


@pytest.mark.usefixtures("import_settings")
def test_import_tasks_db_error(service: TaskService, db: Mock, make_user: MakeUser) -> None:
    db.execute.side_effect = INTEGRITY_ERROR

    with pytest.raises(TaskImportError):
        service.import_tasks("tasks.csv", b"owner,content\n999,Text\n", make_user(UserLevel.MIDDLE))

    db.rollback.assert_called_once()
    db.commit.assert_not_called()


# ---------- export ----------

def test_export_tasks(service: TaskService, db: Mock, make_user: MakeUser, make_task: MakeTask) -> None:
    db.scalars.return_value.partitions.return_value = [[make_task(id=1)], [make_task(id=2)]]
    lines = "".join(service.export_tasks(TaskFilterParams(), make_user(UserLevel.MIDDLE))).splitlines()

    assert lines[0] == ",".join(TaskReadOut.model_fields)
    assert lines[1].startswith("1,Test task,1,Some content,2026-01-01T00:00:00+00:00")
    assert lines[2].startswith("2,Test task")
    assert len(lines) == 3


def test_export_tasks_forbidden(service: TaskService, db: Mock, make_user: MakeUser) -> None:
    with pytest.raises(HTTPException) as exc:
        service.export_tasks(TaskFilterParams(), make_user(UserLevel.JUNIOR))

    assert exc.value.status_code == 403
    db.scalars.assert_not_called()


# ---------- history ----------

def test_get_task_changes(
    service: TaskService, db: Mock, mongo_db: MagicMock, make_task: MakeTask, action_log: dict[str, Any]
) -> None:
    db.get.return_value = make_task()
    collection = mongo_db["user_actions_logs"]
    collection.find.return_value.sort.return_value = [action_log]
    result = service.get_task_changes(1)

    assert len(result) == 1
    assert result[0].input == {"title": "New title"}
    assert collection.find.call_args.args[0] == {"method": "PATCH", "path": "/api/v1/tasks/1"}


def test_get_task_changes_not_found(service: TaskService, db: Mock, mongo_db: MagicMock) -> None:
    db.get.return_value = None

    with pytest.raises(TaskNotFoundError):
        service.get_task_changes(999)

    mongo_db["user_actions_logs"].find.assert_not_called()
