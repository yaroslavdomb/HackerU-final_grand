import logging

from sqlalchemy import select

from src.db.postgresql import DbSession
from src.models.user import User as UserModel
from src.schemas.user import UserProfileOut

logger = logging.getLogger(__name__)


class UserNotFoundError(Exception):
    pass


class UserService:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def get_user_profile(self, username: str) -> UserProfileOut:
        logger.debug("start get_user_profile service")
        stmt = select(UserModel).where(UserModel.username == username)
        user = self.db.scalar(stmt)
        if user is None:
            logger.warning("User with username=%s not found", username)
            raise UserNotFoundError("User not found")

        return UserProfileOut.model_validate(user)