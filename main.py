import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware

from src.core.config import settings
from src.core.logging_config import setup_logging
from src.db.mongo import mongo_manager
from src.db.postgresql import PostgresManager
from src.routers.user import user_router
from src.routers.task import task_router
from src.routers.auth import auth_router
from src.routers.admin import admin_router
from src.gen_test_data.router import test_data_router
from src.routers.diagnostic import diagnostic_router
from src.middleware.audit import ActionsLogMiddleware
from src.core.security import require_allowed_origin
from src.middleware.rate_limit import ErrorRateLimitMiddleware


setup_logging(level=logging.INFO)

@asynccontextmanager
async def lifespan(app: FastAPI):
    pg_manager = PostgresManager(url=settings.PG_URL)
    yield
    pg_manager.dispose()
    mongo_manager.close()
    

app = FastAPI(lifespan=lifespan, dependencies=[Depends(require_allowed_origin)])

# order of the middlewares grant max logging of all the actions occurs with the system
app.add_middleware(CORSMiddleware, 
                    allow_origins=settings.CORS_ORIGINS, 
                    allow_credentials=True,
                    allow_methods=settings.CORS_METHODS, 
                    allow_headers=settings.CORS_HEADERS)
app.add_middleware(ErrorRateLimitMiddleware)
app.add_middleware(ActionsLogMiddleware)

app.include_router(auth_router)
app.include_router(user_router)
app.include_router(task_router)
app.include_router(admin_router)
app.include_router(test_data_router)
app.include_router(diagnostic_router)

@app.get("/")
async def root():
    return {"status": "999!!!!"}      # http://127.0.0.1:8000/