from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from unittest.mock import MagicMock, Mock

import pytest

from src.core.enums import UserLevel
from src.models.task import Task
from src.models.user import User
from src.services.user import UserNotFoundError, UserService

MakeUser = Callable[..., User]
MakeTask = Callable[..., Task]

SINCE = datetime(2026, 1, 1, tzinfo=UTC)


@pytest.fixture
def user_logs() -> Mock:
    collection = Mock()
    collection.find.return_value = []
    return collection


@pytest.fixture
def admin_logs() -> Mock:
    collection = Mock()
    collection.find.return_value = []
    return collection


@pytest.fixture
def service(db: Mock, mongo_db: MagicMock, user_logs: Mock, admin_logs: Mock) -> UserService:
    collections = {"user_actions_logs": user_logs, "admin_actions_logs": admin_logs}
    mongo_db.__getitem__.side_effect = lambda name: collections[name]
    db.scalars.return_value.all.return_value = []
    return UserService(pg_db=db, mongo_db=mongo_db)


def test_get_user_profile(service: UserService, db: Mock, make_user: MakeUser) -> None:
    db.scalar.return_value = make_user(UserLevel.SENIOR)
    profile = service.get_user_profile("test_user", SINCE)

    assert profile.id == 1
    assert profile.username == "test_user"
    assert profile.email == "test_user@example.com"
    assert profile.lvl == UserLevel.SENIOR
    assert profile.activity_since == SINCE
    assert profile.owner_of == []
    assert profile.creator_of == []
    assert profile.user_activities == []
    assert profile.admin_activities == []


def test_get_user_profile_not_found(service: UserService, db: Mock, user_logs: Mock, admin_logs: Mock) -> None:
    db.scalar.return_value = None

    with pytest.raises(UserNotFoundError):
        service.get_user_profile("nobody", SINCE)

    user_logs.find.assert_not_called()
    admin_logs.find.assert_not_called()


def test_get_user_profile_tasks(service: UserService, db: Mock, make_user: MakeUser, make_task: MakeTask) -> None:
    # the first query returns owned tasks, the second one - created tasks
    db.scalar.return_value = make_user()
    db.scalars.return_value.all.side_effect = [[make_task(id=1), make_task(id=2)], [make_task(id=3)]]
    profile = service.get_user_profile("test_user", SINCE)

    assert [task.id for task in profile.owner_of] == [1, 2]
    assert [task.id for task in profile.creator_of] == [3]


def test_get_user_profile_activities(
    service: UserService,
    db: Mock,
    make_user: MakeUser,
    user_logs: Mock,
    admin_logs: Mock,
    action_log: dict[str, Any],
) -> None:
    db.scalar.return_value = make_user()
    user_logs.find.return_value = [action_log]
    admin_logs.find.return_value = [{**action_log, "path": "/api/v1/admin/level/test_user"}]
    profile = service.get_user_profile("test_user", SINCE)

    assert [log.path for log in profile.user_activities] == ["/api/v1/tasks/1"]
    assert [log.path for log in profile.admin_activities] == ["/api/v1/admin/level/test_user"]


def test_get_user_profile_activity_since_in_utc(
    service: UserService, db: Mock, make_user: MakeUser, user_logs: Mock, admin_logs: Mock
) -> None:
    # a date without timezone is treated as UTC
    db.scalar.return_value = make_user()
    service.get_user_profile("test_user", datetime(2026, 1, 1))

    expected_filter = {"user_name": "test_user", "executed_at": {"$gte": SINCE}}
    assert user_logs.find.call_args.args[0] == expected_filter
    assert admin_logs.find.call_args.args[0] == expected_filter


def test_get_users(service: UserService, db: Mock, make_user: MakeUser) -> None:
    db.scalars.return_value = [make_user(UserLevel.SENIOR), make_user(UserLevel.JUNIOR)]
    users = service.get_users()

    # only these fields are returned: no email, phone or password hash
    assert [user.model_dump() for user in users] == [
        {"id": 1, "username": "test_user", "lvl": UserLevel.SENIOR},
        {"id": 1, "username": "test_user", "lvl": UserLevel.JUNIOR},
    ]
    assert "ORDER BY users.username" in str(db.scalars.call_args.args[0])


def test_get_users_empty(service: UserService, db: Mock) -> None:
    db.scalars.return_value = []

    assert service.get_users() == []
