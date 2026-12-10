import logging

from sqlalchemy import select
from datetime import datetime
from typing import Any

from src.db.postgresql import PgSession
from src.db.mongo import MongoDb
from src.models.user import User as UserModel
from src.models.task import Task as TaskModel
from src.schemas.user import UserProfileOut, ActionLogOut
from src.schemas.task import TaskReadOut
from src.core.helper import to_utc
from src.core.config import settings

logger = logging.getLogger(__name__)


class UserNotFoundError(Exception):
    """The requested profile does not exist; the router answers 404."""
    pass

#"executed_at": {"$gte": since}

class UserService:
    """Builds the combined user profile.

    Profile include:
      user info
      tasks the user owns
      tasks the user created
      records of user activity as regulaar user
      records of user activity as admin 

    Args:
        pg_db: PostgreSQL session.
        mongo_db: MongoDB database.
    """
    def __init__(self, pg_db: PgSession, mongo_db: MongoDb) -> None:
            self.pg_db = pg_db
            self.mongo_db = mongo_db

    def _get_user_activities(self, username: str, since: datetime, collection_name: str) -> list[ActionLogOut]:

        logger.debug(f"Username = {username}, since={since}, collection_name = {collection_name}")
        mongo_result = self.mongo_db[collection_name].find(
            {"user_name": username, "executed_at": {"$gte": since}},
            {"_id": 0}
        )

        return [ActionLogOut.model_validate(doc) for doc in mongo_result]
    

    def get_user_profile(self, username: str, activity_since: datetime) -> UserProfileOut:
        
        logger.debug("start get_user_profile service")
        
        usr_stmt = select(UserModel).where(UserModel.username == username)
        user = self.pg_db.scalar(usr_stmt)
        if user is None:
            logger.error(f"User {username} not found")
            raise UserNotFoundError("User not found")

        # PG provide owned tasks
        tsk_owner_stmt = select(TaskModel).where(TaskModel.owner == user.id)
        owner_of_tasks = [TaskReadOut.model_validate(task) for task in self.pg_db.scalars(tsk_owner_stmt).all()]

        # PG provide created tasks
        tsk_creator_stmt = select(TaskModel).where(TaskModel.created_by == user.id)
        creator_of_tasks = [TaskReadOut.model_validate(task) for task in self.pg_db.scalars(tsk_creator_stmt).all()]

        # MONGO provide activities
        since = to_utc(activity_since)
        adm_activities = self._get_user_activities(username, since, "admin_actions_logs")
        usr_activities = self._get_user_activities(username, since, "user_actions_logs")
        
        
        return UserProfileOut(username=username, id=user.id, created_at=user.created_at, lvl=user.lvl, email=user.email, phone=user.phone, name=user.name, surname=user.surname, owner_of=owner_of_tasks, creator_of=creator_of_tasks, activity_since=activity_since, user_activities=usr_activities, admin_activities=adm_activities)