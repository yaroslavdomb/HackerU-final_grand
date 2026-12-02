import logging
from fastapi import APIRouter, HTTPException, status
from pymongo.errors import PyMongoError
from sqlalchemy import inspect, text
from sqlalchemy.exc import SQLAlchemyError



from src.db.postgresql import DbSession
from src.db.mongo import MongoDb, client


logger = logging.getLogger(__name__)
admin_router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


@admin_router.get("/health/mongo")
def check_mongo_connection(db: MongoDb):
    try:
        client.admin.command("ping")
        db.command("ping")
        return {
            "status": "ok",
            "database": db.name,
            "collections": db.list_collection_names(),
        }
    except PyMongoError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=f"MongoDB connection failed: {exc}") from exc


@admin_router.get("/health/postgres")
def check_postgres_connection(db: DbSession):
    try:
        db.execute(text("SELECT 1"))
        inspector = inspect(db.bind)
        tables = inspector.get_table_names() if inspector else []
        return {"status": "ok", "database": db.bind.engine.url.database if db.bind else None, "tables": tables}
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=f"PostgreSQL connection failed: {exc}") from exc