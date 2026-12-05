import logging

from fastapi import APIRouter, Depends, HTTPException, status

from src.db.postgresql import DbSession
from src.schemas.user import UserProfileOut
from src.services.user import UserNotFoundError, UserService

logger = logging.getLogger(__name__)
user_router = APIRouter(prefix="/api/v1/users", tags=["users"])


def get_user_service(db: DbSession) -> UserService:
    return UserService(db=db)


@user_router.get("/{username}/profile", response_model=UserProfileOut)
def get_user_profile( username: str, service: UserService = Depends(get_user_service)) -> UserProfileOut:
    
    logger.debug("start get_user_profile router")
    
    try:
        return service.get_user_profile(username)
    except UserNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc