from datetime import UTC, datetime
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from src.core.enums import USER_PERMISSION, UserLevel
from src.models.user import User
from src.schemas.user import UserProfileOut, UserShortInfoOut
from src.services.user import UserNotFoundError

USERS_URL = "/api/v1/users"
PROFILE_URL = "/api/v1/users/test_user/profile"
ACTIVITY_SINCE = datetime(2026, 12, 1, tzinfo=UTC)
PARAMS = {"activity_since": ACTIVITY_SINCE.isoformat()}


def test_get_user_profile_without_token(anonymous_client: TestClient, user_service: Mock) -> None:
    response = anonymous_client.get(PROFILE_URL, params=PARAMS)

    assert response.status_code == 401
    user_service.get_user_profile.assert_not_called()


def test_get_user_profile_forbidden(
    client: TestClient, user_service: Mock, current_user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    # every role has PROFILE_VIEW, so it is removed for this test only
    current_user.lvl = UserLevel.JUNIOR
    monkeypatch.setitem(USER_PERMISSION, UserLevel.JUNIOR, set())
    response = client.get(PROFILE_URL, params=PARAMS)

    assert response.status_code == 403
    user_service.get_user_profile.assert_not_called()


def test_get_user_profile(client: TestClient, user_service: Mock) -> None:
    user_service.get_user_profile.return_value = UserProfileOut(
        id=1,
        username="test_user",
        name="Test",
        surname="User",
        phone="+972501234567",
        email="test_user@example.com",
        created_at=ACTIVITY_SINCE,
        lvl=UserLevel.JUNIOR,
        owner_of=[],
        creator_of=[],
        activity_since=ACTIVITY_SINCE,
        user_activities=[],
        admin_activities=[],
    )
    response = client.get(PROFILE_URL, params=PARAMS)

    assert response.status_code == 200
    assert response.json()["username"] == "test_user"
    user_service.get_user_profile.assert_called_once_with("test_user", ACTIVITY_SINCE)


def test_get_user_profile_not_found(client: TestClient, user_service: Mock) -> None:
    user_service.get_user_profile.side_effect = UserNotFoundError("User not found")
    response = client.get(PROFILE_URL, params=PARAMS)

    assert response.status_code == 404
    assert response.json() == {"detail": "User not found"}


def test_get_user_profile_without_activity_since(client: TestClient, user_service: Mock) -> None:
    response = client.get(PROFILE_URL)

    assert response.status_code == 422
    user_service.get_user_profile.assert_not_called()


def test_get_users_without_token(anonymous_client: TestClient, user_service: Mock) -> None:
    response = anonymous_client.get(USERS_URL)

    assert response.status_code == 401
    user_service.get_users.assert_not_called()


def test_get_users_forbidden(
    client: TestClient, user_service: Mock, current_user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    # every role has PROFILE_VIEW, so it is removed for this test only
    current_user.lvl = UserLevel.JUNIOR
    monkeypatch.setitem(USER_PERMISSION, UserLevel.JUNIOR, set())
    response = client.get(USERS_URL)

    assert response.status_code == 403
    user_service.get_users.assert_not_called()


@pytest.mark.parametrize("lvl", list(UserLevel))
def test_get_users(client: TestClient, user_service: Mock, current_user: User, lvl: UserLevel) -> None:
    # the list is available to every role
    current_user.lvl = lvl
    user_service.get_users.return_value = [
        UserShortInfoOut(id=2, username="alice", lvl=UserLevel.SENIOR),
        UserShortInfoOut(id=1, username="bob", lvl=UserLevel.JUNIOR),
    ]
    response = client.get(USERS_URL)

    assert response.status_code == 200
    assert response.json() == [
        {"id": 2, "username": "alice", "lvl": "Senior"},
        {"id": 1, "username": "bob", "lvl": "Junior"},
    ]
