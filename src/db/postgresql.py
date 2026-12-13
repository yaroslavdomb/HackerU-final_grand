from collections.abc import Generator
from typing import Annotated, Self

from fastapi import Depends
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from src.core.config import settings


class Base(DeclarativeBase):
    """Declarative base of all SQLAlchemy models.

    Its metadata describes every table and is used by Alembic to generate
    migrations.
    """
    pass


class PostgresManager:
    """Creates PostgreSQL sessions for request handlers.

    Singleton: every call returns the same object, the url of repeated calls is
    ignored. The first call is made on application startup (see lifespan in
    main.py). It creates the database and the tables if they do not exist; any
    error stops the startup.
    get_session() yields one session per request and closes it afterwards.
    Sessions do not autoflush; services commit and roll back explicitly.

    Args:
        url: PostgreSQL connection URL.
    """

    _instance: Self | None = None
    _is_already_created = False

    def __new__(cls, url: str) -> Self:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, url: str) -> None:
        if self._is_already_created:
            return
        self._url = make_url(url)
        self._connect_args = {"connect_timeout": settings.PG_CONN_TIME_SEC}
        self._create_database()
        self._engine = create_engine(self._url, connect_args=self._connect_args)
        self._create_tables()
        self._session_factory = sessionmaker(
            bind=self._engine,
            autoflush=False,
            autocommit=False,
        )
        self._is_already_created = True

    def _create_database(self) -> None:
        # PostgreSQL has no CREATE DATABASE IF NOT EXISTS and can not run it in a transaction
        engine = create_engine(
            self._url.set(database="postgres"),
            isolation_level="AUTOCOMMIT",
            connect_args=self._connect_args,
        )
        with engine.connect() as connection:
            exists = connection.scalar(
                text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": self._url.database}
            )
            if not exists:
                connection.execute(text(f'CREATE DATABASE "{self._url.database}"'))
        engine.dispose()

    def _create_tables(self) -> None:
        # models import Base from this module, so a top-level import would be circular
        from src.models import task, user  # noqa: F401

        Base.metadata.create_all(self._engine)

    def dispose(self) -> None:
        self._engine.dispose()

    def get_session(self) -> Generator[Session, None, None]:
        session = self._session_factory()
        try:
            yield session
        finally:
            session.close()


def get_session() -> Generator[Session, None, None]:
    yield from PostgresManager(url=settings.PG_URL).get_session()


PgSession = Annotated[Session, Depends(get_session)]