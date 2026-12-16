from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from src.core.enums import UserLevel
from src.models.user import User
from src.schemas.user import UserLevelUpdateIn, UserLevelUpdateOut
from src.services.admin import HealthCheckError, UserLevelUpdateError, UserNotFoundError

MONGO_URL = "/api/v1/admin/health/mongo"
POSTGRES_URL = "/api/v1/admin/health/postgres"
LEVEL_URL = "/api/v1/admin/level/test_user"
LEVEL_BODY = {"lvl": "Senior"}


@pytest.mark.parametrize(
    ("method", "url", "service_method"),
    [
        ("get", MONGO_URL, "check_mongo_health"),
        ("get", POSTGRES_URL, "check_postgres_health"),
        ("patch", LEVEL_URL, "update_user_level"),
    ],
)
def test_admin_without_token(
    anonymous_client: TestClient, admin_service: Mock, method: str, url: str, service_method: str
) -> None:
    response = anonymous_client.request(method, url, json=LEVEL_BODY)

    assert response.status_code == 401
    getattr(admin_service, service_method).assert_not_called()


# ---------- /health/mongo ----------


def test_check_mongo_connection(client: TestClient, admin_service: Mock, current_user: User) -> None:
    health = {"status": "ok", "database": "test_db", "collections": ["user_actions_logs"]}
    admin_service.check_mongo_health.return_value = health

    response = client.get(MONGO_URL)

    assert response.status_code == 200
    assert response.json() == health
    admin_service.check_mongo_health.assert_called_once_with(current_user)


def test_check_mongo_connection_failed(client: TestClient, admin_service: Mock) -> None:
    admin_service.check_mongo_health.side_effect = HealthCheckError("MongoDB connection failed")

    response = client.get(MONGO_URL)

    assert response.status_code == 503
    assert response.json() == {"detail": "MongoDB connection failed"}


def test_check_mongo_connection_forbidden(client: TestClient, admin_service: Mock) -> None:
    admin_service.check_mongo_health.side_effect = HTTPException(status_code=403, detail="Forbidden")

    response = client.get(MONGO_URL)

    assert response.status_code == 403


# ---------- /health/postgres ----------


def test_check_postgres_connection(client: TestClient, admin_service: Mock, current_user: User) -> None:
    health = {"status": "ok", "database": "test_db", "tables": ["users", "tasks"]}
    admin_service.check_postgres_health.return_value = health

    response = client.get(POSTGRES_URL)

    assert response.status_code == 200
    assert response.json() == health
    admin_service.check_postgres_health.assert_called_once_with(current_user)


def test_check_postgres_connection_failed(client: TestClient, admin_service: Mock) -> None:
    admin_service.check_postgres_health.side_effect = HealthCheckError("PostgreSQL connection failed")

    response = client.get(POSTGRES_URL)

    assert response.status_code == 503
    assert response.json() == {"detail": "PostgreSQL connection failed"}


def test_check_postgres_connection_forbidden(client: TestClient, admin_service: Mock) -> None:
    admin_service.check_postgres_health.side_effect = HTTPException(status_code=403, detail="Forbidden")

    response = client.get(POSTGRES_URL)

    assert response.status_code == 403


# ---------- /level/{user_name} ----------


def test_update_user_level(client: TestClient, admin_service: Mock, current_user: User) -> None:
    admin_service.update_user_level.return_value = UserLevelUpdateOut(
        username="test_user", old_lvl=UserLevel.JUNIOR, new_lvl=UserLevel.SENIOR
    )

    response = client.patch(LEVEL_URL, json=LEVEL_BODY)

    assert response.status_code == 200
    assert response.json() == {"username": "test_user", "old_lvl": "Junior", "new_lvl": "Senior"}
    admin_service.update_user_level.assert_called_once_with(
        "test_user", UserLevelUpdateIn(lvl=UserLevel.SENIOR), current_user
    )


def test_update_user_level_not_found(client: TestClient, admin_service: Mock) -> None:
    admin_service.update_user_level.side_effect = UserNotFoundError("User not found")

    response = client.patch(LEVEL_URL, json=LEVEL_BODY)

    assert response.status_code == 404
    assert response.json() == {"detail": "User not found"}


def test_update_user_level_db_error(client: TestClient, admin_service: Mock) -> None:
    admin_service.update_user_level.side_effect = UserLevelUpdateError("Failed to update user level")

    response = client.patch(LEVEL_URL, json=LEVEL_BODY)

    assert response.status_code == 500
    assert response.json() == {"detail": "Failed to update user level"}


def test_update_user_level_forbidden(client: TestClient, admin_service: Mock) -> None:
    admin_service.update_user_level.side_effect = HTTPException(status_code=403, detail="Forbidden")

    response = client.patch(LEVEL_URL, json=LEVEL_BODY)

    assert response.status_code == 403


@pytest.mark.parametrize("body", [{"lvl": "Boss"}, {}])
def test_update_user_level_invalid_body(client: TestClient, admin_service: Mock, body: dict[str, str]) -> None:
    response = client.patch(LEVEL_URL, json=body)

    assert response.status_code == 422
    admin_service.update_user_level.assert_not_called()
