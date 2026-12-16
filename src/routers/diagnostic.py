import logging
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status

from src.core.security import get_current_user
from src.db.mongo import MongoDb
from src.models.user import User as UserModel
from src.schemas.diagnostic import DiagnosticFullOut, DiagnosticIn, DiagnosticShortOut
from src.services.diagnostic import (
    DiagnosticError,
    DiagnosticNotFoundError,
    DiagnosticService,
    DiagnosticStorageError,
)

logger = logging.getLogger(__name__)
diagnostic_router = APIRouter(prefix="/api/v1/admin/checkup", tags=["admin"])


def get_diagnostic_service(mongo_db: MongoDb) -> DiagnosticService:
    return DiagnosticService(mongo_db=mongo_db)


@diagnostic_router.post("", status_code=status.HTTP_200_OK)
def execute_diagnostic(data: DiagnosticIn, current_user: UserModel = Depends(get_current_user),
    service: DiagnosticService = Depends(get_diagnostic_service)) -> DiagnosticFullOut | DiagnosticShortOut:

    logger.debug("Start execute_diagnostic router")

    try:
        return service.execute(data, current_user)
    except DiagnosticError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc
    except DiagnosticStorageError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


@diagnostic_router.get("")
def get_diagnostic_results(
    date_from: date | None = Query(default=None, alias="from"),
    date_to: date | None = Query(default=None, alias="to"),
    test_id: str | None = Query(default=None, alias="id"),
    current_user: UserModel = Depends(get_current_user),
    service: DiagnosticService = Depends(get_diagnostic_service)) -> list[DiagnosticFullOut]:

    logger.debug("Start get_diagnostic_results router")

    try:
        return service.get_results(current_user, date_from, date_to, test_id)
    except DiagnosticNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except DiagnosticStorageError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
