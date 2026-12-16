from collections.abc import Callable
from unittest.mock import MagicMock, Mock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from pymongo.errors import PyMongoError
from sqlalchemy.exc import SQLAlchemyError

from src.core.enums import UserLevel
from src.models.user import User
from src.schemas.user import UserLevelUpdateIn
from src.services.admin import AdminService, HealthCheckError, UserLevelUpdateError, UserNotFoundError

MakeUser = Callable[..., User]

TARGET = "test_user"
NOT_ADMINS = [UserLevel.JUNIOR, UserLevel.MIDDLE, UserLevel.SENIOR, UserLevel.TLEAD]
NO_HEALTH_CHECK = [UserLevel.JUNIOR, UserLevel.MIDDLE, UserLevel.SENIOR]


@pytest.fixture
def service(db: Mock, mongo_db: MagicMock) -> AdminService:
    return AdminService(pg_db=db, mongo_db=mongo_db)


@pytest.fixture
def admin(make_user: MakeUser) -> User:
    user = make_user(UserLevel.ADMIN)
    user.username = "admin_user"
    return user


@pytest.fixture
def inspector(monkeypatch: pytest.MonkeyPatch) -> Mock:
    inspector = Mock()
    inspector.get_table_names.return_value = ["users", "tasks"]
    monkeypatch.setattr("src.services.admin.inspect", lambda bind: inspector)
    return inspector


# ---------- check_mongo_health ----------


@pytest.mark.parametrize("lvl", [UserLevel.ADMIN, UserLevel.TLEAD])
def test_check_mongo_health(service: AdminService, mongo_db: MagicMock, make_user: MakeUser, lvl: UserLevel) -> None:
    mongo_db.name = "test_db"
    mongo_db.list_collection_names.return_value = ["user_actions_logs"]

    result = service.check_mongo_health(make_user(lvl))

    assert result == {"status": "ok", "database": "test_db", "collections": ["user_actions_logs"]}
    mongo_db.command.assert_called_once_with("ping")


@pytest.mark.parametrize("lvl", NO_HEALTH_CHECK)
def test_check_mongo_health_forbidden(
    service: AdminService, mongo_db: MagicMock, make_user: MakeUser, lvl: UserLevel
) -> None:
    with pytest.raises(HTTPException) as exc:
        service.check_mongo_health(make_user(lvl))

    assert exc.value.status_code == 403
    mongo_db.command.assert_not_called()


def test_check_mongo_health_db_error(service: AdminService, mongo_db: MagicMock, admin: User) -> None:
    mongo_db.command.side_effect = PyMongoError("no connection")

    with pytest.raises(HealthCheckError):
        service.check_mongo_health(admin)


# ---------- check_postgres_health ----------


@pytest.mark.parametrize("lvl", [UserLevel.ADMIN, UserLevel.TLEAD])
def test_check_postgres_health(
    service: AdminService, db: Mock, inspector: Mock, make_user: MakeUser, lvl: UserLevel
) -> None:
    db.bind.engine.url.database = "test_db"

    result = service.check_postgres_health(make_user(lvl))

    assert result == {"status": "ok", "database": "test_db", "tables": ["users", "tasks"]}
    assert str(db.execute.call_args.args[0]) == "SELECT 1"


@pytest.mark.parametrize("lvl", NO_HEALTH_CHECK)
def test_check_postgres_health_forbidden(service: AdminService, db: Mock, make_user: MakeUser, lvl: UserLevel) -> None:
    with pytest.raises(HTTPException) as exc:
        service.check_postgres_health(make_user(lvl))

    assert exc.value.status_code == 403
    db.execute.assert_not_called()


def test_check_postgres_health_db_error(service: AdminService, db: Mock, inspector: Mock, admin: User) -> None:
    db.execute.side_effect = SQLAlchemyError("no connection")

    with pytest.raises(HealthCheckError):
        service.check_postgres_health(admin)


def test_check_postgres_health_no_inspector_no_bind(
    service: AdminService, db: Mock, admin: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("src.services.admin.inspect", lambda bind: None)
    db.bind = None

    result = service.check_postgres_health(admin)

    assert result == {"status": "ok", "database": None, "tables": []}


# ---------- update_user_level ----------


def test_update_user_level(service: AdminService, db: Mock, make_user: MakeUser, admin: User) -> None:
    user = make_user(UserLevel.JUNIOR)
    db.scalar.return_value = user

    result = service.update_user_level(TARGET, UserLevelUpdateIn(lvl=UserLevel.SENIOR), admin)

    assert result.username == TARGET
    assert result.old_lvl == UserLevel.JUNIOR
    assert result.new_lvl == UserLevel.SENIOR
    assert user.lvl == UserLevel.SENIOR
    db.commit.assert_called_once()


@pytest.mark.parametrize("lvl", NOT_ADMINS)
def test_update_user_level_forbidden(service: AdminService, db: Mock, make_user: MakeUser, lvl: UserLevel) -> None:
    current_user = make_user(lvl)
    current_user.username = "not_admin"

    with pytest.raises(HTTPException) as exc:
        service.update_user_level(TARGET, UserLevelUpdateIn(lvl=UserLevel.SENIOR), current_user)

    assert exc.value.status_code == 403
    db.scalar.assert_not_called()
    db.commit.assert_not_called()


def test_update_user_level_user_not_found(service: AdminService, db: Mock, admin: User) -> None:
    db.scalar.return_value = None

    with pytest.raises(UserNotFoundError):
        service.update_user_level("nobody", UserLevelUpdateIn(lvl=UserLevel.SENIOR), admin)

    db.commit.assert_not_called()


def test_update_user_level_unknown_role() -> None:
    with pytest.raises(ValidationError):
        UserLevelUpdateIn(lvl="Boss")


def test_update_user_level_to_admin_forbidden(
    service: AdminService, db: Mock, make_user: MakeUser, admin: User
) -> None:
    user = make_user(UserLevel.SENIOR)
    db.scalar.return_value = user

    with pytest.raises(HTTPException) as exc:
        service.update_user_level(TARGET, UserLevelUpdateIn(lvl=UserLevel.ADMIN), admin)

    assert exc.value.status_code == 403
    assert user.lvl == UserLevel.SENIOR
    db.commit.assert_not_called()


def test_update_user_level_same_role(service: AdminService, db: Mock, make_user: MakeUser, admin: User) -> None:
    db.scalar.return_value = make_user(UserLevel.SENIOR)

    result = service.update_user_level(TARGET, UserLevelUpdateIn(lvl=UserLevel.SENIOR), admin)

    assert result.username == TARGET
    assert result.old_lvl == UserLevel.SENIOR
    assert result.new_lvl == UserLevel.SENIOR
    db.commit.assert_not_called()


def test_update_user_level_own_role_forbidden(service: AdminService, db: Mock, admin: User) -> None:
    with pytest.raises(HTTPException) as exc:
        service.update_user_level(admin.username, UserLevelUpdateIn(lvl=UserLevel.JUNIOR), admin)

    assert exc.value.status_code == 403
    db.scalar.assert_not_called()
    db.commit.assert_not_called()


def test_update_user_level_commit_error(service: AdminService, db: Mock, make_user: MakeUser, admin: User) -> None:
    db.scalar.return_value = make_user(UserLevel.JUNIOR)
    db.commit.side_effect = SQLAlchemyError("commit failed")

    with pytest.raises(UserLevelUpdateError):
        service.update_user_level(TARGET, UserLevelUpdateIn(lvl=UserLevel.SENIOR), admin)

    db.rollback.assert_called_once()


@pytest.mark.parametrize("reason", ["", "x" * 10_000, "'; DROP TABLE users; --"])
def test_update_user_level_reason(
    service: AdminService, db: Mock, make_user: MakeUser, admin: User, reason: str
) -> None:
    db.scalar.return_value = make_user(UserLevel.JUNIOR)

    result = service.update_user_level(TARGET, UserLevelUpdateIn(lvl=UserLevel.MIDDLE, reason=reason), admin)

    assert result.new_lvl == UserLevel.MIDDLE
    db.commit.assert_called_once()
    db.execute.assert_not_called()
