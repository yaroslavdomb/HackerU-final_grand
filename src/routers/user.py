import logging
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status

from src.db.postgresql import PgSession
from src.db.mongo import MongoDb
from src.schemas.user import UserProfileOut
from src.services.user import UserNotFoundError, UserService
from src.models.user import User as UserModel
from src.core.security import ensure_user_permissions, get_current_user
from src.core.enums import Permissions


logger = logging.getLogger(__name__)
user_router = APIRouter(prefix="/api/v1/users", tags=["users"])


def get_user_service(pg_db: PgSession, mongo_db: MongoDb) -> UserService:
    return UserService(pg_db=pg_db, mongo_db=mongo_db)


@user_router.get("/{username}/profile", response_model=UserProfileOut)
def get_user_profile(username: str, activity_since: datetime, service: UserService = Depends(get_user_service), current_user: UserModel = Depends(get_current_user),) -> UserProfileOut:
    
    logger.debug("start get_user_profile router")

    needed_permissions = {Permissions.PROFILE_VIEW}
    ensure_user_permissions(current_user, needed_permissions)
    
    try:
        return service.get_user_profile(username, activity_since)
    except UserNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc