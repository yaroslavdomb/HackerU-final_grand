from types import SimpleNamespace

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from src.core.config import settings
from src.middleware.rate_limit import ErrorRateLimitMiddleware

LIMIT = 3
BLOCK_SEC = 60


class FakeClock:
    """Replaces time.monotonic so the test controls the time."""

    def __init__(self) -> None:
        self.now = 1000.0

    def monotonic(self) -> float:
        return self.now


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> FakeClock:
    clock = FakeClock()
    monkeypatch.setattr("src.middleware.rate_limit.time", clock)
    monkeypatch.setattr(settings, "ACCESS_FAILED_ATTEMPTS_LIMIT", LIMIT)
    monkeypatch.setattr(settings, "ACCESS_BLOCK_DURATION_SECONDS", BLOCK_SEC)
    return clock


@pytest.fixture
def calls() -> list[str]:
    return []


@pytest.fixture
def client(clock: FakeClock, calls: list[str]) -> TestClient:
    app = FastAPI()
    app.add_middleware(ErrorRateLimitMiddleware)

    @app.get("/ok")
    def ok() -> dict[str, str]:
        calls.append("ok")
        return {"status": "ok"}

    @app.get("/fail")
    def fail() -> None:
        calls.append("fail")
        raise HTTPException(status_code=404, detail="Not found")

    return TestClient(app)


def make_errors(client: TestClient, count: int, ip: str | None = None) -> None:
    headers = {"X-Forwarded-For": ip} if ip else {}
    for _ in range(count):
        assert client.get("/fail", headers=headers).status_code == 404


def test_success_responses_never_block(client: TestClient) -> None:
    for _ in range(LIMIT * 3):
        assert client.get("/ok").status_code == 200


def test_errors_below_limit_not_blocked(client: TestClient) -> None:
    make_errors(client, LIMIT - 1)

    assert client.get("/ok").status_code == 200


def test_block_after_limit(client: TestClient, calls: list[str]) -> None:
    make_errors(client, LIMIT)
    calls.clear()

    response = client.get("/ok")

    assert response.status_code == 429
    assert response.json() == {"detail": "You are still blocked, try again later."}
    assert response.headers["Retry-After"] == str(BLOCK_SEC)
    assert calls == []  # the request did not reach the application


def test_retry_after_decreases(client: TestClient, clock: FakeClock) -> None:
    make_errors(client, LIMIT)
    clock.now += 20

    response = client.get("/ok")

    assert response.status_code == 429
    assert response.headers["Retry-After"] == str(BLOCK_SEC - 20)


def test_block_expires(client: TestClient, clock: FakeClock) -> None:
    make_errors(client, LIMIT)
    clock.now += BLOCK_SEC

    assert client.get("/ok").status_code == 200


def test_counter_reset_after_block(client: TestClient, clock: FakeClock) -> None:
    make_errors(client, LIMIT)
    clock.now += BLOCK_SEC

    # after the block the IP starts from zero errors
    make_errors(client, LIMIT - 1)

    assert client.get("/ok").status_code == 200


def test_old_errors_out_of_window_not_counted(client: TestClient, clock: FakeClock) -> None:
    make_errors(client, LIMIT - 1)
    clock.now += BLOCK_SEC + 1
    make_errors(client, 1)

    assert client.get("/ok").status_code == 200


def test_ips_counted_separately(client: TestClient) -> None:
    make_errors(client, LIMIT, ip="1.1.1.1")

    assert client.get("/ok", headers={"X-Forwarded-For": "1.1.1.1"}).status_code == 429
    assert client.get("/ok", headers={"X-Forwarded-For": "2.2.2.2"}).status_code == 200


def test_first_forwarded_ip_used(client: TestClient) -> None:
    make_errors(client, LIMIT, ip="1.1.1.1, 9.9.9.9")

    assert client.get("/ok", headers={"X-Forwarded-For": "1.1.1.1"}).status_code == 429
    assert client.get("/ok", headers={"X-Forwarded-For": "9.9.9.9"}).status_code == 200


@pytest.mark.parametrize(
    ("headers", "client_addr", "expected"),
    [
        ({"x-forwarded-for": " 1.1.1.1 , 2.2.2.2"}, SimpleNamespace(host="3.3.3.3"), "1.1.1.1"),
        ({}, SimpleNamespace(host="3.3.3.3"), "3.3.3.3"),
        ({}, None, "unknown"),
    ],
)
def test_get_client_ip(headers: dict[str, str], client_addr: SimpleNamespace | None, expected: str) -> None:
    middleware = ErrorRateLimitMiddleware(FastAPI())
    request = SimpleNamespace(headers=headers, client=client_addr)

    assert middleware._get_client_ip(request) == expected
