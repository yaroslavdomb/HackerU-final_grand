from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any
from unittest.mock import Mock

import jwt
import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from src.core.config import settings
from src.core.enums import UserLevel
from src.core.security import hash_password, hasher
from src.models.user import User
from src.schemas.user import UserLoginIn, UserLoginOut, UserRegistrationIn
from src.services.auth import AuthService, UserAlreadyExistsError

MakeUser = Callable[..., User]

PASSWORD = "Password1!"
CREATED_AT = datetime(2026, 1, 1, tzinfo=timezone.utc)


@pytest.fixture
def service(db: Mock) -> AuthService:
    return AuthService(db=db)


@pytest.fixture
def registration_data() -> dict[str, Any]:
    return {
        "username": "new_user",
        "name": "New",
        "surname": "User",
        "phone": "+972501234567",
        "email": "new_user@example.com",
        "password": PASSWORD,
    }


@pytest.fixture
def refresh_sets_id(db: Mock) -> None:
    """db.refresh fills id and created_at like the real database does."""

    def _refresh(user: User, attribute_names: list[str]) -> None:
        user.id = 7
        user.created_at = CREATED_AT

    db.refresh.side_effect = _refresh


@pytest.fixture
def stored_user(db: Mock, make_user: MakeUser) -> User:
    user = make_user(UserLevel.SENIOR)
    user.hashed_pass = hash_password(PASSWORD)
    db.query.return_value.filter.return_value.first.return_value = user
    return user


# ---------- register_user ----------


def test_register_user(
    service: AuthService, db: Mock, registration_data: dict[str, Any], refresh_sets_id: None
) -> None:
    result = service.register_user(UserRegistrationIn(**registration_data))

    user = db.add.call_args.args[0]
    assert user.username == "new_user"
    assert user.email == "new_user@example.com"
    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(user, attribute_names=["id", "created_at"])
    assert result == {"msg": f"User with id = 7 created at {CREATED_AT}"}


def test_register_user_password_hashed(
    service: AuthService, db: Mock, registration_data: dict[str, Any], refresh_sets_id: None
) -> None:
    service.register_user(UserRegistrationIn(**registration_data))

    user = db.add.call_args.args[0]
    assert user.hashed_pass != PASSWORD
    assert hasher.verify(PASSWORD, user.hashed_pass)
    assert not hasattr(user, "password")


def test_register_user_already_exists(service: AuthService, db: Mock, registration_data: dict[str, Any]) -> None:
    db.commit.side_effect = IntegrityError("INSERT", {}, Exception("duplicate key"))

    with pytest.raises(UserAlreadyExistsError):
        service.register_user(UserRegistrationIn(**registration_data))

    db.rollback.assert_called_once()
    db.refresh.assert_not_called()


@pytest.mark.parametrize(
    "password",
    [
        "Pa1!",  # shorter than 8
        "password1!",  # no capital letter
        "PASSWORD1!",  # no small letter
        "Password!!",  # no digit
        "Password11",  # no special char from "!@_"
    ],
)
def test_register_user_invalid_password(registration_data: dict[str, Any], password: str) -> None:
    with pytest.raises(ValidationError):
        UserRegistrationIn(**{**registration_data, "password": password})


@pytest.mark.parametrize("field", ["username", "name"])
def test_register_user_sql_injection(
    service: AuthService, db: Mock, registration_data: dict[str, Any], refresh_sets_id: None, field: str
) -> None:
    injection = "'; DROP TABLE users; --"
    service.register_user(UserRegistrationIn(**{**registration_data, field: injection}))

    user = db.add.call_args.args[0]
    assert getattr(user, field) == injection
    db.execute.assert_not_called()


# ---------- login_user ----------


def test_login_user(service: AuthService, stored_user: User) -> None:
    result = service.login_user(UserLoginIn(username="test_user", password=PASSWORD))

    assert isinstance(result, UserLoginOut)
    assert result.token_type == "Bearer"
    payload = jwt.decode(result.token, settings.AUTH_SECRET_KEY, algorithms=[settings.AUTH_ALGORITHM])
    assert payload["username"] == "test_user"
    assert payload["lvl"] == UserLevel.SENIOR
    assert "exp" in payload
    assert "iat" in payload


def test_login_user_not_found(service: AuthService, db: Mock) -> None:
    db.query.return_value.filter.return_value.first.return_value = None

    with pytest.raises(HTTPException) as exc:
        service.login_user(UserLoginIn(username="nobody", password=PASSWORD))

    assert exc.value.status_code == 401
    assert exc.value.detail == "Invalid credentials"


def test_login_user_wrong_password(service: AuthService, stored_user: User) -> None:
    with pytest.raises(HTTPException) as exc:
        service.login_user(UserLoginIn(username="test_user", password="Wrong_pass1"))

    assert exc.value.status_code == 401
    assert exc.value.detail == "Invalid credentials"


@pytest.mark.parametrize("password", ["", "short", "nouppercase1!"])
def test_login_user_invalid_input(password: str) -> None:
    with pytest.raises(ValidationError):
        UserLoginIn(username="test_user", password=password)
