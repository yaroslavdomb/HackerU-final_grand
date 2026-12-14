from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.core.enums import UserLevel
from src.core.security import get_current_user
from src.db.postgresql import get_session
from src.models.user import User
from src.routers.task import get_task_service, task_router
from src.routers.user import get_user_service, user_router
from src.services.task import TaskService


@pytest.fixture
def db() -> Mock:
    return Mock()


@pytest.fixture
def current_user() -> User:
    return User(id=1, username="test_user", lvl=UserLevel.JUNIOR)


@pytest.fixture
def user_service() -> Mock:
    return Mock()


@pytest.fixture
def app(db: Mock, user_service: Mock) -> FastAPI:
    app = FastAPI()
    app.include_router(task_router)
    app.include_router(user_router)
    app.dependency_overrides[get_session] = lambda: db
    app.dependency_overrides[get_task_service] = lambda: TaskService(db=db, mongo_db=Mock())
    app.dependency_overrides[get_user_service] = lambda: user_service
    return app


@pytest.fixture
def anonymous_client(app: FastAPI) -> TestClient:
    return TestClient(app)


@pytest.fixture
def client(app: FastAPI, current_user: User) -> TestClient:
    app.dependency_overrides[get_current_user] = lambda: current_user
    return TestClient(app)
