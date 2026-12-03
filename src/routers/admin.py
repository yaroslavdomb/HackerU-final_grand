import logging
from fastapi import APIRouter, HTTPException, status, Depends
from pymongo.errors import PyMongoError
from sqlalchemy import inspect, text, select
from sqlalchemy.exc import SQLAlchemyError

from src.db.postgresql import DbSession
from src.db.mongo import MongoDb, client
from src.schemas.user import UserLevelUpdateIn, UserLevelUpdateOut
from src.core.security import get_current_user, ensure_user_permissions
from src.models.user import User as UserModel
from src.core.enums import Permissions


logger = logging.getLogger(__name__)
admin_router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


@admin_router.get("/health/mongo")
def check_mongo_connection(db: MongoDb):
    try:
        client.admin.command("ping")
        db.command("ping")
        return {
            "status": "ok",
            "database": db.name,
            "collections": db.list_collection_names(),
        }
    except PyMongoError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=f"MongoDB connection failed: {exc}") from exc


@admin_router.get("/health/postgres")
def check_postgres_connection(db: DbSession):
    try:
        db.execute(text("SELECT 1"))
        inspector = inspect(db.bind)
        tables = inspector.get_table_names() if inspector else []
        return {"status": "ok", "database": db.bind.engine.url.database if db.bind else None, "tables": tables}
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=f"PostgreSQL connection failed: {exc}") from exc

@admin_router.patch("/level/{user_name}",status_code=status.HTTP_200_OK)
def update_user_level (user_name: str, db: DbSession, data: UserLevelUpdateIn,
    current_user: UserModel = Depends(get_current_user)) -> UserLevelUpdateOut:

    need_perm = {Permissions.ROLE_CHANGE}
    ensure_user_permissions(current_user, need_perm)

    user = db.scalar(select(UserModel).where(UserModel.username == user_name))
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    previous_lvl = user.lvl
    user.lvl = data.lvl
    try:
        db.commit()
    except SQLAlchemyError as exc:
        logger.error(f"Failed to update user level: {exc}") 
        db.rollback()
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to update user level") 

    return UserLevelUpdateOut(username=user_name, new_lvl=data.lvl, old_lvl=previous_lvl)