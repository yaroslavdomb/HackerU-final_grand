from datetime import datetime, timezone
from unittest.mock import Mock
from fastapi.testclient import TestClient

from src.core.enums import TaskStatus, UserLevel
from src.models.task import Task
from src.models.user import User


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
        task.created_at = datetime.now(timezone.utc)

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
    db.scalars.return_value.first.return_value = Task(
        id=1,
        title="Test task",
        owner=1,
        content="Some content",
        created_at=datetime.now(timezone.utc),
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
    db.scalars.return_value.first.return_value = None
    response = client.get("/api/v1/tasks/1230")

    assert response.status_code == 404
    assert response.json() == {"detail": "Task not found"}
