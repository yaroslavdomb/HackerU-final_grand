import logging

from fastapi import APIRouter, Depends, HTTPException, status

from src.core.security import get_current_user
from src.db.mongo import MongoDb
from src.db.postgresql import PgSession
from src.models.user import User as UserModel
from src.schemas.user import UserLevelUpdateIn, UserLevelUpdateOut
from src.services.admin import (
    AdminService,
    HealthCheckError,
    UserLevelUpdateError,
    UserNotFoundError,
)

logger = logging.getLogger(__name__)
admin_router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


def get_admin_service(pg_db: PgSession, mongo_db: MongoDb) -> AdminService:
    return AdminService(pg_db=pg_db, mongo_db=mongo_db)


@admin_router.get("/health/mongo")
def check_mongo_connection(service: AdminService = Depends(get_admin_service),  current_user: UserModel = Depends(get_current_user)):
    
    logger.debug("Start check_mongo_connection router")
    
    try:
        return service.check_mongo_health(current_user)
    except HealthCheckError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


@admin_router.get("/health/postgres")
def check_postgres_connection(service: AdminService = Depends(get_admin_service), current_user: UserModel = Depends(get_current_user)):
    
    logger.debug("Start check_mongo_connection router")
    
    try:
        return service.check_postgres_health(current_user)
    except HealthCheckError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


@admin_router.patch("/level/{user_name}", status_code=status.HTTP_200_OK)
def update_user_level(user_name: str, data: UserLevelUpdateIn, current_user: UserModel = Depends(get_current_user),
    service: AdminService = Depends(get_admin_service)) -> UserLevelUpdateOut:

    logger.debug("Start update_user_level router")

    try:
        return service.update_user_level(user_name, data, current_user)
    except UserNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except UserLevelUpdateError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc