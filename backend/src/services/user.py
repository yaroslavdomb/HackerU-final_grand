import logging
from datetime import datetime

from src.core.helper import to_utc
from src.db.mongo import MongoDb
from src.db.postgresql import PgSession
from src.repositories.action_log import ActionLogRepository
from src.repositories.task import TaskRepository
from src.repositories.user import UserRepository
from src.schemas.task import TaskReadOut
from src.schemas.user import ActionLogOut, UserProfileOut, UserShortInfoOut

logger = logging.getLogger(__name__)


class UserNotFoundError(Exception):
    """The requested profile does not exist; the router answers 404."""

#"executed_at": {"$gte": since}

class UserService:
    """Lists the users and builds the combined user profile.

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
            self.users = UserRepository(pg_db)
            self.tasks = TaskRepository(pg_db)
            self.action_logs = ActionLogRepository(mongo_db)


    def get_users(self) -> list[UserShortInfoOut]:

        logger.debug("start get_users service")

        return [UserShortInfoOut.model_validate(user) for user in self.users.get_all()]


    def get_user_profile(self, username: str, activity_since: datetime) -> UserProfileOut:

        logger.debug("start get_user_profile service")

        user = self.users.get_by_username(username)
        if user is None:
            logger.error(f"User {username} not found")
            raise UserNotFoundError("User not found")

        # PG provide owned tasks
        owner_of_tasks = [TaskReadOut.model_validate(task) for task in self.tasks.list_by_owner(user.id)]

        # PG provide created tasks
        creator_of_tasks = [TaskReadOut.model_validate(task) for task in self.tasks.list_by_creator(user.id)]

        # MONGO provide activities
        since = to_utc(activity_since)
        logger.debug(f"Username = {username}, since={since}")
        adm_activities = [ActionLogOut.model_validate(doc) for doc in self.action_logs.find_admin_actions(username, since)]
        usr_activities = [ActionLogOut.model_validate(doc) for doc in self.action_logs.find_user_actions(username, since)]
        
        
        return UserProfileOut(username=username, id=user.id, created_at=user.created_at, lvl=user.lvl, email=user.email, phone=user.phone, name=user.name, surname=user.surname, owner_of=owner_of_tasks, creator_of=creator_of_tasks, activity_since=activity_since, user_activities=usr_activities, admin_activities=adm_activities)