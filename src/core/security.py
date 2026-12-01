import logging
from pwdlib import PasswordHash
from fastapi import HTTPException
from datetime import datetime, timedelta, timezone
import jwt
from starlette.status import *

from src.models.user import User as UserModel
from src.schemas.user import UserLoginOut
from src.db.postgresql import DbSession
from src.core.config import settings 

logger = logging.getLogger(__name__)
hasher = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return hasher.hash(password)

def get_user_by_pass(username: str, password: str, db: DbSession) -> UserModel:
    detected_user = db.query(UserModel).filter(UserModel.username == username).first()
    
    if detected_user is None:
        logger.error("User not found")
        raise HTTPException(status_code=HTTP_404_NOT_FOUND, detail="User not found")

    if not hasher.verify(password, detected_user.hashed_pass):
        logger.error("Wrong password")
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail="Wrong password")

    return detected_user
        
def produce_new_token (user: UserModel) -> str:
    logger.info("Start produce_new_token")
    payload = { 
        "username": user.username, 
        "lvl": user.lvl,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=settings.AUTH_SEC_KEY_EXP_MIN),
        "iat": datetime.now(timezone.utc)
    }
    return jwt.encode(payload, settings.AUTH_SECRET_KEY, algorithm=settings.AUTH_ALGORITHM)

def get_token(username:str, password:str, db: DbSession) -> UserLoginOut:
    logger.info("Start get_token")
    user = get_user_by_pass (username, password, db)
    new_token = produce_new_token(user)
    
    return UserLoginOut(token=new_token)