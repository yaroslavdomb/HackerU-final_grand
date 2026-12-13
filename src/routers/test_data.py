import logging

from fastapi import APIRouter, Depends, HTTPException, status

from src.core.security import get_current_user
from src.db.mongo import MongoDb
from src.db.postgresql import PgSession
from src.models.user import User as UserModel
from src.schemas.test_data import AdminTestDataIn, AdminTestDataOut
from src.services.test_data import TestDataCreationError, TestDataService

logger = logging.getLogger(__name__)
test_data_router = APIRouter(prefix="/api/v1/admin/test", tags=["admin"])


def get_test_data_service(pg_db: PgSession, mongo_db: MongoDb) -> TestDataService:
    return TestDataService(pg_db=pg_db, mongo_db=mongo_db)


@test_data_router.post("", status_code=status.HTTP_201_CREATED)
def create_test_data(data: AdminTestDataIn, current_user: UserModel = Depends(get_current_user),
    service: TestDataService = Depends(get_test_data_service)) -> AdminTestDataOut:

    logger.debug("Start create_test_data router")

    try:
        return service.create_test_data(data, current_user)
    except TestDataCreationError as exc:
        logger.error(f"create_test_data, {exc}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc
