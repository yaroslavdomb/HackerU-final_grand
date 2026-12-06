import logging

from fastapi import APIRouter, Depends, HTTPException, status

from src.db.postgresql import PgSession
from src.schemas.user import UserLoginIn, UserLoginOut, UserRegistrationIn
from src.services.auth import AuthService, UserAlreadyExistsError

logger = logging.getLogger(__name__)
auth_router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def get_auth_service(db: PgSession) -> AuthService:
    return AuthService(db=db)


@auth_router.post("/register", status_code=status.HTTP_201_CREATED)
def new_user_registration(data: UserRegistrationIn, service: AuthService = Depends(get_auth_service)
) -> dict[str, str]:
    logger.debug("Start new_user_registration router")

    try:
        return service.register_user(data)
    except UserAlreadyExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@auth_router.post("/login", response_model=UserLoginOut)
def user_login(data: UserLoginIn, service: AuthService = Depends(get_auth_service)) -> UserLoginOut:
    
    logger.info("start user_login router")
    
    return service.login_user(data)