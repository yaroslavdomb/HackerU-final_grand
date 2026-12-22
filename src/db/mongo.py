from typing import Annotated

from fastapi import Depends
from pymongo import MongoClient
from pymongo.database import Database

from src.core.config import settings


class MongoManager:
    """Holds the single MongoDB client of the application.

    The client is created lazily on the first call to connect() or
    get_database() and reused after; 
    close() is called on application shutdown (see lifespan in main.py).

    Args:
        url:        MongoDB connection URL.
        db_name:    Name of the database returned by get_database().
        timeout_ms: Server selection timeout, ms.
    """

    def __init__(self, url: str, db_name: str, timeout_ms: int) -> None:
        self._url = url
        self._db_name = db_name
        self._timeout_ms = timeout_ms
        self._client: MongoClient[dict[str, object]] | None = None

    def connect(self) -> MongoClient[dict[str, object]]:
        if self._client is None:
            self._client = MongoClient(self._url, serverSelectionTimeoutMS=self._timeout_ms)
        return self._client

    def close(self) -> None:
        if self._client is not None:
            self._client.close()
            self._client = None

    def get_database(self) -> Database[dict[str, object]]:
        return self.connect()[self._db_name]


mongo_manager = MongoManager(
    url=settings.MONGO_URL,
    db_name=settings.MONGO_DB_NAME,
    timeout_ms=settings.MONGO_SELECT_TIME_MS,
)


def get_mongo_db() -> Database[dict[str, object]]:
    return mongo_manager.get_database()


MongoDb = Annotated[Database[dict[str, object]], Depends(get_mongo_db)]