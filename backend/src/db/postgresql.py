from collections.abc import Generator
from typing import Annotated, Self

from fastapi import Depends
from sqlalchemy import create_engine, make_url, select, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from src.core.config import settings
from src.core.enums import UserLevel


class Base(DeclarativeBase):
    """Declarative base of all SQLAlchemy models. """


class PostgresManager:
    """Creates PostgreSQL sessions.

    Singleton: every call returns the same object, the url of repeated calls is
    ignored. The first call is made on application startup (see lifespan in
    main.py). It creates the database, the tables and the default admin if they
    do not exist; any error stops server startup.
    get_session() yields one session per request and closes it after.
    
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
        self._session_factory = sessionmaker(bind=self._engine, autoflush=False, autocommit=False)
        self._create_admin()
        self._is_already_created = True

    def _create_database(self) -> None:
        engine = create_engine( self._url.set(database="postgres"),
            isolation_level="AUTOCOMMIT", connect_args=self._connect_args)
        with engine.connect() as connection:
            exists = connection.scalar(
                text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": self._url.database})
            if not exists:
                connection.execute(text(f'CREATE DATABASE "{self._url.database}"'))
        engine.dispose()

    def _create_tables(self) -> None:
        # registers the models in Base.metadata before create_all
        from src.models import task, user  # noqa: F401

        Base.metadata.create_all(self._engine)

    def _create_admin(self) -> None:
        from src.core.security import hash_password
        from src.models.user import User

        with self._session_factory() as session:
            if session.scalar(select(User.id).where(User.username == settings.ADMIN_USERNAME)) is None:
                session.add(User(
                    username=settings.ADMIN_USERNAME,
                    name="Admin",
                    surname="Admin",
                    phone=settings.ADMIN_PHONE,
                    email=settings.ADMIN_EMAIL,
                    lvl=UserLevel.ADMIN,
                    hashed_pass=hash_password(settings.ADMIN_PASSWORD),
                ))
                session.commit()

    def dispose(self) -> None:
        self._engine.dispose()

    def get_session(self) -> Generator[Session]:
        session = self._session_factory()
        try:
            yield session
        finally:
            session.close()


def get_session() -> Generator[Session]:
    yield from PostgresManager(url=settings.PG_URL).get_session()


PgSession = Annotated[Session, Depends(get_session)]