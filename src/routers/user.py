import logging
from fastapi import APIRouter, status, HTTPException
from sqlalchemy import select

from src.schemas.user import UserLoginIn, UserLoginOut, UserProfileOut
from src.db.postgresql import DbSession
from src.models.user import User as UserModel 
from src.core.security import get_token

logger = logging.getLogger(__name__)
user_router = APIRouter(prefix="/api/v1/users", tags=["users"])


@user_router.post("/login", response_model=UserLoginOut, status_code=status.HTTP_200_OK)
def user_login (data:UserLoginIn, db: DbSession) -> UserLoginOut:
    logger.info("start user_login")
    return get_token(data.username, data.password, db)


@user_router.get("/{username}/profile", response_model=UserProfileOut, status_code=status.HTTP_200_OK)
def get_user_profile (username: str, db: DbSession) -> UserProfileOut:
    logger.info("start get_user_profile")
    stmt = select(UserModel).where(UserModel.username == username)
    user = db.scalar(stmt)
    if user is None:
        logger.warning("User with username=%s not found", username)
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    return UserProfileOut.model_validate(user)