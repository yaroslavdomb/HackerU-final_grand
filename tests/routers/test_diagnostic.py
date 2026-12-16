from datetime import date, datetime, timezone
from typing import Any
from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from src.models.user import User
from src.schemas.diagnostic import (
    DiagnosticCategory,
    DiagnosticFullOut,
    DiagnosticIn,
    DiagnosticShortOut,
    ResponseType,
)
from src.services.diagnostic import DiagnosticError, DiagnosticNotFoundError, DiagnosticStorageError

TESTS_URL = "/api/v1/admin/checkup"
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


@pytest.mark.parametrize(("method", "service_method"), [("post", "execute"), ("get", "get_results")])
def test_diagnostic_without_token(
    anonymous_client: TestClient, diagnostic_service: Mock, method: str, service_method: str
) -> None:
    response = anonymous_client.request(method, TESTS_URL, json=SHORT_BODY)

    assert response.status_code == 401
    getattr(diagnostic_service, service_method).assert_not_called()


# ---------- POST ----------


def test_execute_short(client: TestClient, diagnostic_service: Mock, current_user: User) -> None:
    diagnostic_service.execute.return_value = short_out()

    response = client.post(TESTS_URL, json=SHORT_BODY)

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == TEST_ID
    assert body["category"] == "Tasks"
    assert body["passed"] == 2
    assert body["failed"] == 1
    assert body["coverage_percent"] == 87.4
    assert "tests" not in body
    assert "coverage" not in body
    diagnostic_service.execute.assert_called_once_with(
        DiagnosticIn(category=DiagnosticCategory.TASKS, response_type=ResponseType.SHORT), current_user
    )


def test_execute_full(client: TestClient, diagnostic_service: Mock) -> None:
    diagnostic_service.execute.return_value = full_out()

    response = client.post(TESTS_URL, json=FULL_BODY)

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
def test_execute_invalid_body(client: TestClient, diagnostic_service: Mock, body: dict[str, str]) -> None:
    response = client.post(TESTS_URL, json=body)

    assert response.status_code == 422
    diagnostic_service.execute.assert_not_called()


@pytest.mark.parametrize(
    ("error", "status_code"),
    [
        (DiagnosticError("Tests produced no results"), 500),
        (DiagnosticStorageError("Failed to save test results"), 503),
        (HTTPException(status_code=403, detail="Forbidden"), 403),
    ],
)
def test_execute_errors(client: TestClient, diagnostic_service: Mock, error: Exception, status_code: int) -> None:
    diagnostic_service.execute.side_effect = error

    response = client.post(TESTS_URL, json=SHORT_BODY)

    assert response.status_code == status_code
    assert response.json() == {"detail": error.detail if isinstance(error, HTTPException) else str(error)}


# ---------- GET ----------


def test_get_results_without_params(client: TestClient, diagnostic_service: Mock, current_user: User) -> None:
    diagnostic_service.get_results.return_value = [full_out()]

    response = client.get(TESTS_URL)

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["id"] == TEST_ID
    assert body[0]["tests"] == FULL_LISTS["tests"]
    diagnostic_service.get_results.assert_called_once_with(current_user, None, None, None)


def test_get_results_with_params(client: TestClient, diagnostic_service: Mock, current_user: User) -> None:
    diagnostic_service.get_results.return_value = []

    response = client.get(TESTS_URL, params={"from": "2026-12-01", "to": "2026-12-16", "id": TEST_ID})

    assert response.status_code == 200
    assert response.json() == []
    diagnostic_service.get_results.assert_called_once_with(
        current_user, date(2026, 12, 1), date(2026, 12, 16), TEST_ID
    )


@pytest.mark.parametrize("params", [{"from": "yesterday"}, {"to": "2026-13-01"}])
def test_get_results_invalid_date(client: TestClient, diagnostic_service: Mock, params: dict[str, str]) -> None:
    response = client.get(TESTS_URL, params=params)

    assert response.status_code == 422
    diagnostic_service.get_results.assert_not_called()


@pytest.mark.parametrize(
    ("error", "status_code"),
    [
        (DiagnosticNotFoundError("Diagnostic not found"), 404),
        (DiagnosticStorageError("Failed to read test results"), 503),
        (HTTPException(status_code=403, detail="Forbidden"), 403),
    ],
)
def test_get_results_errors(client: TestClient, diagnostic_service: Mock, error: Exception, status_code: int) -> None:
    diagnostic_service.get_results.side_effect = error

    response = client.get(TESTS_URL, params={"id": TEST_ID})

    assert response.status_code == status_code
    assert response.json() == {"detail": error.detail if isinstance(error, HTTPException) else str(error)}
