from collections.abc import Generator
from typing import Annotated

from fastapi import Depends
from pymongo import MongoClient
from pymongo.database import Database

from src.core.config import settings

client = MongoClient(settings.MONGO_URL, serverSelectionTimeoutMS=settings.MONGO_SELECT_TIME_MS)


def get_mongo_db() -> Generator[Database, None, None]:
    yield client[settings.MONGO_DB_NAME]


MongoDb = Annotated[Database, Depends(get_mongo_db)]