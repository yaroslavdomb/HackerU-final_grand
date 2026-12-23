from datetime import datetime

from pymongo.database import Database

USER_LOGS_COLLECTION_NAME = "user_actions_logs"
ADMIN_LOGS_COLLECTION_NAME = "admin_actions_logs"


class ActionLogRepository:
    """Reads the audit records written by ActionsLogMiddleware to MongoDB.

    Records are returned without the MongoDB `_id` field.

    Args:
        mongo_db: MongoDB database.
    """
    def __init__(self, mongo_db: Database[dict[str, object]]) -> None:
        self.mongo_db = mongo_db

    def find_user_actions(self, username: str, since: datetime) -> list[dict[str, object]]:
        return self._find_by_user(USER_LOGS_COLLECTION_NAME, username, since)

    def find_admin_actions(self, username: str, since: datetime) -> list[dict[str, object]]:
        return self._find_by_user(ADMIN_LOGS_COLLECTION_NAME, username, since)

    def find_task_changes(self, task_id: int) -> list[dict[str, object]]:
        """PATCH records of the task, oldest first."""
        records = self.mongo_db[USER_LOGS_COLLECTION_NAME].find(
            {"method": "PATCH", "path": f"/api/v1/tasks/{task_id}"},
            {"_id": 0},
        ).sort("executed_at", 1)
        return list(records)

    def _find_by_user(self, collection_name: str, username: str, since: datetime) -> list[dict[str, object]]:
        records = self.mongo_db[collection_name].find(
            {"user_name": username, "executed_at": {"$gte": since}},
            {"_id": 0},
        )
        return list(records)
