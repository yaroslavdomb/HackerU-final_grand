from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from src.routers.auth import extract_and_store_client_metadata
from src.schemas.user import UserLoginIn, UserLoginOut, UserRegistrationIn
from src.services.auth import UserAlreadyExistsError

REGISTER_URL = "/api/v1/auth/register"
LOGIN_URL = "/api/v1/auth/login"
PASSWORD = "Password1!"
CHROME_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)


@pytest.fixture
def registration_body() -> dict[str, Any]:
    return {
        "username": "new_user",
        "name": "New",
        "surname": "User",
        "phone": "+972501234567",
        "email": "new_user@example.com",
        "password": PASSWORD,
    }


# ---------- /register ----------


def test_register(anonymous_client: TestClient, auth_service: Mock, registration_body: dict[str, Any]) -> None:
    auth_service.register_user.return_value = {"msg": "User with id = 7 created at 2026-01-01"}

    response = anonymous_client.post(REGISTER_URL, json=registration_body)

    assert response.status_code == 201
    assert response.json() == {"msg": "User with id = 7 created at 2026-01-01"}
    auth_service.register_user.assert_called_once_with(UserRegistrationIn(**registration_body))


def test_register_already_exists(
    anonymous_client: TestClient, auth_service: Mock, registration_body: dict[str, Any]
) -> None:
    auth_service.register_user.side_effect = UserAlreadyExistsError("User already exists")

    response = anonymous_client.post(REGISTER_URL, json=registration_body)

    assert response.status_code == 409
    assert response.json() == {"detail": "User already exists"}


@pytest.mark.parametrize(
    "changes",
    [
        {"password": "weak"},
        {"email": "not-an-email"},
        {"phone": "0123"},
        {"username": "x"},
    ],
)
def test_register_invalid_body(
    anonymous_client: TestClient, auth_service: Mock, registration_body: dict[str, Any], changes: dict[str, str]
) -> None:
    response = anonymous_client.post(REGISTER_URL, json={**registration_body, **changes})

    assert response.status_code == 422
    auth_service.register_user.assert_not_called()


def test_register_missing_field(
    anonymous_client: TestClient, auth_service: Mock, registration_body: dict[str, Any]
) -> None:
    registration_body.pop("email")

    response = anonymous_client.post(REGISTER_URL, json=registration_body)

    assert response.status_code == 422
    auth_service.register_user.assert_not_called()


# ---------- /login ----------


def test_login(anonymous_client: TestClient, auth_service: Mock) -> None:
    auth_service.login_user.return_value = UserLoginOut(token="jwt-token")

    response = anonymous_client.post(LOGIN_URL, json={"username": "test_user", "password": PASSWORD})

    assert response.status_code == 200
    assert response.json() == {"token": "jwt-token", "token_type": "Bearer"}
    auth_service.login_user.assert_called_once_with(UserLoginIn(username="test_user", password=PASSWORD))


def test_login_invalid_credentials(anonymous_client: TestClient, auth_service: Mock) -> None:
    auth_service.login_user.side_effect = HTTPException(status_code=401, detail="Invalid credentials")

    response = anonymous_client.post(LOGIN_URL, json={"username": "test_user", "password": PASSWORD})

    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid credentials"}


@pytest.mark.parametrize(
    "body",
    [
        {"username": "test_user"},
        {"password": PASSWORD},
        {"username": "test_user", "password": "weak"},
    ],
)
def test_login_invalid_body(anonymous_client: TestClient, auth_service: Mock, body: dict[str, str]) -> None:
    response = anonymous_client.post(LOGIN_URL, json=body)

    assert response.status_code == 422
    auth_service.login_user.assert_not_called()


# ---------- extract_and_store_client_metadata ----------


def test_extract_client_metadata() -> None:
    request = SimpleNamespace(
        headers={"user-agent": CHROME_UA},
        client=SimpleNamespace(host="10.0.0.1"),
        state=SimpleNamespace(),
    )

    extract_and_store_client_metadata(request)

    meta = request.state.client_meta
    assert meta["ip"] == "10.0.0.1"
    assert meta["user_agent"] == CHROME_UA
    assert meta["os"].startswith("Windows")
    assert meta["browser"].startswith("Chrome")


def test_extract_client_metadata_without_client_and_user_agent() -> None:
    request = SimpleNamespace(headers={}, client=None, state=SimpleNamespace())

    extract_and_store_client_metadata(request)

    meta = request.state.client_meta
    assert meta["ip"] is None
    assert meta["user_agent"] == ""
