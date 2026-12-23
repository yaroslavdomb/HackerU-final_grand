from datetime import UTC, date, datetime, timedelta
from typing import Any

from bson import ObjectId
from pymongo.database import Database

CHECKUP_COLLECTION_NAME = "tests_actions_log"


class CheckupRepository:
    """Stores and reads the results of the project checkups in MongoDB.

    PyMongo errors are not caught here; the services turn them into their own errors.

    Args:
        mongo_db: MongoDB database.
    """
    def __init__(self, mongo_db: Database[dict[str, object]]) -> None:
        self.mongo_db = mongo_db

    def insert(self, record: dict[str, Any]) -> Any:
        """Saves a copy of the record and returns the id of the new document."""
        return self.mongo_db[CHECKUP_COLLECTION_NAME].insert_one(dict(record)).inserted_id

    def find_by_id(self, checkup_id: str) -> dict[str, Any] | None:
        """Returns None when the id is not a valid ObjectId or is not found."""
        if not ObjectId.is_valid(checkup_id):
            return None
        return self.mongo_db[CHECKUP_COLLECTION_NAME].find_one({"_id": ObjectId(checkup_id)})

    def find_by_period(self, date_from: date | None, date_to: date | None) -> list[dict[str, Any]]:
        """Checkups executed from date_from to date_to inclusive, oldest first;
        a missing date means no limit on that side."""
        period: dict[str, datetime] = {}
        if date_from is not None:
            period["$gte"] = datetime.combine(date_from, datetime.min.time(), tzinfo=UTC)
        if date_to is not None:
            period["$lt"] = datetime.combine(date_to + timedelta(days=1), datetime.min.time(), tzinfo=UTC)
        query = {"executed_at": period} if period else {}

        return list(self.mongo_db[CHECKUP_COLLECTION_NAME].find(query).sort("executed_at", 1))
