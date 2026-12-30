import logging
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from src.core.enums import Permissions
from src.core.security import ensure_user_permissions, get_current_user
from src.db.mongo import MongoDb
from src.db.postgresql import PgSession
from src.models.user import User as UserModel
from src.schemas.user import UserLevelOut, UserProfileOut
from src.services.user import UserNotFoundError, UserService

logger = logging.getLogger(__name__)
user_router = APIRouter(prefix="/api/v1/users", tags=["users"])


def get_user_service(pg_db: PgSession, mongo_db: MongoDb) -> UserService:
    return UserService(pg_db=pg_db, mongo_db=mongo_db)


@user_router.get("", response_model=list[UserLevelOut])
def get_users(service: Annotated[UserService, Depends(get_user_service)], current_user: Annotated[UserModel, Depends(get_current_user)]) -> list[UserLevelOut]:

    logger.debug("start get_users router")

    # the list is needed to choose the owner of a new task; Admin has this permission too
    needed_permissions = {Permissions.TASK_CREATE}
    ensure_user_permissions(current_user, needed_permissions)

    return service.get_users()


@user_router.get("/{username}/profile", response_model=UserProfileOut)
def get_user_profile(username: str, activity_since: datetime, service: Annotated[UserService, Depends(get_user_service)], current_user: Annotated[UserModel, Depends(get_current_user)],) -> UserProfileOut:
    
    logger.debug("start get_user_profile router")

    needed_permissions = {Permissions.PROFILE_VIEW}
    ensure_user_permissions(current_user, needed_permissions)
    
    try:
        return service.get_user_profile(username, activity_since)
    except UserNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc