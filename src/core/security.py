import logging
from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash

from src.core.config import settings
from src.core.enums import USER_PERMISSION, Permissions, UserLevel
from src.db.postgresql import PgSession
from src.models.user import User as UserModel
from src.repositories.user import UserRepository
from src.schemas.user import UserLoginOut

logger = logging.getLogger(__name__)
hasher = PasswordHash.recommended()
sec_scheme = HTTPBearer()

def hash_password(password: str) -> str:
    return hasher.hash(password)


def get_user_by_pass(username: str, password: str, db: PgSession) -> UserModel:
    logger.debug("Start get_user_by_pass")
    detected_user = UserRepository(db).get_by_username(username)

    if detected_user is None:
        # immitation of a real check, so response time for non-existed user will be equal for existing user response (timing attack protection)
        hasher.verify(password, settings.AUTH_DUMMY_HASH)
        logger.error(f"User with username='{username}' not found")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    logger.debug(f"User id = {detected_user.id}, level = {detected_user.lvl}")

    if not hasher.verify(password, detected_user.hashed_pass):
        logger.error("Wrong password")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    return detected_user


def produce_new_token (user: UserModel) -> str:
    logger.debug("Start produce_new_token")
    payload = { 
        "username": user.username, 
        "lvl": user.lvl,
        "exp": datetime.now(UTC) + timedelta(minutes=settings.AUTH_SEC_KEY_EXP_MIN),
        "iat": datetime.now(UTC)
    }
    return jwt.encode(payload, settings.AUTH_SECRET_KEY, algorithm=settings.AUTH_ALGORITHM)


def get_token(username:str, password:str, db: PgSession) -> UserLoginOut:
    logger.debug("Start get_token")
    user = get_user_by_pass (username, password, db)
    new_token = produce_new_token(user)
    
    return UserLoginOut(token=new_token)


def decode_auth_token(token: str) -> dict[str, object] :
    logger.debug("Start decode_auth_token")
    try:
        payload = jwt.decode(token, settings.AUTH_SECRET_KEY, algorithms=[settings.AUTH_ALGORITHM])
    except jwt.InvalidSignatureError as exc:
        logger.error("Invalid token!!!")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token!!!",
            headers={"WWW-Authenticate": 'Bearer error="invalid_token", error_description="Invalid token!!!"'},
        ) from exc
    except jwt.ExpiredSignatureError as exc:
        logger.warning("Token expired")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token expired",
            headers={"WWW-Authenticate": 'Bearer error="invalid_token", error_description="Token expired"'},
        ) from exc
    except jwt.PyJWTError as exc:
        logger.error ("Error while decode token: %s ", exc)
        raise HTTPException( 
            status_code=status.HTTP_401_UNAUTHORIZED, 
            detail="Error while decode token", 
            headers={"WWW-Authenticate": 'Bearer error="invalid_token", error_description="Invalid token!!!"'}
            ) from exc

    return payload


def get_current_user (request: Request, db: PgSession,
                      creds: Annotated[HTTPAuthorizationCredentials, Depends(sec_scheme)]) -> UserModel:
    logger.debug("Start get_current_user")
    token_payload = decode_auth_token(creds.credentials)
    uname = token_payload.get("username")
    if uname is None:
        logger.error("Missing username clause in token")
        raise HTTPException (status_code=status.HTTP_401_UNAUTHORIZED, 
                            detail="Invalid token payload",
                            headers={"WWW-Authenticate": "Bearer"})
        
    user = UserRepository(db).get_by_username(str(uname))

    if user is None:
        logger.error("Fake token - no such user in DB")
        raise HTTPException (status_code=status.HTTP_401_UNAUTHORIZED, 
                            detail="User not found",
                            headers={"WWW-Authenticate": "Bearer"})

    request.state.token_payload = token_payload
    return user


def ensure_user_permissions (user: UserModel, required_permissions: set[Permissions]) -> None:
    logger.debug ("Start ensure_user_permissions, user_id=%s, access_level=%s", user.id, user.lvl)
    allowed_to_user = USER_PERMISSION.get(UserLevel(user.lvl), set())
    if not required_permissions.issubset(allowed_to_user):
        logger.error("User has no enough permissions!")
        logger.debug(f"Allowed: {allowed_to_user}\nNeeded:{required_permissions}")
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden(has no enough permissions)")


def verify_origin(request: Request, allowed_origins: list[str]) -> None:
    logger.debug(f"Origin_allowed: {allowed_origins}")
    origin = request.headers.get("origin")
    logger.debug(f"Origin = {origin}")
    if origin is not None and origin not in allowed_origins:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Origin not allowed")


def require_allowed_origin(request: Request) -> None:
    verify_origin(request, settings.CORS_ORIGINS)