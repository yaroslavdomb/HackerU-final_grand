from collections.abc import Iterator
from types import SimpleNamespace
from unittest.mock import MagicMock, patch, sentinel

import pytest

from src.core.config import settings
from src.core.enums import UserLevel
from src.db import postgresql
from src.db.postgresql import Base, PostgresManager

TEST_URL = "postgresql+psycopg://user:pass@localhost:5432/test_db"


@pytest.fixture(autouse=True)
def reset_singleton() -> Iterator[None]:
    PostgresManager._instance = None
    yield
    PostgresManager._instance = None


@pytest.fixture
def mocks() -> Iterator[SimpleNamespace]:
    admin_engine = MagicMock()
    main_engine = MagicMock()
    with (
        patch("src.db.postgresql.create_engine", side_effect=[admin_engine, main_engine]) as create_engine,
        patch("src.db.postgresql.sessionmaker") as sessionmaker,
        patch.object(Base.metadata, "create_all") as create_all,
        patch("src.core.security.hash_password", return_value="hashed") as hash_password,
    ):
        factory = sessionmaker.return_value
        yield SimpleNamespace(
            create_engine=create_engine,
            sessionmaker=sessionmaker,
            create_all=create_all,
            hash_password=hash_password,
            admin_engine=admin_engine,
            main_engine=main_engine,
            connection=admin_engine.connect.return_value.__enter__.return_value,
            admin_session=factory.return_value.__enter__.return_value,
            request_session=factory.return_value,
        )


def test_singleton_returns_same_instance_and_inits_once(mocks: SimpleNamespace) -> None:
    first = PostgresManager(url=TEST_URL)
    second = PostgresManager(url=TEST_URL)

    assert first is second
    assert mocks.create_engine.call_count == 2
    mocks.create_all.assert_called_once()


def test_create_database_when_missing(mocks: SimpleNamespace) -> None:
    mocks.connection.scalar.return_value = None

    PostgresManager(url=TEST_URL)

    admin_call = mocks.create_engine.call_args_list[0]
    assert admin_call.args[0].database == "postgres"
    assert admin_call.kwargs["isolation_level"] == "AUTOCOMMIT"
    assert admin_call.kwargs["connect_args"] == {"connect_timeout": settings.PG_CONN_TIME_SEC}
    assert mocks.connection.scalar.call_args.args[1] == {"name": "test_db"}
    mocks.connection.execute.assert_called_once()
    assert str(mocks.connection.execute.call_args.args[0]) == 'CREATE DATABASE "test_db"'
    mocks.admin_engine.dispose.assert_called_once()


def test_create_database_skipped_when_exists(mocks: SimpleNamespace) -> None:
    mocks.connection.scalar.return_value = 1

    PostgresManager(url=TEST_URL)

    mocks.connection.execute.assert_not_called()
    mocks.admin_engine.dispose.assert_called_once()


def test_main_engine_and_tables_created(mocks: SimpleNamespace) -> None:
    PostgresManager(url=TEST_URL)

    main_call = mocks.create_engine.call_args_list[1]
    assert main_call.args[0].database == "test_db"
    assert main_call.kwargs["connect_args"] == {"connect_timeout": settings.PG_CONN_TIME_SEC}
    mocks.create_all.assert_called_once_with(mocks.main_engine)
    mocks.sessionmaker.assert_called_once_with(bind=mocks.main_engine, autoflush=False, autocommit=False)


def test_create_admin_when_missing(mocks: SimpleNamespace) -> None:
    mocks.admin_session.scalar.return_value = None

    PostgresManager(url=TEST_URL)

    mocks.admin_session.add.assert_called_once()
    admin = mocks.admin_session.add.call_args.args[0]
    assert admin.username == settings.ADMIN_USERNAME
    assert admin.email == settings.ADMIN_EMAIL
    assert admin.phone == settings.ADMIN_PHONE
    assert admin.lvl == UserLevel.ADMIN
    assert admin.hashed_pass == "hashed"
    mocks.hash_password.assert_called_once_with(settings.ADMIN_PASSWORD)
    mocks.admin_session.commit.assert_called_once()


def test_create_admin_skipped_when_exists(mocks: SimpleNamespace) -> None:
    mocks.admin_session.scalar.return_value = 1

    PostgresManager(url=TEST_URL)

    mocks.admin_session.add.assert_not_called()
    mocks.admin_session.commit.assert_not_called()


def test_dispose_disposes_main_engine(mocks: SimpleNamespace) -> None:
    manager = PostgresManager(url=TEST_URL)

    manager.dispose()

    mocks.main_engine.dispose.assert_called_once()


def test_get_session_yields_and_closes(mocks: SimpleNamespace) -> None:
    manager = PostgresManager(url=TEST_URL)

    gen = manager.get_session()
    session = next(gen)

    assert session is mocks.request_session
    mocks.request_session.close.assert_not_called()
    gen.close()
    mocks.request_session.close.assert_called_once()


def test_get_session_closes_on_exception(mocks: SimpleNamespace) -> None:
    manager = PostgresManager(url=TEST_URL)

    gen = manager.get_session()
    next(gen)

    with pytest.raises(RuntimeError):
        gen.throw(RuntimeError("boom"))
    mocks.request_session.close.assert_called_once()


def test_module_get_session_uses_manager() -> None:
    with patch("src.db.postgresql.PostgresManager") as manager_cls:
        manager_cls.return_value.get_session.return_value = iter([sentinel.session])

        result = list(postgresql.get_session())

    manager_cls.assert_called_once_with(url=settings.PG_URL)
    assert result == [sentinel.session]
