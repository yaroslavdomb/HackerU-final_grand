import asyncio
from datetime import datetime
from typing import Any
from unittest.mock import MagicMock, Mock

import pytest
from fastapi import FastAPI, HTTPException, Request
from fastapi.testclient import TestClient
from pymongo.errors import AutoReconnect, ConnectionFailure, ServerSelectionTimeoutError
from starlette.responses import PlainTextResponse, Response

from src.middleware.audit import (
    ActionsLogMiddleware,
    detect_collection_name,
    get_response_error_detail,
    has_sensitive_info,
    mask_sensitive_info,
)

TOKEN_PAYLOAD = {"username": "test_user", "lvl": "Junior"}
CLIENT_META = {"ip": "1.1.1.1", "user_agent": "UA", "os": "Windows 10", "browser": "Chrome 120"}


@pytest.fixture
def user_logs() -> Mock:
    return Mock()


@pytest.fixture
def admin_logs() -> Mock:
    return Mock()


@pytest.fixture
def mongo(monkeypatch: pytest.MonkeyPatch, user_logs: Mock, admin_logs: Mock) -> Mock:
    collections = {"user_actions_logs": user_logs, "admin_actions_logs": admin_logs}
    db = MagicMock()
    db.__getitem__.side_effect = lambda name: collections[name]
    manager = Mock()
    manager.get_database.return_value = db
    monkeypatch.setattr("src.middleware.audit.mongo_manager", manager)
    return manager


@pytest.fixture
def client(mongo: Mock) -> TestClient:
    app = FastAPI()
    app.add_middleware(ActionsLogMiddleware)

    @app.get("/api/v1/tasks")
    def get_tasks() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/v1/tasks")
    async def create_task(request: Request) -> dict[str, str]:
        request.state.token_payload = TOKEN_PAYLOAD
        return {"status": "created"}

    @app.get("/api/v1/tasks/missing")
    def missing_task() -> None:
        raise HTTPException(status_code=404, detail="Task not found")

    @app.get("/api/v1/tasks/text-error")
    def text_error() -> PlainTextResponse:
        return PlainTextResponse("plain error", status_code=500)

    @app.post("/api/v1/auth/login")
    async def login(request: Request) -> dict[str, str]:
        request.state.client_meta = CLIENT_META
        return {"token": "jwt"}

    @app.get("/api/v1/admin/health/mongo")
    def admin_health() -> dict[str, str]:
        return {"status": "ok"}

    return TestClient(app)


def logged_record(collection: Mock) -> dict[str, Any]:
    collection.insert_one.assert_called_once()
    return collection.insert_one.call_args.args[0]


# ---------- writing to collections ----------


def test_user_request_logged(client: TestClient, user_logs: Mock, admin_logs: Mock) -> None:
    response = client.get("/api/v1/tasks", params={"page": "2"})

    assert response.status_code == 200
    record = logged_record(user_logs)
    assert record["method"] == "GET"
    assert record["path"] == "/api/v1/tasks"
    assert record["query_params"] == {"page": "2"}
    assert record["input"] is None
    assert record["err_details"] is None
    assert record["status_code"] == 200
    assert isinstance(record["executed_at"], datetime)
    assert record["executed_at"].tzinfo is not None
    assert record["user_name"] == "Unregistered"
    assert record["user_level"] == "Unregistered"
    assert record["clients_metadata"] is None
    admin_logs.insert_one.assert_not_called()


def test_admin_request_logged(client: TestClient, user_logs: Mock, admin_logs: Mock) -> None:
    client.get("/api/v1/admin/health/mongo")

    assert logged_record(admin_logs)["path"] == "/api/v1/admin/health/mongo"
    user_logs.insert_one.assert_not_called()


@pytest.mark.parametrize("path", ["/docs", "/openapi.json"])
def test_skipped_paths_not_logged(client: TestClient, user_logs: Mock, admin_logs: Mock, path: str) -> None:
    client.get(path)

    user_logs.insert_one.assert_not_called()
    admin_logs.insert_one.assert_not_called()


# ---------- body and user ----------


def test_body_and_user_logged(client: TestClient, user_logs: Mock) -> None:
    body = {"title": "New task", "password": "not_masked_here"}
    client.post("/api/v1/tasks", json=body)

    record = logged_record(user_logs)
    assert record["input"] == body
    assert record["user_name"] == "test_user"
    assert record["user_level"] == "Junior"


def test_password_masked_on_login(client: TestClient, user_logs: Mock) -> None:
    client.post("/api/v1/auth/login", json={"username": "test_user", "password": "Password1!"})

    record = logged_record(user_logs)
    assert record["input"] == {"username": "test_user", "password": "*****"}
    assert record["clients_metadata"] == CLIENT_META


def test_invalid_json_body_logged_as_none(client: TestClient, user_logs: Mock) -> None:
    response = client.post(
        "/api/v1/tasks", content=b"{not json", headers={"content-type": "application/json"}
    )

    assert response.status_code == 200
    assert logged_record(user_logs)["input"] is None


def test_not_json_body_not_logged(client: TestClient, user_logs: Mock) -> None:
    client.post("/api/v1/tasks", content=b"title=x", headers={"content-type": "text/plain"})

    assert logged_record(user_logs)["input"] is None


# ---------- errors ----------


def test_error_detail_logged(client: TestClient, user_logs: Mock) -> None:
    response = client.get("/api/v1/tasks/missing")

    # the client still gets the original response
    assert response.status_code == 404
    assert response.json() == {"detail": "Task not found"}
    record = logged_record(user_logs)
    assert record["status_code"] == 404
    assert record["err_details"] == "Task not found"


def test_plain_text_error_logged(client: TestClient, user_logs: Mock) -> None:
    response = client.get("/api/v1/tasks/text-error")

    assert response.status_code == 500
    assert response.text == "plain error"
    assert logged_record(user_logs)["err_details"] == "plain error"


class TestMongoFailure:
    MONGO_ERRORS = (ServerSelectionTimeoutError, AutoReconnect, ConnectionFailure)
    call_count = 0

    @pytest.mark.parametrize("run", range(4))
    def test_mongo_failure_does_not_break_response(
        self, client: TestClient, user_logs: Mock, run: int
    ) -> None:
        error_cls = TestMongoFailure.MONGO_ERRORS[TestMongoFailure.call_count % 3]
        TestMongoFailure.call_count += 1
        user_logs.insert_one.side_effect = error_cls("Mongo is down")

        response = client.get("/api/v1/tasks")

        assert response.status_code == 200
        assert response.json() == {"status": "ok"}
        user_logs.insert_one.assert_called_once()


# ---------- helpers ----------


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("/docs", None),
        ("/openapi.json", None),
        ("/static/logo.png", None),
        ("/api/v1/admin/level/test_user", "admin_actions_logs"),
        ("/api/v1/tasks", "user_actions_logs"),
        ("/api/v1/auth/login", "user_actions_logs"),
    ],
)
def test_detect_collection_name(path: str, expected: str | None) -> None:
    assert detect_collection_name(path) == expected


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("/api/v1/auth/login", True),
        ("/api/v1/auth/register", True),
        ("/api/v1/tasks", False),
    ],
)
def test_has_sensitive_info(path: str, expected: bool) -> None:
    assert has_sensitive_info(path) is expected


def test_mask_sensitive_info_does_not_change_original() -> None:
    body = {"username": "u", "password": "secret"}

    masked = mask_sensitive_info(body)

    assert masked == {"username": "u", "password": "*****"}
    assert body["password"] == "secret"


@pytest.mark.parametrize("body", [None, [1, 2], "text", {"username": "u"}])
def test_mask_sensitive_info_without_password(body: object) -> None:
    assert mask_sensitive_info(body) == body


def test_get_response_error_detail_success_untouched() -> None:
    response = Response(content=b"ok", status_code=200)

    new_response, detail = asyncio.run(get_response_error_detail(response))

    assert new_response is response
    assert detail is None


def test_get_response_error_detail_json_not_dict() -> None:
    response = Response(content=b"[1, 2]", status_code=400)
    response.body_iterator = _iterate([b"[1, 2]"])

    new_response, detail = asyncio.run(get_response_error_detail(response))

    assert new_response.status_code == 400
    assert new_response.body == b"[1, 2]"
    assert detail is None


def test_get_response_error_detail_empty_body() -> None:
    response = Response(content=b"", status_code=500)
    response.body_iterator = _iterate([])

    new_response, detail = asyncio.run(get_response_error_detail(response))

    assert new_response.status_code == 500
    assert detail is None


async def _iterate(chunks: list[bytes]):
    for chunk in chunks:
        yield chunk
