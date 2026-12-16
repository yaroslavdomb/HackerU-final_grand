import logging
from typing import Any

from fastapi import HTTPException, status
from pymongo.errors import PyMongoError
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import SQLAlchemyError

from src.core.enums import Permissions, UserLevel
from src.core.security import ensure_user_permissions
from src.db.mongo import MongoDb
from src.db.postgresql import PgSession
from src.models.user import User as UserModel
from src.schemas.user import UserLevelUpdateIn, UserLevelUpdateOut

logger = logging.getLogger(__name__)


class HealthCheckError(Exception):
    """A database health check failed; the router answers 503."""
    pass


class UserNotFoundError(Exception):
    """The user whose role is being changed does not exist; the router answers 404."""
    pass


class UserLevelUpdateError(Exception):
    """Saving the new role failed in the database; the router answers 500."""
    pass


class AdminService:
    """Administrative operations.

    Checks the connection to MongoDB and PostgreSQL (requires HEALTH_CHECK)
    and changes the role of a user (requires ROLE_CHANGE).

    Args:
        pg_db: PostgreSQL session.
        mongo_db: MongoDB database.
    """
    def __init__(self, pg_db: PgSession, mongo_db: MongoDb) -> None:
        self.pg_db = pg_db
        self.mongo_db = mongo_db


    def check_mongo_health(self, current_user) -> dict[str, Any]:
        
        logger.debug("Start check_mongo_health service")

        need_perm = {Permissions.HEALTH_CHECK}
        ensure_user_permissions(current_user, need_perm)
        
        try:
            self.mongo_db.command("ping")
            collections = self.mongo_db.list_collection_names()
        except PyMongoError as exc:
            logger.error(f"PyMongoError: {exc}")
            raise HealthCheckError(f"MongoDB connection failed: {exc}") from exc

        return {"status": "ok", "database": self.mongo_db.name, "collections": collections}


    def check_postgres_health(self, current_user) -> dict[str, Any]:
        
        logger.debug("Start check_postgres_health service")

        need_perm = {Permissions.HEALTH_CHECK}
        ensure_user_permissions(current_user, need_perm)
        
        try:
            self.pg_db.execute(text("SELECT 1"))
            inspector = inspect(self.pg_db.bind)
            tables = inspector.get_table_names() if inspector else []
            database = self.pg_db.bind.engine.url.database if self.pg_db.bind else None
            
        except SQLAlchemyError as exc:
            logger.error(f"SQLAlchemyError: {exc}")
            raise HealthCheckError(f"PostgreSQL connection failed: {exc}") from exc
        
        return {"status": "ok", "database": database, "tables": tables}


    def update_user_level(self, user_name: str, data: UserLevelUpdateIn, current_user: UserModel) -> UserLevelUpdateOut:
        
        logger.debug("Start update_user_level service")

        need_perm = {Permissions.ROLE_CHANGE}
        ensure_user_permissions(current_user, need_perm)

        if data.lvl == UserLevel.ADMIN:
            logger.error("Role Admin cannot be assigned")
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden(role Admin cannot be assigned)")

        if user_name == current_user.username:
            logger.error("Admin cannot change own role")
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden(cannot change own role)")

        user = self.pg_db.scalar(select(UserModel).where(UserModel.username == user_name))
        if user is None:
            logger.error("User not found")
            raise UserNotFoundError("User not found")

        if user.lvl == data.lvl:
            logger.debug("User already has this role")
            return UserLevelUpdateOut(username=user_name, new_lvl=data.lvl, old_lvl=user.lvl)

        previous_lvl = user.lvl
        user.lvl = data.lvl
        try:
            self.pg_db.commit()
        except SQLAlchemyError as exc:
            logger.error(f"Failed to update user level: {exc}")
            self.pg_db.rollback()
            raise UserLevelUpdateError("Failed to update user level") from exc

        return UserLevelUpdateOut(username=user_name, new_lvl=data.lvl, old_lvl=previous_lvl)