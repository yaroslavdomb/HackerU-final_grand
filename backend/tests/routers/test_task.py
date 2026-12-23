from datetime import UTC, datetime
from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.core.enums import TaskStatus, UserLevel
from src.models.task import Task
from src.models.user import User
from src.routers.task import get_task_service
from src.services.task import (
    TaskCreationError,
    TaskDeletionError,
    TaskEditionError,
    TaskImportError,
    TaskImportTooLargeError,
    TaskNotFoundError,
)

TASK_BODY = {"title": "New task", "owner": 1, "content": "Some content"}
CSV_FILE = {"file": ("tasks.csv", b"owner,content\n1,Text\n", "text/csv")}


@pytest.fixture
def task_service(app: FastAPI) -> Mock:
    """Replaces TaskService with a mock, so the service errors can be raised directly."""
    service = Mock()
    app.dependency_overrides[get_task_service] = lambda: service
    return service


def test_request_without_token(anonymous_client: TestClient) -> None:
    response = anonymous_client.get("/api/v1/tasks/1")

    assert response.status_code == 401


def test_delete_task_forbidden(client: TestClient, db: Mock, current_user: User) -> None:
    current_user.lvl = UserLevel.SENIOR
    response = client.delete("/api/v1/tasks/1")

    assert response.status_code == 403
    db.delete.assert_not_called()


def test_change_task_status_forbidden(client: TestClient, db: Mock, current_user: User) -> None:
    current_user.lvl = UserLevel.JUNIOR
    response = client.patch("/api/v1/tasks/1", json={"status": "in_progress"})

    assert response.status_code == 403
    db.commit.assert_not_called()


def test_create_task(client: TestClient, db: Mock, current_user: User) -> None:
    current_user.lvl = UserLevel.TLEAD
    def fake_refresh(task: Task, attribute_names: list[str]) -> None:
        task.id = 1
        task.created_at = datetime.now(UTC)

    db.refresh.side_effect = fake_refresh
    response = client.post("/api/v1/tasks/", json={"title": "New task", "owner": 1, "content": "Some content"})

    assert response.status_code == 201
    assert response.json()["id"] == 1
    db.commit.assert_called_once()


def test_create_task_forbidden(client: TestClient, db: Mock, current_user: User) -> None:
    current_user.lvl = UserLevel.JUNIOR
    response = client.post("/api/v1/tasks/", json={"title": "New task", "owner": 1, "content": "Some content"})

    assert response.status_code == 403
    db.add.assert_not_called()


def test_get_single_task(client: TestClient, db: Mock) -> None:
    db.get.return_value = Task(
        id=1,
        title="Test task",
        owner=1,
        content="Some content",
        created_at=datetime.now(UTC),
        created_by=1,
        severity=0,
        status=TaskStatus.PENDING,
    )

    response = client.get("/api/v1/tasks/1")

    assert response.status_code == 200
    assert response.json()["id"] == 1
    assert response.json()["title"] == "Test task"

# configure first call return when the call will be executed
def test_get_single_task_not_found(client: TestClient, db: Mock) -> None:
    db.get.return_value = None
    response = client.get("/api/v1/tasks/1230")

    assert response.status_code == 404
    assert response.json() == {"detail": "Task not found"}


# ---------- service errors -> HTTP codes ----------


def test_create_task_service_error(client: TestClient, task_service: Mock) -> None:
    task_service.create_task.side_effect = TaskCreationError("Was not able to create a new task")

    response = client.post("/api/v1/tasks/", json=TASK_BODY)

    assert response.status_code == 400
    assert response.json() == {"detail": "Was not able to create a new task"}


@pytest.mark.parametrize(
    ("error", "status_code"),
    [
        (TaskImportTooLargeError("File size exceeds 1 MB"), 413),
        (TaskImportError("File is empty"), 400),
    ],
)
def test_import_tasks_service_errors(
    client: TestClient, task_service: Mock, error: Exception, status_code: int
) -> None:
    task_service.import_tasks.side_effect = error

    response = client.post("/api/v1/tasks/import", files=CSV_FILE)

    assert response.status_code == status_code
    assert response.json() == {"detail": str(error)}


@pytest.mark.parametrize(
    ("error", "status_code"),
    [
        (TaskNotFoundError("Task not found"), 404),
        (TaskEditionError("Was not able to update task"), 400),
    ],
)
def test_change_task_service_errors(
    client: TestClient, task_service: Mock, error: Exception, status_code: int
) -> None:
    task_service.change_task.side_effect = error

    response = client.patch("/api/v1/tasks/1", json={"title": "New title"})

    assert response.status_code == status_code
    assert response.json() == {"detail": str(error)}


@pytest.mark.parametrize(
    ("error", "status_code"),
    [
        (TaskNotFoundError("Task not found"), 404),
        (TaskDeletionError("Failed to delete task"), 400),
    ],
)
def test_delete_task_service_errors(
    client: TestClient, task_service: Mock, error: Exception, status_code: int
) -> None:
    task_service.delete_task.side_effect = error

    response = client.delete("/api/v1/tasks/1")

    assert response.status_code == status_code
    assert response.json() == {"detail": str(error)}


def test_get_task_changes_not_found(client: TestClient, task_service: Mock, current_user: User) -> None:
    current_user.lvl = UserLevel.MIDDLE
    task_service.get_task_changes.side_effect = TaskNotFoundError("Task not found")

    response = client.get("/api/v1/tasks/1/changes")

    assert response.status_code == 404
    assert response.json() == {"detail": "Task not found"}
