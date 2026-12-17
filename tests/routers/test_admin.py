from datetime import date, datetime, timezone
from typing import Any
from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from src.core.enums import UserLevel
from src.models.user import User
from src.schemas.diagnostic import (
    DiagnosticCategory,
    DiagnosticFullOut,
    DiagnosticIn,
    DiagnosticShortOut,
    ResponseType,
)
from src.schemas.user import UserLevelUpdateIn, UserLevelUpdateOut
from src.services.admin import (
    DiagnosticError,
    DiagnosticNotFoundError,
    DiagnosticStorageError,
    HealthCheckError,
    UserLevelUpdateError,
    UserNotFoundError,
)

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


# ---------- /checkup ----------

CHECKUP_URL = "/api/v1/admin/checkup"
EXECUTED_AT = datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc)
TEST_ID = "6761f0c2a1b2c3d4e5f60718"
SHORT_BODY = {"category": "Tasks", "response_type": "Short"}
FULL_BODY = {"category": "Tasks", "response_type": "Full"}

SHORT_FIELDS: dict[str, Any] = {
    "id": TEST_ID,
    "category": DiagnosticCategory.TASKS,
    "executed_at": EXECUTED_AT,
    "duration_sec": 1.42,
    "passed": 2,
    "failed": 1,
    "errors": 0,
    "skipped": 0,
    "coverage_percent": 87.4,
}
FULL_LISTS: dict[str, Any] = {
    "tests": [
        {"name": "tests/routers/test_task.py::test_create_task", "status": "passed"},
        {"name": "tests/routers/test_task.py::test_get_single_task", "status": "passed"},
        {"name": "tests/services/test_task.py::test_delete_task", "status": "failed"},
    ],
    "coverage": [
        {"file": "src/routers/task.py", "stmts": 76, "miss": 26, "cover": 66.0, "missing": "38, 53, 62-69"},
    ],
}


def short_out() -> DiagnosticShortOut:
    return DiagnosticShortOut(**SHORT_FIELDS)


def full_out() -> DiagnosticFullOut:
    return DiagnosticFullOut(**SHORT_FIELDS, **FULL_LISTS)


@pytest.mark.parametrize(("method", "service_method"), [("post", "execute_checkup"), ("get", "get_checkup_results")])
def test_checkup_without_token(
    anonymous_client: TestClient, admin_service: Mock, method: str, service_method: str
) -> None:
    response = anonymous_client.request(method, CHECKUP_URL, json=SHORT_BODY)

    assert response.status_code == 401
    getattr(admin_service, service_method).assert_not_called()


# ---------- POST ----------


def test_execute_checkup_short(client: TestClient, admin_service: Mock, current_user: User) -> None:
    admin_service.execute_checkup.return_value = short_out()

    response = client.post(CHECKUP_URL, json=SHORT_BODY)

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == TEST_ID
    assert body["category"] == "Tasks"
    assert body["passed"] == 2
    assert body["failed"] == 1
    assert body["coverage_percent"] == 87.4
    assert "tests" not in body
    assert "coverage" not in body
    admin_service.execute_checkup.assert_called_once_with(
        DiagnosticIn(category=DiagnosticCategory.TASKS, response_type=ResponseType.SHORT), current_user
    )


def test_execute_checkup_full(client: TestClient, admin_service: Mock) -> None:
    admin_service.execute_checkup.return_value = full_out()

    response = client.post(CHECKUP_URL, json=FULL_BODY)

    assert response.status_code == 200
    body = response.json()
    assert body["tests"] == FULL_LISTS["tests"]
    assert body["coverage"] == FULL_LISTS["coverage"]


@pytest.mark.parametrize(
    "body",
    [
        {"category": "Boss", "response_type": "Short"},
        {"category": "Tasks", "response_type": "Long"},
        {"category": "Tasks"},
        {},
    ],
)
def test_execute_checkup_invalid_body(client: TestClient, admin_service: Mock, body: dict[str, str]) -> None:
    response = client.post(CHECKUP_URL, json=body)

    assert response.status_code == 422
    admin_service.execute_checkup.assert_not_called()


@pytest.mark.parametrize(
    ("error", "status_code"),
    [
        (DiagnosticError("Tests produced no results"), 500),
        (DiagnosticStorageError("Failed to save test results"), 503),
        (HTTPException(status_code=403, detail="Forbidden"), 403),
    ],
)
def test_execute_checkup_errors(client: TestClient, admin_service: Mock, error: Exception, status_code: int) -> None:
    admin_service.execute_checkup.side_effect = error

    response = client.post(CHECKUP_URL, json=SHORT_BODY)

    assert response.status_code == status_code
    assert response.json() == {"detail": error.detail if isinstance(error, HTTPException) else str(error)}


# ---------- GET ----------


def test_get_checkup_results_without_params(client: TestClient, admin_service: Mock, current_user: User) -> None:
    admin_service.get_checkup_results.return_value = [full_out()]

    response = client.get(CHECKUP_URL)

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["id"] == TEST_ID
    assert body[0]["tests"] == FULL_LISTS["tests"]
    admin_service.get_checkup_results.assert_called_once_with(current_user, None, None, None)


def test_get_checkup_results_with_params(client: TestClient, admin_service: Mock, current_user: User) -> None:
    admin_service.get_checkup_results.return_value = []

    response = client.get(CHECKUP_URL, params={"from": "2026-12-01", "to": "2026-12-16", "id": TEST_ID})

    assert response.status_code == 200
    assert response.json() == []
    admin_service.get_checkup_results.assert_called_once_with(
        current_user, date(2026, 12, 1), date(2026, 12, 16), TEST_ID
    )


@pytest.mark.parametrize("params", [{"from": "yesterday"}, {"to": "2026-13-01"}])
def test_get_checkup_results_invalid_date(client: TestClient, admin_service: Mock, params: dict[str, str]) -> None:
    response = client.get(CHECKUP_URL, params=params)

    assert response.status_code == 422
    admin_service.get_checkup_results.assert_not_called()


@pytest.mark.parametrize(
    ("error", "status_code"),
    [
        (DiagnosticNotFoundError("Diagnostic not found"), 404),
        (DiagnosticStorageError("Failed to read test results"), 503),
        (HTTPException(status_code=403, detail="Forbidden"), 403),
    ],
)
def test_get_checkup_results_errors(client: TestClient, admin_service: Mock, error: Exception, status_code: int) -> None:
    admin_service.get_checkup_results.side_effect = error

    response = client.get(CHECKUP_URL, params={"id": TEST_ID})

    assert response.status_code == status_code
    assert response.json() == {"detail": error.detail if isinstance(error, HTTPException) else str(error)}
