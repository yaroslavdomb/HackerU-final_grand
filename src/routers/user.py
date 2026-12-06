import logging
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status

from src.db.postgresql import PgSession
from src.db.mongo import MongoDb
from src.schemas.user import UserProfileOut
from src.services.user import UserNotFoundError, UserService

logger = logging.getLogger(__name__)
user_router = APIRouter(prefix="/api/v1/users", tags=["users"])


def get_user_service(pg_db: PgSession, mongo_db: MongoDb) -> UserService:
    return UserService(pg_db=pg_db, mongo_db=mongo_db)


@user_router.get("/{username}/profile", response_model=UserProfileOut)
def get_user_profile(username: str, activity_since: datetime, service: UserService = Depends(get_user_service)) -> UserProfileOut:
    
    logger.debug("start get_user_profile router")
    
    try:
        return service.get_user_profile(username, activity_since)
    except UserNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc