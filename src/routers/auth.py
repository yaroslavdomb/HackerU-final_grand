import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from user_agents import parse

from src.db.postgresql import PgSession
from src.schemas.user import UserLoginIn, UserLoginOut, UserRegistrationIn
from src.services.auth import AuthService, UserAlreadyExistsError

logger = logging.getLogger(__name__)
auth_router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def get_auth_service(db: PgSession) -> AuthService:
    return AuthService(db=db)


def extract_and_store_client_metadata(request: Request) -> None:
    user_agent_data = request.headers.get("user-agent", "")
    parsed_user_agent = parse(user_agent_data)    
    request.state.client_meta = {
        "ip": request.client.host if request.client else None,
        "user_agent": user_agent_data,
        "os": f"{parsed_user_agent.os.family} {parsed_user_agent.os.version_string}".strip(),
        "browser": f"{parsed_user_agent.browser.family} {parsed_user_agent.browser.version_string}".strip(),
    }


@auth_router.post("/register", status_code=status.HTTP_201_CREATED, dependencies=[Depends(extract_and_store_client_metadata)])
def new_user_registration(data: UserRegistrationIn, service: Annotated[AuthService, Depends(get_auth_service)]
) -> dict[str, str]:
    logger.debug("Start new_user_registration router")

    try:
        return service.register_user(data)
    except UserAlreadyExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@auth_router.post("/login", response_model=UserLoginOut, dependencies=[Depends(extract_and_store_client_metadata)])
def user_login(data: UserLoginIn, service: Annotated[AuthService, Depends(get_auth_service)]) -> UserLoginOut:
    
    logger.info("start user_login router")
    
    return service.login_user(data)