from collections.abc import Generator
from typing import Annotated

from fastapi import Depends
from sqlalchemy import Engine, create_engine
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

    The engine and session factory are created lazily on the first request.
    get_session() yields one session per request and closes it afterwards.
    Sessions do not autoflush; services commit and roll back explicitly.

    Args:
        url: PostgreSQL connection URL.
    """

    def __init__(self, url: str) -> None:
        self._url = url
        self._engine: Engine | None = None
        self._session_factory: sessionmaker[Session] | None = None

    def _get_session_factory(self) -> sessionmaker[Session]:
        if self._session_factory is None:
            self._engine = create_engine(self._url)
            self._session_factory = sessionmaker(
                bind=self._engine,
                autoflush=False,
                autocommit=False,
            )
        return self._session_factory

    def dispose(self) -> None:
        if self._engine is not None:
            self._engine.dispose()
            self._engine = None
            self._session_factory = None

    def get_session(self) -> Generator[Session, None, None]:
        
        session_fac = self._get_session_factory()
        session = session_fac()
        try:
            yield session
        finally:
            session.close()


pg_manager = PostgresManager(url=settings.POSTGRE_URL)


def get_session() -> Generator[Session, None, None]:
    yield from pg_manager.get_session()


PgSession = Annotated[Session, Depends(get_session)]