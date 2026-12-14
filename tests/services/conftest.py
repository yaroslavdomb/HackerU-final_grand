from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any
from unittest.mock import MagicMock, Mock

import pytest

from src.core.enums import TaskStatus, UserLevel
from src.models.task import Task
from src.models.user import User

CREATED_AT = datetime(2026, 1, 1, tzinfo=timezone.utc)


@pytest.fixture
def db() -> Mock:
    return Mock()


# MagicMock is needed for mongo_db["collection_name"]
@pytest.fixture
def mongo_db() -> MagicMock:
    return MagicMock()


@pytest.fixture
def make_user() -> Callable[..., User]:
    def _make_user(lvl: UserLevel = UserLevel.JUNIOR) -> User:
        return User(
            id=1,
            username="test_user",
            name="Test",
            surname="User",
            phone="+972501234567",
            email="test_user@example.com",
            created_at=CREATED_AT,
            lvl=lvl,
        )

    return _make_user


@pytest.fixture
def make_task() -> Callable[..., Task]:
    def _make_task(**changes: Any) -> Task:
        fields = {
            "id": 1,
            "title": "Test task",
            "owner": 1,
            "content": "Some content",
            "created_at": CREATED_AT,
            "created_by": 1,
            "severity": 0,
            "status": TaskStatus.PENDING,
        }
        return Task(**{**fields, **changes})

    return _make_task


@pytest.fixture
def action_log() -> dict[str, Any]:
    """One audit record in the format of ActionsLogMiddleware."""
    return {
        "method": "PATCH",
        "path": "/api/v1/tasks/1",
        "query_params": {},
        "input": {"title": "New title"},
        "err_details": None,
        "status_code": 200,
        "executed_at": CREATED_AT,
        "user_name": "test_user",
        "user_level": "Junior",
        "clients_metadata": None,
    }
